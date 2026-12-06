"""错误掩码禁持久：落盘掩码闸。

权威落定（单写，不双写）：
- 装册本.声明掩码 当家（主写），是期望掩码唯一权威；
- 文件账.实掩码 旁听（落盘实位只读记账），暂存匣.声明掩码 旁听；
- 掩拒簿 按册行号持条（UNIQUE，邻行禁串、双写当场红）；
- 装情笺权限灯与装核对同源（掩码核对）。

落盘与掩码条同窗口：落盘窗口内要么全成要么全退，
未提交的掩码残态不得冒充合规；错掩码仍活即错，错码掩码持久钉死。
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from pathlib import Path

from app.db import DATA, connect, rows

错码掩码持久 = "错码掩码持久"
掩拒前缀 = "掩拒"
默认声明掩码 = "0644"
默认umask = "0022"


class 掩码闸错(Exception):
    """闸内失败：一律钉错码掩码持久。"""

    def __init__(self, 明细: str = "", 错码: str = 错码掩码持久):
        super().__init__(明细 or 错码)
        self.错码 = 错码
        self.明细 = 明细


def 解析掩码(文本) -> int:
    try:
        return int(str(文本).strip(), 8) & 0o777
    except (TypeError, ValueError):
        raise 掩码闸错(f"掩码非八进制：{文本!r}")


def 格式掩码(值: int) -> str:
    return format(值 & 0o777, "04o")


def 应用umask(声明掩码: str, umask: str) -> str:
    """落盘实位 = 声明掩码 & ~umask；umask 错则实位被粘错。"""
    return 格式掩码(解析掩码(声明掩码) & ~解析掩码(umask))


def _现在() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _摘要(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def _下一号(con, 前缀: str) -> str:
    n = int(con.execute("SELECT 值 FROM 元 WHERE 键='序号'").fetchone()["值"]) + 1
    con.execute("UPDATE 元 SET 值=? WHERE 键='序号'", (str(n),))
    return f"{前缀}-{n:04d}"


class 落盘窗口:
    """落盘与掩码条同事务窗口：全成或全退，残态当场清盘。

    窗内落真实文件（O_EXCL 独占，对撞即败），任何异常：
    库回滚 + 已落文件 unlink，未提交残态不得冒充合规。
    """

    def __init__(self, con: sqlite3.Connection, 落盘根: Path | None = None):
        self.con = con
        self.落盘根 = Path(落盘根) if 落盘根 else Path(DATA) / "落盘"
        self.已落文件: list[Path] = []

    def __enter__(self) -> "落盘窗口":
        self.落盘根.mkdir(parents=True, exist_ok=True)
        self.con.execute("BEGIN IMMEDIATE")
        return self

    def 落文件(self, 册行号: str, 内容: str, 实掩码: str) -> Path:
        path = self.落盘根 / f"{册行号}.pkg"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(内容)
        os.chmod(path, 解析掩码(实掩码))
        self.已落文件.append(path)
        return path

    def 撤文件(self, path: Path) -> None:
        try:
            Path(path).unlink()
        except FileNotFoundError:
            pass
        if Path(path) in self.已落文件:
            self.已落文件.remove(Path(path))

    def _清残(self) -> None:
        for p in list(self.已落文件):
            try:
                p.unlink()
            except FileNotFoundError:
                pass
        self.已落文件.clear()

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is None:
            try:
                self.con.commit()
            except Exception:
                self.con.rollback()
                self._清残()
                raise
            return False
        self.con.rollback()
        self._清残()
        return False


def 窗内落一册(窗: 落盘窗口, con: sqlite3.Connection, 件: dict, umask: str,
              册行号注入: str | None = None, 故障: str | None = None) -> dict:
    """窗内落一册：装册本主写声明掩码，文件账旁听实掩码，掩拒簿持条。

    实位 != 声明 → 册行态掩拒（错掩码不得仍活）、账态拒、条态拒、文件撤盘。
    故障='条前断' → 落盘与账已写、掩码条未写时断窗，验半写清残。
    """
    包号 = 件["包号"]
    版本 = 件.get("版本", "1.0.0")
    声明 = 格式掩码(解析掩码(件.get("声明掩码") or 默认声明掩码))
    实 = 应用umask(声明, umask)
    过 = 实 == 声明
    册行号 = 册行号注入 or _下一号(con, "册")
    账行号 = _下一号(con, "账")
    con.execute(
        "INSERT INTO 装册本(册行号,包号,版本,态,声明掩码) VALUES(?,?,?,?,?)",
        (册行号, 包号, 版本, "活" if 过 else "掩拒", 声明),
    )
    路径 = 窗.落文件(册行号, f"{包号}@{版本}\n声明{声明}\n实{实}\n", 实)
    con.execute(
        "INSERT INTO 文件账(账行号,路径摘要,包号,态,实掩码,册行号) VALUES(?,?,?,?,?,?)",
        (账行号, _摘要(f"/opt/{包号}/{版本}"), 包号, "挂" if 过 else "拒", 实, 册行号),
    )
    if 故障 == "条前断":
        raise 掩码闸错("条前断注入：落盘已成、掩码条未写，窗口全退清残")
    条号 = _下一号(con, 掩拒前缀)
    con.execute(
        "INSERT INTO 掩拒簿(条号,册行号,期望掩码,实掩码,态,时) VALUES(?,?,?,?,?,?)",
        (条号, 册行号, 声明, 实, "过" if 过 else "拒", _现在()),
    )
    if not 过:
        窗.撤文件(路径)  # 拒落：错掩码文件不留盘
    return {
        "册行号": 册行号, "账行号": 账行号, "条号": 条号, "包号": 包号,
        "期望掩码": 声明, "实掩码": 实, "态": "活" if 过 else "掩拒",
    }


def 掩码核对(con: sqlite3.Connection) -> dict:
    """权限灯同源核对：装册本（主写）对文件账（旁听）与掩拒簿（条）。

    红律：活无条 / 错掩码仍活 / 条行拧花 / 拒条缺失 / 拒条在案 / 孤儿条。
    """
    册行们 = rows(con, "SELECT * FROM 装册本 ORDER BY 册行号")
    条们 = rows(con, "SELECT * FROM 掩拒簿 ORDER BY 条号")
    账们 = rows(con, "SELECT * FROM 文件账")
    条by册 = {t["册行号"]: t for t in 条们}
    账by册 = {(t.get("册行号") or ""): t for t in 账们}
    册号集 = {r["册行号"] for r in 册行们}
    掩码行 = []
    红 = False
    for 册 in 册行们:
        条 = 条by册.get(册["册行号"])
        账 = 账by册.get(册["册行号"])
        期望 = 册.get("声明掩码") or ""
        实 = (账.get("实掩码") if 账 else "") or ""
        核对 = "齐"
        if 册["态"] == "活":
            if 条 is None:
                核对 = "活无条"
            elif 账 is None or 实 != 期望:
                核对 = "错掩码仍活"
            elif 条["期望掩码"] != 期望 or 条["实掩码"] != 实 or 条["态"] != "过":
                核对 = "条行拧花"
        elif 册["态"] == "掩拒":
            核对 = "拒在案" if (条 and 条["态"] == "拒") else "拒条缺失"
        if 核对 not in ("齐", "拒在案"):
            红 = True
        掩码行.append({
            "册行号": 册["册行号"],
            "掩拒号": 条["条号"] if 条 else "",
            "掩拒有无": "有" if 条 else "无",
            "期望掩码": 期望,
            "实掩码": 实,
            "态": 册["态"],
            "行核对": 核对,
        })
    孤儿条 = [t["条号"] for t in 条们 if t["册行号"] not in 册号集]
    if 孤儿条 or any(t["态"] == "拒" for t in 条们):
        红 = True
    return {
        "灯": "红" if 红 else "绿",
        "掩码行": 掩码行,
        "孤儿条": 孤儿条,
        "错码": 错码掩码持久 if 红 else None,
    }


def 活违例(con: sqlite3.Connection) -> list[dict]:
    """落盘前检：活行无条 / 错掩码仍活 / 条行拧花 / 拒条缺失 / 孤儿条。"""
    核 = 掩码核对(con)
    违 = [行 for 行 in 核["掩码行"] if 行["行核对"] in ("活无条", "错掩码仍活", "条行拧花", "拒条缺失")]
    for 条号 in 核["孤儿条"]:
        违.append({"册行号": "", "掩拒号": 条号, "行核对": "孤儿条"})
    return 违


def 落盘一批(件们: list[dict], umask: str, 故障: str | None = None,
             册行号注入: str | None = None, 补链: bool = True) -> dict:
    """整批落盘：补链（求解→暂存→解包）→ 逐册窗内落 → 回滚楔，同窗口结算。

    落盘前活违例未清则拒落；册行号注入仅许单件（对撞验失败闭）。
    """
    解析掩码(umask)  # umask 非法当场红，不进窗
    con = connect()
    违 = 活违例(con)
    if 违:
        con.close()
        return {"ok": False, "错码": 错码掩码持久, "拒因": "活违例未清", "违例": 违}
    if 册行号注入 and len(件们) != 1:
        con.close()
        return {"ok": False, "错码": 错码掩码持久, "拒因": "注入册行号须单件"}
    行们: list[dict] = []
    楔号 = None
    求解号 = "无"
    try:
        with 落盘窗口(con) as 窗:
            if 补链:
                闭 = sorted({件["包号"] for 件 in 件们})
                求解号 = _下一号(con, "求")
                con.execute(
                    "INSERT INTO 求解簿(求解号,目标包,闭包摘要,态) VALUES(?,?,?,?)",
                    (求解号, 件们[0]["包号"], _摘要("|".join(闭)), "齐"),
                )
                for 件 in 件们:
                    件号 = _下一号(con, "匣")
                    con.execute(
                        "INSERT INTO 暂存匣(件号,包号,摘要,态,声明掩码) VALUES(?,?,?,?,?)",
                        (件号, 件["包号"], _摘要(f"{件['包号']}:{件.get('版本', '1.0.0')}"),
                         "在", 件.get("声明掩码") or 默认声明掩码),
                    )
                    阶号 = _下一号(con, "阶")
                    con.execute(
                        "INSERT INTO 解包阶(阶号,包号,进度,态) VALUES(?,?,?,?)",
                        (阶号, 件["包号"], 100, "齐"),
                    )
            for 件 in 件们:
                行们.append(窗内落一册(窗, con, 件, umask, 册行号注入=册行号注入, 故障=故障))
            拒数 = sum(1 for r in 行们 if r["态"] == "掩拒")
            楔号 = _下一号(con, "楔")
            con.execute(
                "INSERT INTO 回滚楔(楔号,求解号,结果,时) VALUES(?,?,?,?)",
                (楔号, 求解号, "掩拒红" if 拒数 else "落盘成", _现在()),
            )
    except 掩码闸错 as e:
        con.close()
        return {"ok": False, "错码": e.错码, "拒因": str(e)}
    except (sqlite3.IntegrityError, sqlite3.OperationalError, FileExistsError) as e:
        con.close()
        return {"ok": False, "错码": 错码掩码持久, "拒因": f"落盘对撞失败闭:{e}"}
    con.close()
    拒数 = sum(1 for r in 行们 if r["态"] == "掩拒")
    return {
        "ok": 拒数 == 0,
        "错码": 错码掩码持久 if 拒数 else None,
        "行": 行们,
        "拒": 拒数,
        "楔号": 楔号,
    }
