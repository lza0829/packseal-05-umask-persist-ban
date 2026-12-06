from __future__ import annotations

import json
import os
from pathlib import Path

from app.db import connect

FIX = Path(os.environ.get("预置目录", str(Path(__file__).resolve().parents[2] / "fixtures")))


DDL = """
CREATE TABLE IF NOT EXISTS 求解簿(
  求解号 TEXT PRIMARY KEY,
  目标包 TEXT NOT NULL,
  闭包摘要 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 暂存匣(
  件号 TEXT PRIMARY KEY,
  包号 TEXT NOT NULL,
  摘要 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL,
  声明掩码 TEXT NOT NULL DEFAULT '0644'
);
CREATE TABLE IF NOT EXISTS 解包阶(
  阶号 TEXT PRIMARY KEY,
  包号 TEXT NOT NULL,
  进度 INTEGER NOT NULL DEFAULT 0,
  态 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 装册本(
  册行号 TEXT PRIMARY KEY,
  包号 TEXT NOT NULL,
  版本 TEXT NOT NULL,
  态 TEXT NOT NULL,
  声明掩码 TEXT NOT NULL DEFAULT '0644'
);
CREATE TABLE IF NOT EXISTS 文件账(
  账行号 TEXT PRIMARY KEY,
  路径摘要 TEXT NOT NULL,
  包号 TEXT NOT NULL,
  态 TEXT NOT NULL,
  实掩码 TEXT NOT NULL DEFAULT '',
  册行号 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 回滚楔(
  楔号 TEXT PRIMARY KEY,
  求解号 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 掩拒簿(
  条号 TEXT PRIMARY KEY,
  册行号 TEXT NOT NULL UNIQUE REFERENCES 装册本(册行号),
  期望掩码 TEXT NOT NULL,
  实掩码 TEXT NOT NULL,
  态 TEXT NOT NULL,
  时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 元(
  键 TEXT PRIMARY KEY,
  值 TEXT NOT NULL
);
"""


def _加列(con, 表: str, 列: str, 定义: str) -> None:
    已有 = {r["name"] for r in con.execute(f"PRAGMA table_info({表})")}
    if 列 not in 已有:
        con.execute(f"ALTER TABLE {表} ADD COLUMN {列} {定义}")


def 初始化库() -> None:
    con = connect()
    con.executescript(DDL)
    # 旧库升列：掩码权威列与旁听列
    _加列(con, "暂存匣", "声明掩码", "TEXT NOT NULL DEFAULT '0644'")
    _加列(con, "装册本", "声明掩码", "TEXT NOT NULL DEFAULT '0644'")
    _加列(con, "文件账", "实掩码", "TEXT NOT NULL DEFAULT ''")
    _加列(con, "文件账", "册行号", "TEXT NOT NULL DEFAULT ''")
    for 键, 值 in (("seed", "1"), ("半截脏", "0"), ("序号", "0"), ("当前umask", "0022")):
        con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES(?,?)", (键, 值))
    packs = json.loads((FIX / "预置包.json").read_text(encoding="utf-8"))
    con.execute(
        "INSERT OR IGNORE INTO 元(键,值) VALUES('预置包', ?)",
        (json.dumps(packs, ensure_ascii=False),),
    )
    con.commit()
    con.close()
    if os.environ.get("错掩码注入") == "1":
        # seed错掩码可注入：开局即有一行错掩码仍活，验错码钉死
        from app import service

        service.注入错掩码()
