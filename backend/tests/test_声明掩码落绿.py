from fastapi.testclient import TestClient

from app.main import app


def test_声明掩码落绿():
    """声明掩码正例须绿：落盘实位==声明掩码，条条在案，权限灯绿。"""
    with TestClient(app) as client:
        assert client.post("/api/清场归零").json()["ok"] is True
        r = client.post("/api/掩码落盘", json={"袋": "umask_ban"}).json()
        assert r["ok"] is True
        assert r["拒"] == 0
        assert len(r["行"]) == 2
        for 行 in r["行"]:
            assert 行["实掩码"] == 行["期望掩码"]
            assert 行["态"] == "活"
            assert 行["条号"].startswith("掩拒-")
        k = client.get("/api/装核对").json()
        assert k["核对位"] == "通过"
        assert k["权限灯"] == "绿"
        assert k["错码"] is None
        assert len(k["掩码行"]) == 2
        for 行 in k["掩码行"]:
            assert 行["掩拒有无"] == "有"
            assert 行["期望掩码"] == 行["实掩码"]
            assert 行["行核对"] == "齐"
        # 装情笺权限灯同源
        g = client.get("/api/情概况").json()
        assert g["权限灯"] == "绿"
        # 掩拒号与册行号同屏对应
        条们 = client.get("/api/列表/掩拒簿").json()
        assert len(条们) == 2
        册号集 = {行["册行号"] for 行 in r["行"]}
        for 条 in 条们:
            assert 条["册行号"] in 册号集
            assert 条["态"] == "过"
            assert 条["期望掩码"] == 条["实掩码"]


def test_邻行掩拒禁串():
    """导出掩码闸后复测邻行禁串：一拒一过，票各归各册行。"""
    from app.modules.umask持久化禁 import umask_ban_gate

    assert umask_ban_gate.错码掩码持久 == "错码掩码持久"
    assert umask_ban_gate.应用umask("0644", "0027") == "0640"
    with TestClient(app) as client:
        client.post("/api/清场归零")
        r = client.post("/api/掩码落盘", json={
            "件注入": [
                {"包号": "包甲", "版本": "1.0.0", "声明掩码": "0644"},
                {"包号": "包乙", "版本": "1.0.0", "声明掩码": "0640"},
            ],
            "umask注入": "0027",
        }).json()
        assert r["ok"] is False
        assert r["错码"] == "错码掩码持久"
        行甲, 行乙 = r["行"]
        assert 行甲["态"] == "掩拒"
        assert 行甲["期望掩码"] == "0644" and 行甲["实掩码"] == "0640"
        assert 行乙["态"] == "活"
        assert 行乙["期望掩码"] == "0640" and 行乙["实掩码"] == "0640"
        条们 = {t["册行号"]: t for t in client.get("/api/列表/掩拒簿").json()}
        条甲 = 条们[行甲["册行号"]]
        条乙 = 条们[行乙["册行号"]]
        assert 条甲["期望掩码"] == "0644" and 条甲["实掩码"] == "0640" and 条甲["态"] == "拒"
        assert 条乙["期望掩码"] == "0640" and 条乙["实掩码"] == "0640" and 条乙["态"] == "过"
        assert 条甲["条号"] != 条乙["条号"]
