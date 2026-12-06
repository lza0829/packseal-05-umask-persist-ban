from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import time
import uuid
from pathlib import Path

from app.db import DATA, connect, rows
from app.modules.umask持久化禁 import umask_ban_gate as 掩码闸
from app.seed import FIX


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _next(con, prefix: str) -> str:
    n = int(con.execute("SELECT 值 FROM 元 WHERE 键='序号'").fetchone()["值"]) + 1
    con.execute("UPDATE 元 SET 值=? WHERE 键='序号'", (str(n),))
    return f"{prefix}-{n:04d}"


def _digest(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def _当前umask(con) -> str:
    r = con.execute("SELECT 值 FROM 元 WHERE 键='当前umask'").fetchone()
    return r["值"] if r else 掩码闸.默认umask


def 情概况() -> dict:
    con = connect()
    g = {
        "求解齐": con.execute("SELECT COUNT(*) c FROM 求解簿 WHERE 态='齐'").fetchone()["c"],
        "暂存在": con.execute("SELECT COUNT(*) c FROM 暂存匣 WHERE 态='在'").fetchone()["c"],
        "解包中": con.execute("SELECT COUNT(*) c FROM 解包阶 WHERE 态='解'").fetchone()["c"],
        "装册活": con.execute("SELECT COUNT(*) c FROM 装册本 WHERE 态='活'").fetchone()["c"],
        "文件挂": con.execute("SELECT COUNT(*) c FROM 文件账 WHERE 态='挂'").fetchone()["c"],
        "半截脏": con.execute("SELECT 值 FROM 元 WHERE 键='半截脏'").fetchone()["值"] == "1",
        # 装情笺权限灯与装核对同源，禁止错掩码画合规
        "权限灯": 掩码闸.掩码核对(con)["灯"],
    }
    con.close()
    return g


def 列表(名: str) -> list[dict]:
    table = {
        "求解簿": "求解簿",
        "暂存匣": "暂存匣",
        "解包阶": "解包阶",
        "装册本": "装册本",
        "文件账": "文件账",
        "回滚楔": "回滚楔",
        "掩拒簿": "掩拒簿",
    }.get(名)
    if not table:
        return []
    con = connect()
    out = rows(con, f"SELECT * FROM {table} ORDER BY 1")
    con.close()
    return out


def 装核对() -> dict:
    con = connect()
    求解齐 = con.execute("SELECT COUNT(*) c FROM 求解簿 WHERE 态='齐'").fetchone()["c"]
    暂存在 = con.execute("SELECT COUNT(*) c FROM 暂存匣 WHERE 态='在'").fetchone()["c"]
    装册活 = con.execute("SELECT COUNT(*) c FROM 装册本 WHERE 态='活'").fetchone()["c"]
    文件挂 = con.execute("SELECT COUNT(*) c FROM 文件账 WHERE 态='挂'").fetchone()["c"]
    半截 = con.execute("SELECT 值 FROM 元 WHERE 键='半截脏'").fetchone()["值"] == "1"
    核 = 掩码闸.掩码核对(con)
    con.close()
    齐 = (not 半截) and 求解齐 > 0 and 暂存在 > 0 and 装册活 > 0 and 文件挂 > 0 and 核["灯"] == "绿"
    return {
        "核对位": "通过" if 齐 else "未齐",
        "求解齐": 求解齐,
        "暂存在": 暂存在,
        "装册活": 装册活,
        "文件挂": 文件挂,
        "半截脏": 半截,
        "权限灯": 核["灯"],
        "错码": 核["错码"],
        "掩码行": 核["掩码行"],
    }


def 清场归零() -> dict:
    con = connect()
    for t in ("掩拒簿", "求解簿", "暂存匣", "解包阶", "装册本", "文件账", "回滚楔"):
        con.execute(f"DELETE FROM {t}")
    con.execute("UPDATE 元 SET 值='0' WHERE 键='半截脏'")
    con.execute("UPDATE 元 SET 值='0' WHERE 键='序号'")
    con.commit()
    con.close()
    # 点验05水位可回翻：序号归零，落盘残件一并清
    shutil.rmtree(Path(DATA) / "落盘", ignore_errors=True)
    return {"ok": True, "装册活": 0, "文件挂": 0, "权限灯": "绿"}


def 求解一撮(目标包: str = "包甲") -> dict:
    con = connect()
    packs = json.loads(con.execute("SELECT 值 FROM 元 WHERE 键='预置包'").fetchone()["值"])
    by = {p["包号"]: p for p in packs}
    if 目标包 not in by:
        con.close()
        return {"ok": False, "错码": "无此包"}
    seen, stack = [], [目标包]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.append(cur)
        for d in by[cur].get("依赖", []):
            stack.append(d)
    摘要 = _digest("|".join(sorted(seen)))
    求解号 = _next(con, "求")
    con.execute(
        "INSERT INTO 求解簿(求解号,目标包,闭包摘要,态) VALUES(?,?,?,?)",
        (求解号, 目标包, 摘要, "齐"),
    )
    con.commit()
    行 = rows(con, "SELECT * FROM 求解簿 WHERE 求解号=?", (求解号,))
    con.close()
    return {"ok": True, "求解号": 求解号, "闭包": seen, "行": 行}


def 落入暂存() -> dict:
    con = connect()
    q = con.execute("SELECT * FROM 求解簿 WHERE 态='齐' ORDER BY 求解号 DESC LIMIT 1").fetchone()
    if not q:
        con.close()
        return {"ok": False, "错码": "无齐求解"}
    packs = json.loads(con.execute("SELECT 值 FROM 元 WHERE 键='预置包'").fetchone()["值"])
    by = {p["包号"]: p for p in packs}
    目标 = q["目标包"]
    seen, stack = [], [目标]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.append(cur)
        for d in by[cur].get("依赖", []):
            stack.append(d)
    出 = []
    for 包号 in seen:
        件号 = _next(con, "匣")
        摘要 = _digest(f"{包号}:{by[包号]['版本']}")
        con.execute(
            "INSERT INTO 暂存匣(件号,包号,摘要,态,声明掩码) VALUES(?,?,?,?,?)",
            (件号, 包号, 摘要, "在", by[包号].get("声明掩码", 掩码闸.默认声明掩码)),
        )
        出.append({"件号": 件号, "包号": 包号})
    con.commit()
    con.close()
    return {"ok": True, "行": 出}


def 推进解包() -> dict:
    con = connect()
    items = rows(con, "SELECT * FROM 暂存匣 WHERE 态='在' ORDER BY 件号")
    if not items:
        con.close()
        return {"ok": False, "错码": "无暂存件"}
    阶们 = []
    for it in items:
        阶号 = _next(con, "阶")
        con.execute(
            "INSERT INTO 解包阶(阶号,包号,进度,态) VALUES(?,?,?,?)",
            (阶号, it["包号"], 100, "齐"),
        )
        阶们.append(阶号)
    con.commit()
    con.close()
    return {"ok": True, "阶号": 阶们, "进度": 100}


def 提交装册() -> dict:
    con = connect()
    q = con.execute("SELECT * FROM 求解簿 WHERE 态='齐' ORDER BY 求解号 DESC LIMIT 1").fetchone()
    items = rows(con, "SELECT * FROM 暂存匣 WHERE 态='在'")
    stages = rows(con, "SELECT * FROM 解包阶 WHERE 态='齐'")
    if not q or not items or not stages:
        con.close()
        return {"ok": False, "错码": "装链未齐"}
    packs = json.loads(con.execute("SELECT 值 FROM 元 WHERE 键='预置包'").fetchone()["值"])
    by = {p["包号"]: p for p in packs}
    件们 = [
        {"包号": it["包号"], "版本": by[it["包号"]]["版本"],
         "声明掩码": it.get("声明掩码") or 掩码闸.默认声明掩码}
        for it in items
    ]
    umask = _当前umask(con)
    违 = 掩码闸.活违例(con)
    if 违:
        con.close()
        return {"ok": False, "错码": 掩码闸.错码掩码持久, "拒因": "活违例未清", "违例": 违}
    册 = []
    账 = []
    try:
        with 掩码闸.落盘窗口(con) as 窗:
            for 件 in 件们:
                r = 掩码闸.窗内落一册(窗, con, 件, umask)
                册.append(r["册行号"])
                账.append(r["账行号"])
            楔号 = _next(con, "楔")
            con.execute(
                "INSERT INTO 回滚楔(楔号,求解号,结果,时) VALUES(?,?,?,?)",
                (楔号, q["求解号"], "提交成", _now()),
            )
            con.execute("UPDATE 元 SET 值='0' WHERE 键='半截脏'")
    except 掩码闸.掩码闸错 as e:
        con.close()
        return {"ok": False, "错码": e.错码, "拒因": str(e)}
    except (sqlite3.IntegrityError, sqlite3.OperationalError, FileExistsError) as e:
        con.close()
        return {"ok": False, "错码": 掩码闸.错码掩码持久, "拒因": f"落盘对撞失败闭:{e}"}
    con.close()
    return {"ok": True, "册行": 册, "账行": 账, "楔号": 楔号}


def 半截提交() -> dict:
    con = connect()
    con.execute("UPDATE 元 SET 值='1' WHERE 键='半截脏'")
    q = con.execute("SELECT 求解号 FROM 求解簿 WHERE 态='齐' ORDER BY 求解号 DESC LIMIT 1").fetchone()
    楔号 = _next(con, "楔")
    con.execute(
        "INSERT INTO 回滚楔(楔号,求解号,结果,时) VALUES(?,?,?,?)",
        (楔号, q["求解号"] if q else "无", "半截回滚", _now()),
    )
    con.commit()
    con.close()
    return {"ok": True, "半截脏": True, "楔号": 楔号}


def 掩码落盘(袋: str = "umask_ban", umask注入: str | None = None,
             件注入: list[dict] | None = None, 故障: str | None = None,
             册行号注入: str | None = None) -> dict:
    """掩码闸落盘：袋装件（掩拒工程袋单放）或注入件，同窗口落盘+掩码条。"""
    if 件注入 is not None:
        件们 = [
            {"包号": j.get("包号", "包甲"), "版本": j.get("版本", "1.0.0"),
             "声明掩码": j.get("声明掩码", 掩码闸.默认声明掩码)}
            for j in 件注入
        ]
        umask = umask注入 or 掩码闸.默认umask
    else:
        袋路径 = FIX / "掩拒工程袋" / f"{袋}.json"
        if not 袋路径.exists():
            return {"ok": False, "错码": "无此袋"}
        袋 = json.loads(袋路径.read_text(encoding="utf-8"))
        件们 = 袋["件"]
        umask = umask注入 or 袋.get("umask", 掩码闸.默认umask)
    return 掩码闸.落盘一批(件们, umask, 故障=故障, 册行号注入=册行号注入)


def 注入错掩码() -> dict:
    """seed错掩码可注入：写一行错掩码仍活（条冒充合规），验错码钉死。"""
    con = connect()
    册行号 = _next(con, "册")
    账行号 = _next(con, "账")
    条号 = _next(con, 掩码闸.掩拒前缀)
    con.execute(
        "INSERT INTO 装册本(册行号,包号,版本,态,声明掩码) VALUES(?,?,?,?,?)",
        (册行号, "包丙", "9.9.9", "活", "0644"),
    )
    con.execute(
        "INSERT INTO 文件账(账行号,路径摘要,包号,态,实掩码,册行号) VALUES(?,?,?,?,?,?)",
        (账行号, _digest("/opt/包丙/9.9.9"), "包丙", "挂", "0600", 册行号),
    )
    con.execute(
        "INSERT INTO 掩拒簿(条号,册行号,期望掩码,实掩码,态,时) VALUES(?,?,?,?,?,?)",
        (条号, 册行号, "0644", "0644", "过", _now()),
    )
    con.commit()
    con.close()
    return {"ok": True, "册行号": 册行号, "条号": 条号, "错码": 掩码闸.错码掩码持久}
