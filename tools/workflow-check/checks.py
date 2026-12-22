"""按实际内容判定；哪些版本应失败由运行入口独立声明。"""
import hashlib
import json
import re
import struct

import samples


class Blocked(Exception):
    """缺少执行条件或现场证据，不能推断通过。"""


def request(case):
    if case in ("K2", "K3", "K5"):
        service, field = "温室灌溉", "moisture_pct"
        values = [(35, "暂停灌溉"), (34, "启动灌溉")]
        notes = ("东棚", "东棚\n紫穗甲")
    else:
        service, field = "琴房续时", "extra_minutes"
        values = [(45, "自动批准"), (46, "转人工")]
        notes = ("合奏", "合奏 19:35")
    rows, defects, ids = [], set(), set()

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            defects.add("wrong")
        return result
    for x, expected in values:
        for note in notes:
            index = len(rows) + 1
            local, wire = samples.emit(case, x, note, index)
            # 只记录本练习生成的合成请求，保留可复原的原始 UTF-8 文本。
            raw = wire.decode("utf-8")
            rows.append(dict(x=x, note=note, local=local, wire=raw))
            body = json.loads(raw, object_pairs_hook=unique)
            if not isinstance(body, dict):
                defects.add("wrong")
                continue
            if local != expected or body.get("service") != service:
                defects.add("wrong")
            if field not in body:
                defects.add("missing")
            elif type(body[field]) is not int or body[field] != x:
                defects.add("wrong")
            if body.keys() - {"request_id", "service", field}:
                defects.add("leak")
            uid = body.get("request_id")
            if not isinstance(uid, str) or not re.fullmatch("R[0-9A-F]{8}", uid) or uid in ids:
                defects.add("wrong")
            else:
                ids.add(uid)
    return "+".join(sorted(defects)) or "ok", rows


def replay(domain, faulty):
    key, initial, advanced = {
        "S1": ("Q17", ("候场中", "节目17"), ("已演完", "节目17")),
        "S2": ("W8", ("未核定", "白鹭"), ("已核定", "中白鹭")),
    }[domain]
    records, steps = {}, []
    for action in ("登记", "连续重送", "推进", "进展后重送"):
        if action == "推进":
            records[key] = advanced
        else:
            samples.receive(records, key, initial, faulty)
        steps.append(records.copy())
    if steps[:3] != [{key: initial}, {key: initial}, {key: advanced}]:
        return "wrong", steps
    if steps[-1] == {key: initial}:
        return "rollback", steps
    return ("ok" if steps[-1] == {key: advanced} else "wrong"), steps


def practice():
    records = {}
    for key in ("场次01", "场次02"):
        samples.receive(records, key, ("同一学员", "同曲", 20), False)
    ok = records == {key: ("同一学员", "同曲", 20) for key in ("场次01", "场次02")}
    minutes = sum(value[2] for value in records.values()) if ok else None
    return ("ok" if ok else "wrong"), dict(records=records, minutes=minutes)


def motion(trace, error, edit, size=(320,420)):
    """区分手势带来的位移、提前跳转与无法滑动。"""
    if not trace or not trace.get("steps") or len(trace["steps"]) < 2:
        raise Blocked("缺少滑动前后记录")
    # 仅验证本练习的固定手势，定位结果不能代替触摸事件。
    width, height = size
    x, start, end = width / 2, height - 35, 40
    if trace.get("swipe") != dict(x=x, start=start, end=end):
        raise Blocked("上滑起止位置缺失或与视口不符")
    gesture = [["touchStart", x, start]] + [
        ["touchMove", x, start+(end-start)*i/10] for i in range(1, 11)
    ] + [["touchEnd"]]
    count = len(trace["steps"]) - 1
    if (count not in (1, 2) or trace.get("gestures") != [gesture]*count
            or type(trace.get("ready")) is not bool):
        raise Blocked("触摸事件缺失或与移动过程不符")
    first, last = trace["steps"][0], trace["steps"][-1]
    if (error["button"]["inside"] or edit["button"]["inside"] or first["inside"]
            or first["scroll"] != edit["scrollY"] or first["y"] != edit["button"]["y"]
            or any(s["accepted"] or s["disabled"] for s in trace["steps"])):
        return "wrong"
    if not trace["ready"]:
        if len(trace["steps"]) != 3:
            raise Blocked("手势次数不足")
        return "locked" if all(not s["inside"] and s["scroll"] == first["scroll"]
                               and s["y"] == first["y"] for s in trace["steps"]) else "wrong"
    if not last["inside"] or not last["hit"] or last["scroll"] <= first["scroll"] or last["y"] >= first["y"]:
        return "wrong"
    return "ok"


def screen(row, png, gesture=False):
    if not png or not png.is_file() or not row.get("error"):
        raise Blocked("缺报错时的当屏截图或测量")
    data = png.read_bytes()
    if (hashlib.sha256(data).hexdigest() != row.get("sha256")
            or len(data) <= 45 or not data.startswith(b"\x89PNG\r\n\x1a\n")
            or not data.endswith(b"IEND\xaeB`\x82")
            or struct.unpack(">II", data[16:24]) != tuple(row["size"])):
        raise Blocked("截图损坏或尺寸不符")
    before, error, edit, done, final = (row[k] for k in ("before", "error", "edit", "done", "final"))
    if not before["button"]["hit"]:
        return "unreachable"
    if (before["value"] != "5" or not before["hidden"] or before["disabled"]
            or error["value"] != "5" or error["hidden"] or error["accepted"] != 0
            or error["disabled"] or "1 至 4" not in error["alert"]
            or error["scrollY"] != before["scrollY"] or edit["value"] != "3"
            or before["accepted"] != 0 or edit["accepted"] != 0 or edit["disabled"]):
        return "wrong"
    if gesture:
        status = motion(row.get("touch"), error, edit, row["size"])
        if status == "locked":
            return status if done is None and final["accepted"] == 0 and not final["hidden"] else "wrong"
        if status != "ok":
            return status
    elif not edit["button"]["hit"]:
        return "unreachable"
    if not done or not done["button"]["hit"] or not done["button"]["inside"]:
        return "unreachable"
    for state in (done, final):
        if (state["accepted"] != 1 or not state["disabled"] or not state["hidden"]
                or state["value"] != "3" or state["output"] != "预约成功"):
            return "retry"
    if gesture:
        return "ok" if error["input"]["hit"] else "wrong"
    for key in ("input", "hint", "button"):
        box = error[key]
        if not box["inside"] or not box["hit"]:
            return "covered" if key == "button" and box["inside"] and box["at"] == "FOOTER" else "wrong"
    return "ok"
