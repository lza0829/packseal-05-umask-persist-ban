"""掩拒半写：条前断故障注入，验落盘与掩码条同窗口全退、半写清残。

半写后册/账/条/链皆无残，落盘无残件；再落绿，装核对通过（残态不冒充合规）。
用法：python3 scripts/掩拒半写.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="掩拒半写")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import seed, service  # noqa: E402
from app.db import DATA  # noqa: E402


def main() -> int:
    seed.初始化库()
    service.清场归零()

    r = service.掩码落盘(袋="umask_ban", 故障="条前断")
    assert not r["ok"] and r["错码"] == "错码掩码持久", f"半写未红: {r}"

    for 表 in ("装册本", "文件账", "掩拒簿", "求解簿", "暂存匣", "解包阶"):
        残行 = service.列表(表)
        assert 残行 == [], f"{表}有残态: {残行}"

    落盘根 = DATA / "落盘"
    残件 = list(落盘根.glob("*")) if 落盘根.exists() else []
    assert not 残件, f"落盘残文件: {残件}"

    再 = service.掩码落盘(袋="umask_ban")
    assert 再["ok"], f"清残后无法再落: {再}"
    k = service.装核对()
    assert k["核对位"] == "通过" and k["权限灯"] == "绿", f"残态冒充合规: {k}"

    print("半写清残：窗内全退无残态，再落绿，装核对通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
