from fastapi.testclient import TestClient

from app.db import connect
from app.main import app


def test_无掩拒再落红():
    """无条再落红：活行掩码条丢失即红，再落拒，错码钉死。"""
    with TestClient(app) as client:
        assert client.post("/api/清场归零").json()["ok"] is True
        r = client.post("/api/掩码落盘", json={"袋": "umask_ban"}).json()
        assert r["ok"] is True
        册行号 = r["行"][0]["册行号"]
        # 掩码条丢失（翻不到）
        con = connect()
        con.execute("DELETE FROM 掩拒簿 WHERE 册行号=?", (册行号,))
        con.commit()
        con.close()
        k = client.get("/api/装核对").json()
        assert k["核对位"] == "未齐"
        assert k["权限灯"] == "红"
        assert k["错码"] == "错码掩码持久"
        违 = [行 for 行 in k["掩码行"] if 行["册行号"] == 册行号]
        assert 违 and 违[0]["掩拒有无"] == "无"
        assert 违[0]["行核对"] == "活无条"
        # 无条再落红
        再 = client.post("/api/掩码落盘", json={"袋": "umask_ban"}).json()
        assert 再["ok"] is False
        assert 再["错码"] == "错码掩码持久"
