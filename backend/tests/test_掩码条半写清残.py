from fastapi.testclient import TestClient

from app.db import DATA
from app.main import app


def test_掩码条半写清残():
    """半写清残：落盘与掩码条同窗口，条前断则全退，残态不得冒充合规。"""
    with TestClient(app) as client:
        assert client.post("/api/清场归零").json()["ok"] is True
        r = client.post("/api/掩码落盘", json={"袋": "umask_ban", "故障": "条前断"}).json()
        assert r["ok"] is False
        assert r["错码"] == "错码掩码持久"
        # 窗内全退：册、账、条、链皆无残
        for 表 in ("装册本", "文件账", "掩拒簿", "求解簿", "暂存匣", "解包阶"):
            assert client.get(f"/api/列表/{表}").json() == []
        # 落盘残件清零
        落盘根 = DATA / "落盘"
        残 = list(落盘根.glob("*")) if 落盘根.exists() else []
        assert 残 == []
        g = client.get("/api/情概况").json()
        assert g["装册活"] == 0 and g["文件挂"] == 0
        # 清残后可再落，绿
        再 = client.post("/api/掩码落盘", json={"袋": "umask_ban"}).json()
        assert 再["ok"] is True
        k = client.get("/api/装核对").json()
        assert k["核对位"] == "通过"
        assert k["权限灯"] == "绿"
