"""验收练习本身。只在新建的输出目录中组装与改坏临时副本。"""
import ast
import contextlib
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import time
import trace
import unittest
import zipfile

import selfcheck
from run import ROOT, Blocked, child, execute

FILES = ("README.md", ".gitignore", "run.py", "samples.py", "checks.py", "verify.py",
         "selfcheck.py", "browser.mjs", "booking.html", "capture.mjs", "touch.mjs",
         "touch.test.mjs", "score.js", "score.test.cjs", "index.html", "ui.js", "view.mjs")


def pack(base):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name in FILES:
            archive.writestr(zipfile.ZipInfo(name), (base / name).read_bytes())
    return stream.getvalue()


def coverage(counter):
    result = {}
    for name in ("samples.py", "checks.py", "run.py"):
        path = ROOT / name
        body = ast.parse(path.read_bytes())
        lines = set(trace._find_executable_linenos(str(path)))
        scoped = {n for f in body.body if isinstance(f, ast.FunctionDef)
                  for n in lines if f.lineno < n <= f.end_lineno}
        hits = {n for (fn, n), count in counter.counts.items() if count and Path(fn) == path}
        result[name] = dict(hit=len(scoped & hits), lines=len(scoped), missed=sorted(scoped-hits),
                            percent=round(100*len(scoped & hits)/len(scoped), 2))
    return result


def rerun(temp, target, folder, label, info):
    args = ["-B", "-X", "utf8", "run.py", target]
    old = set(temp.glob("artifacts/*/receipt.json"))
    result = child([sys.executable, *args], temp, dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp)))
    info[label] = dict(command=["python", *args], exit=result.returncode, stdout=result.stdout,
                       stderr=result.stderr.replace(str(temp), "."))
    paths = set(temp.glob("artifacts/*/receipt.json")) - old
    if len(paths) != 1:
        raise Blocked("新进程未留下唯一回执")
    receipt = paths.pop()
    if label == "clean":
        shutil.copytree(receipt.parent, folder / "clean")
    data = receipt.read_bytes()
    (folder / (label + ".json")).write_bytes(data)
    report = json.loads(data)
    assert result.returncode == report["exit"], label + " 退出码与回执不一致"
    return report


def comparable(report):
    # 流水号可变，格式与唯一性已在请求边界判过。回执原件仍保留完整请求。
    cases = json.loads(json.dumps(report["cases"]))
    for key, row in cases.items():
        if key.startswith("K") and row["actual"] in ("ok", "missing", "leak"):
            for sample in row["evidence"]:
                body = json.loads(sample["wire"])
                body.pop("request_id")
                sample["wire"] = body
    return cases


def verify(folder):
    start = time.perf_counter()
    info = dict(command="python -B run.py verify", errors=[], exit=0)
    try:
        stream = io.StringIO()
        counter = trace.Trace(count=True, trace=False)
        tests = unittest.defaultTestLoader.loadTestsFromTestCase(selfcheck.Contracts)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = counter.runfunc(unittest.TextTestRunner(stream=stream, verbosity=2).run, tests)
        info["unit"] = stream.getvalue()
        info["unit_coverage"] = coverage(counter)
        assert result.wasSuccessful(), "单测未通过"
        real = counter.runfunc(execute, "all", False, folder)
        (folder / "real.json").write_text(json.dumps(real, ensure_ascii=False, indent=2), encoding="utf8")
        info["coverage"] = coverage(counter)
        if real["exit"] == 2:
            raise Blocked(str(real["errors"]))
        assert real["exit"] == 0 and len(real["cases"]) == 23, "实测未对上 23 件"
        data = pack(ROOT)
        (folder / "kit.zip").write_bytes(data)
        info.update(files=FILES, sha256=hashlib.sha256(data).hexdigest())
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            temp = Path(tmp)
            assert not list(temp.iterdir()), "工作目录非空"
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                assert archive.namelist() == list(FILES), "清单不匹配"
                archive.extractall(temp)
            clean = rerun(temp, "all", folder, "clean", info)
            if clean["exit"] == 2:
                raise Blocked(str(clean["errors"]))
            assert clean["exit"] == 0 and comparable(clean) == comparable(real), "复跑有差异"
            # 模拟放进采用 ES 模块的前端项目，独立工具不改变该项目设置。
            (temp / "package.json").write_text('{"type":"module"}', encoding="utf8")
            for label, args in [
                ("node_tests", ["--test", "--experimental-test-coverage", "--test-coverage-lines=80",
                                "--test-coverage-include=**/score.js", "--test-coverage-include=**/touch.mjs",
                                "score.test.cjs", "touch.test.mjs"]),
                ("score_page", ["view.mjs"]),
            ]:
                result = child(["node", *args], temp)
                info[label] = dict(exit=result.returncode, stdout=result.stdout, stderr=result.stderr)
                assert result.returncode == 0, label + " 未通过"
            view, = (temp/"artifacts").glob("view-*")
            shutil.copytree(view, folder/"view")
            (temp / "unrelated.txt").write_text("extra", encoding="utf8")
            info["extra_excluded"] = data == pack(temp)
            assert info["extra_excluded"], "额外文件入包"
            (temp / "booking.html").rename(temp / "missing.off")
            missing = rerun(temp, "all", folder, "missing", info)
            assert (missing["exit"] == 2 and "booking.html" in str(missing["errors"])
                    and len(missing["untested"]) == 12 and len(missing["cases"]) == 11), "缺依赖未准确阻塞"
            file = temp / "samples.py"
            file.write_text(file.read_text(encoding="utf8").replace('case != "K1"', 'case not in ("K1", "K6")'), encoding="utf8")
            bad = rerun(temp, "request", folder, "mutation", info)
            assert bad["exit"] == 1 and bad["mismatch"] == ["K6"], "错误件未精确检出"
        assert all(v["percent"] >= 80 for v in info["coverage"].values()), "核心函数行覆盖不足"
        assert all(v["percent"] >= 80 for v in info["unit_coverage"].values()), "单测函数行覆盖不足"
    except AssertionError as error:
        info.update(exit=1, errors=[str(error)])
    except (Blocked, OSError, ValueError, TypeError, KeyError) as error:
        info.update(exit=2, errors=[str(error)])
    info["seconds"] = round(time.perf_counter()-start, 3)
    return info
