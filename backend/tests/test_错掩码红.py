from fastapi.testclient import TestClient

from app.main import app


def test_错掩码落盘红():
    """错掩码红：umask漏粘错位，落盘即拒，错码掩码持久钉死。"""
    with TestClient(app) as client:
        assert client.post("/api/清场归零").json()["ok"] is True
        r = client.post("/api/掩码落盘", json={"袋": "umask_leak"}).json()
        assert r["ok"] is False
        assert r["错码"] == "错码掩码持久"
        assert r["拒"] == 2
        for 行 in r["行"]:
            assert 行["态"] == "掩拒"
            assert 行["实掩码"] != 行["期望掩码"]
        # 错掩码不得仍活
        册 = client.get("/api/列表/装册本").json()
        assert 册 and all(行["态"] == "掩拒" for 行 in 册)
        # 掩拒条在案：册行号、期望掩码、实掩码、条号齐
        条们 = client.get("/api/列表/掩拒簿").json()
        assert len(条们) == 2
        for 条 in 条们:
            assert 条["态"] == "拒"
            assert 条["期望掩码"] != 条["实掩码"]
            assert 条["条号"].startswith("掩拒-")
            assert 条["册行号"].startswith("册-")
        # 装核对红，权限灯禁止错掩码画合规
        k = client.get("/api/装核对").json()
        assert k["核对位"] == "未齐"
        assert k["权限灯"] == "红"
        assert k["错码"] == "错码掩码持久"
        g = client.get("/api/情概况").json()
        assert g["权限灯"] == "红"


def test_错掩码仍活钉死():
    """错掩码仍活即错：注入活错掩码，败方错码钉死，再落拒。"""
    with TestClient(app) as client:
        assert client.post("/api/清场归零").json()["ok"] is True
        r = client.post("/api/注入错掩码").json()
        assert r["ok"] is True
        assert r["错码"] == "错码掩码持久"
        k = client.get("/api/装核对").json()
        assert k["核对位"] == "未齐"
        assert k["权限灯"] == "红"
        assert k["错码"] == "错码掩码持久"
        违 = [行 for 行 in k["掩码行"] if 行["册行号"] == r["册行号"]]
        assert 违 and 违[0]["行核对"] == "错掩码仍活"
        assert 违[0]["期望掩码"] == "0644" and 违[0]["实掩码"] == "0600"
        # 活违例未清，再落即拒
        再 = client.post("/api/掩码落盘", json={"袋": "umask_ban"}).json()
        assert 再["ok"] is False
        assert 再["错码"] == "错码掩码持久"
