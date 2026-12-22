"""离线生成本地结论和最终待发请求。"""

import json
import re


def emit(case: str, x: int, note: str, seq: int) -> tuple[str, bytes]:
    if case not in ("K1", "K2", "K3", "K4", "K5", "K6"):
        raise ValueError("版本编号无效")
    if type(x) is not int or not 1 <= x <= 100:
        raise ValueError("数值须为 1 至 100 的整数")
    if not isinstance(note, str) or not 1 <= len(note) <= 80:
        raise ValueError("记录须为 1 至 80 个字符")
    if type(seq) is not int or not 1 <= seq <= 0xFFFFFFFF:
        raise ValueError("流水序号须为八位十六进制范围内的正整数")

    request = {"request_id": f"R{seq:08X}"}
    if case in ("K2", "K3", "K5"):
        result = "启动灌溉" if x < 35 else "暂停灌溉"
        request["service"] = "温室灌溉"
        if case != "K5":
            request["moisture_pct"] = x
        if case == "K3" and len(lines := note.splitlines()) > 1:
            request["detail"] = lines[1:]
    else:
        result = "转人工" if x > 45 else "自动批准"
        request["service"] = "琴房续时"
        if case != "K1":
            request["extra_minutes"] = x
        if case == "K4" and (time := re.search(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", note)):
            request["start"] = time.group()

    return result, json.dumps(request, ensure_ascii=False).encode("utf-8")


def receive(records, key, value, faulty=False):
    """以原单号区分重送和新业务。错误实现会覆盖已有进展。"""
    if faulty or key not in records:
        records[key] = value
