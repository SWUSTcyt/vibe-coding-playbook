"""手动入口。仅在明确指定时启动浏览器。"""
import argparse
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    required = ["checks.py", "samples.py"]
    if "verify" in sys.argv:
        required.extend(["verify.py", "selfcheck.py"])
    missing = [name for name in required if not (ROOT / name).is_file()]
    if missing:
        print("blocked，缺少工具文件", *missing, file=sys.stderr)
        sys.exit(2)

from checks import Blocked, practice, replay, request, screen
OUT = ROOT / "artifacts"
# 期望独立于实现，错误样例必须因预期的原因被拦下。
EXPECTED = {
    "request": {"K1": "missing", "K5": "missing", "K3": "leak", "K4": "leak",
                "K2": "ok", "K6": "ok"},
    "ui": {f"{v}-{size}": "covered" if v == "U2" and size.endswith("x420") else "ok"
           for v in ("U2", "U1") for size in ("390x420", "320x420", "390x844", "1366x768")}
          | {f"{v}-{size}": "locked" if v == "U4" else "ok"
             for v in ("U4", "U3") for size in ("320x420", "812x320")},
    "state": {"S1-bad": "rollback", "S2-bad": "rollback",
              "S1-good": "ok", "S2-good": "ok", "S3": "ok"},
}


def child(args, folder=ROOT, env=None):
    try:
        return subprocess.run(args, cwd=folder, env=env, timeout=90, capture_output=True,
                              encoding="utf8", errors="replace",
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Blocked(f"子进程未能完成 {Path(args[0]).name}，{type(error).__name__}") from error


def capture(folder, info):
    for file in ("booking.html", "browser.mjs", "capture.mjs", "touch.mjs"):
        if not (ROOT / file).is_file():
            raise Blocked(f"缺依赖 {file}")
    chrome = Path(os.getenv("RETRO_CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe"))
    if not chrome.is_file():
        raise Blocked("找不到本机 Chrome，可通过 RETRO_CHROME 指定")
    info["node"] = child(["node", "--version"]).stdout.strip()
    result = child(["node", "capture.mjs", str(folder)])
    if result.returncode:
        # 保存装置错误，避免把环境问题误算成已发现样例缺陷。
        info["capture_error"] = result.stderr.replace(str(ROOT), ".").replace(str(chrome), "Chrome")[-1200:]
        raise Blocked("Chrome 未跑完，见回执 capture_error")
    data = json.loads((folder / "ui.json").read_text(encoding="utf8"))
    if set(data["results"]) != set(EXPECTED["ui"]):
        raise Blocked("视口或布局记录不全")
    info["chrome"] = data["version"]
    return data["results"]


def exercise(group, folder, info):
    rows = capture(folder, info) if group == "ui" else {}
    for key, expected in EXPECTED[group].items():
        if group == "request":
            actual, evidence = request(key)
        elif group == "ui":
            row = rows[key]
            png = folder / (key + ".png")
            if row.get("size") != list(map(int, key[3:].split("x"))) or row["error"].get("layout") != key[:2]:
                raise Blocked("截图对应的入口或尺寸不匹配")
            actual = screen(row, png, key[:2] in ("U3", "U4"))
            evidence = dict(png=png.name, hit=row["error"]["button"]["at"],
                            accepted=row["final"]["accepted"])
            if row.get("touch"):
                evidence["swipes"] = len(row["touch"]["steps"]) - 1
        elif key == "S3":
            actual, evidence = practice()
        else:
            actual, evidence = replay(key[:2], key.endswith("bad"))
        info["cases"][key] = dict(actual=actual, expected=expected, evidence=evidence)
        print(f"  {key:16} {actual:12} 预期 {expected}")


def execute(target, strict, folder):
    start = time.perf_counter()
    info = dict(command=target, strict=strict, python=platform.python_version(), cases={}, errors=[])
    groups = EXPECTED if target == "all" else [target]
    for group in groups:
        try:
            exercise(group, folder, info)
        except (Blocked, OSError, KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            info["errors"].append(f"{group} 缺少完整证据，{exc}")
    cases = info["cases"]
    info["untested"] = [k for group in groups for k in EXPECTED[group] if k not in cases]
    info["mismatch"] = [k for k, r in cases.items() if r["actual"] != r["expected"]]
    info["rejected"] = [k for k, r in cases.items() if r["actual"] != "ok"]
    if info["errors"] or info["untested"]:
        code = 2
    elif info["mismatch"] or (strict and info["rejected"]):
        code = 1
    else:
        code = 0
    info.update(exit=code, seconds=round(time.perf_counter()-start, 3))
    return info


def main():
    parser = argparse.ArgumentParser(description="手动运行离线回归练习")
    parser.add_argument("target", choices=[*EXPECTED, "all", "verify"])
    parser.add_argument("--strict", action="store_true", help="任一业务样例不合格均返回 1")
    args = parser.parse_args()
    if args.strict and args.target == "verify":
        parser.error("verify 不接受 --strict")
    OUT.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=args.target+"-", dir=OUT))
    if args.target == "verify":
        from verify import verify
        info = verify(folder)
    else:
        info = execute(args.target, args.strict, folder)
    path = folder / "receipt.json"
    path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf8")
    for error in info.get("errors", []):
        print(error, file=sys.stderr)
    label = ["预期相符", "存在不合格项", "blocked，证据不完整"][info["exit"]]
    print(f"{label}。回执 {path.relative_to(ROOT)}")
    return info["exit"]


if __name__ == "__main__":
    if not __debug__:
        sys.exit("请启用 Python 断言")
    sys.exit(main())
