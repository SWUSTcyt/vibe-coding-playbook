"""只由 run.py verify 调用，不挂接项目的默认测试。"""
import json
import base64
import copy
import hashlib
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import checks
import samples
import run


class Contracts(unittest.TestCase):
    def test_bad_requests_before_controls(self):
        for case, expected in [("K1", "missing"), ("K5", "missing"),
                               ("K3", "leak"), ("K4", "leak"),
                               ("K2", "ok"), ("K6", "ok")]:
            with self.subTest(case=case):
                status, rows = checks.request(case)
                self.assertEqual(status, expected)
                self.assertEqual(len(rows), 4)
                self.assertEqual(rows[0]["x"], rows[1]["x"])
                self.assertNotEqual(rows[0]["note"], rows[1]["note"])
                ids = {json.loads(row["wire"])["request_id"] for row in rows}
                self.assertEqual(len(ids), 4)

    def test_input_boundaries(self):
        for x in (1, 100):
            samples.emit("K2", x, "甲"*80, 1)
        self.assertIn(b"RFFFFFFFF", samples.emit("K2", 1, "甲", 0xFFFFFFFF)[1])
        for args in [("K9", 1, "甲", 1), ("K3", 0, "甲", 1), ("K2", 101, "甲", 1),
                     ("K2", 1, "甲", 0x100000000),
                     ("K3", True, "甲", 1), ("K3", 1, "", 1),
                     ("K3", 1, "乙"*81, 1), ("K1", 1, "甲", 0)]:
            with self.assertRaises(ValueError):
                samples.emit(*args)

    def test_wrong_wire_is_rejected_even_with_correct_local_answer(self):
        original = samples.emit

        def wrong(*args):
            local, wire = original(*args)
            body = json.loads(wire)
            body["moisture_pct"] = 35
            return local, json.dumps(body).encode()

        with patch.object(samples, "emit", wrong):
            self.assertEqual(checks.request("K2")[0], "wrong")

    def test_progress_matters(self):
        for domain in ("S1", "S2"):
            for faulty in (True, False):
                status, steps = checks.replay(domain, faulty)
                self.assertEqual(status, "rollback" if faulty else "ok")
                self.assertEqual(steps[0], steps[1])
                self.assertNotEqual(steps[1], steps[2])
                self.assertEqual(steps[2] == steps[3], not faulty)
                self.assertTrue(all(len(snapshot) == 1 for snapshot in steps))

    def test_independent_sessions(self):
        self.assertEqual(checks.practice()[0], "ok")
        with patch.object(samples, "receive", lambda db, key, value, faulty: db.update({"one": value})):
            self.assertNotEqual(checks.practice()[0], "ok")

    def test_ui_requires_evidence_and_recovery(self):
        with self.assertRaises(checks.Blocked):
            checks.screen({}, None)
        data = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        box = dict(hit=True, inside=True, at="BUTTON")
        error = dict(value="5", hidden=False, scrollY=0, accepted=0, disabled=False,
                     alert="1 至 4", button=box, input=box, hint=box)
        done = dict(error, value="3", hidden=True, disabled=True, accepted=1, output="预约成功")
        row = dict(before=dict(error,hidden=True), error=error, edit=dict(error,value="3"),
                   done=done, final=done, size=[1,1], sha256=hashlib.sha256(data).hexdigest())
        run.OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=run.OUT) as directory:
            png = Path(directory)/"image.png"
            png.write_bytes(data)
            self.assertEqual(checks.screen(row,png), "ok")
            for phase, change, status in [
                ("error", dict(button=dict(box, hit=False, at="FOOTER")), "covered"),
                ("edit", done, "wrong"), ("before", dict(button=dict(box, hit=False)), "unreachable"),
                ("final", dict(accepted=2), "retry")]:
                sample = copy.deepcopy(row)
                sample[phase] = dict(sample[phase], **change)
                self.assertEqual(checks.screen(sample,png), status)
            png.write_bytes(data[:33]+data[-12:])
            with self.assertRaises(checks.Blocked):
                checks.screen(row,png)

    def test_ambiguous_id_and_malformed_data(self):
        original = samples.emit
        for change, expected in [
            (lambda raw: b'{"service":"private",'+raw[1:], "wrong"),
            (lambda raw: b'[]', "wrong"),
            (lambda raw: raw.replace(b"R0000", b"R0ABC"), "ok"),
            (lambda raw: raw.replace(b"R00000002", b"R00000001"), "wrong")]:
            def emit(*args):
                result, raw = original(*args)
                return result, change(raw)
            with patch.object(samples, "emit", emit):
                self.assertEqual(checks.request("K2")[0], expected)

    def test_wrong_minutes_with_right_total(self):
        def wrong(db, key, value, faulty):
            db[key] = (*value[:2], 40 if key.endswith("1") else 0)
        with patch.object(samples, "receive", wrong):
            self.assertEqual(checks.practice()[0], "wrong")
        def short(db, key, value, faulty):
            db[key] = value[:2]
        with patch.object(samples, "receive", short):
            self.assertEqual(checks.practice()[0], "wrong")

    def test_gesture_needs_actual_motion_and_terminal_state(self):
        off = dict(inside=False, hit=False, disabled=False, accepted=0, scroll=0, y=520)
        start = dict(button=off, scrollY=0)
        end = dict(off, inside=True, hit=True, scroll=150, y=370)
        with self.assertRaises(checks.Blocked):
            checks.motion({}, start, start)
        swipe = dict(x=160, start=385, end=40)
        events = [["touchStart",160,385]] + [["touchMove",160,385-34.5*i]
                                             for i in range(1,11)] + [["touchEnd"]]
        for invalid in [dict(), dict(swipe=swipe), dict(swipe=swipe, gestures=[]),
                        dict(swipe=swipe, gestures=[events[:-1]]),
                        dict(swipe=dict(swipe, end=400), gestures=[events]),
                        dict(swipe=swipe, gestures=[[events[0], *reversed(events[1:-1]), events[-1]]])]:
            with self.assertRaises(checks.Blocked):
                checks.motion(dict(steps=[off,end],ready=True,**invalid), start, start)
        for steps, ready, status in [([off, off, off], False, "locked"),
                                     ([off, end], True, "ok"),
                                     ([off, dict(end, scroll=0)], True, "wrong"),
                                     ([off, dict(end, accepted=1)], True, "wrong"),
                                     ([off, dict(end, hit=False)], True, "wrong")]:
            trace = dict(steps=steps, ready=ready, swipe=swipe, gestures=[events]*(len(steps)-1))
            self.assertEqual(checks.motion(trace, start, start), status)

    def test_start_id_is_not_a_business_change(self):
        from verify import comparable
        def batch():
            return {"cases": {k:dict(zip(("actual","evidence"),checks.request(k)))
                              for k in run.EXPECTED["request"]}}
        original = samples.emit
        first = batch()
        with patch.object(samples,"emit",lambda k,x,n,i:original(k,x,n,i+32)):
            self.assertEqual(comparable(first),comparable(batch()))

    def test_cli_exit_and_receipt(self):
        run.OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=run.OUT) as directory:
            root = Path(directory)
            with patch.object(run, "OUT", root), patch.dict(os.environ, {"RETRO_CHROME": str(root/"absent")}):
                for target, flags, code in [("state", [], 0), ("request", ["--strict"], 1), ("ui", [], 2)]:
                    with patch("sys.argv", ["run.py", target, *flags]):
                        self.assertEqual(run.main(), code)
                    path, = root.glob(target+"-*/receipt.json")
                    info = json.loads(path.read_bytes())
                    self.assertEqual(info["exit"], code)
                    if code == 2:
                        self.assertEqual(len(info["untested"]), 12)
                        self.assertTrue(info["errors"])

    def test_failed_capture_cannot_count_as_bad_layout(self):
        with patch("run.child") as call, patch.dict(os.environ, {"RETRO_CHROME": str(run.ROOT/"run.py")}):
            call.return_value.returncode = 1
            call.return_value.stderr = "模拟浏览器崩溃"
            report = run.execute("ui", False, run.OUT)
            self.assertEqual(report["exit"], 2)
            self.assertFalse(report["rejected"])

    def test_partial_capture_is_blocked(self):
        with patch("run.child") as call, patch.dict(os.environ, {"RETRO_CHROME": str(run.ROOT/"run.py")}):
            call.return_value.returncode = 0
            with patch.object(Path, "read_text", return_value='{"results":{}}'):
                self.assertRaises(checks.Blocked, run.capture, run.OUT, {})
            rows = {k:dict(size=list(map(int,k[3:].split("x"))),error=dict(layout=k[:2],button=dict(at="BUTTON")), final=dict(accepted=1))
                    for k in run.EXPECTED["ui"]}
            with patch.object(Path, "read_text", return_value=json.dumps(dict(version="test",results=rows))):
                with patch("run.screen", return_value="ok"):
                    result = run.execute("ui", False, run.OUT)
                    self.assertEqual(result["mismatch"], ["U2-390x420","U2-320x420","U4-320x420","U4-812x320"])
                    self.assertEqual(result["exit"], 1)
        with patch("subprocess.run", side_effect=OSError):
            self.assertRaises(checks.Blocked, run.child, ["not-available"])
