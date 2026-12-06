"""真双线程落盘对撞：同册行号两线程对撞，须失败闭。

一胜一败，败方错码掩码持久钉死；终态册行与掩码条唯一，无残态。
用法：python3 scripts/掩码落盘对撞.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="掩码对撞")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import seed, service  # noqa: E402


def main() -> int:
    seed.初始化库()
    service.清场归零()
    件 = [{"包号": "包甲", "版本": "1.0.0", "声明掩码": "0644"}]
    结果: list[dict] = []

    def 撞():
        结果.append(service.掩码落盘(件注入=件, umask注入="0022", 册行号注入="册-9001"))

    线们 = [threading.Thread(target=撞) for _ in range(2)]
    for t in 线们:
        t.start()
    for t in 线们:
        t.join()

    assert len(结果) == 2, f"回执缺失: {结果}"
    胜 = [r for r in 结果 if r.get("ok")]
    败 = [r for r in 结果 if not r.get("ok")]
    assert len(胜) == 1 and len(败) == 1, f"对撞未失败闭: {结果}"
    assert 败[0]["错码"] == "错码掩码持久", f"败方错码未钉死: {败}"

    册 = service.列表("装册本")
    条 = service.列表("掩拒簿")
    assert len(册) == 1 and 册[0]["册行号"] == "册-9001", f"册行残态: {册}"
    assert len(条) == 1 and 条[0]["册行号"] == "册-9001", f"掩码条残态: {条}"
    assert 条[0]["期望掩码"] == "0644" and 条[0]["实掩码"] == "0644", f"条行拧花: {条}"

    print(f"对撞失败闭：一胜一败，败方错码={败[0]['错码']}，册行与掩码条唯一。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
