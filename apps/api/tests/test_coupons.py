from fastapi.testclient import TestClient

from tests.conftest import auth, login, me_id, subscribe_push


def test_coupon_flow(client: TestClient, setup_done: None, pushes: list[dict]) -> None:
    ta, tb = login(client, 0), login(client, 1)
    a, b = me_id(client, ta), me_id(client, tb)
    subscribe_push(client, ta)
    subscribe_push(client, tb)

    # A 送 B 三張按摩券
    r = client.post(
        "/api/v1/coupons",
        json={"title": "按摩券", "emoji": "💆", "count": 3, "owner": "partner"},
        headers=auth(ta),
    )
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["owner_id"] == b and c["count"] == 3
    assert any(p["user_id"] == b and "送你 3 張按摩券" in p["title"] for p in pushes)
    # A 自己也有一張
    mine = client.post(
        "/api/v1/coupons", json={"title": "原諒券", "count": 1, "owner": "me"}, headers=auth(ta)
    ).json()
    assert mine["owner_id"] == a and mine["emoji"] == "🎟️"

    listed = client.get("/api/v1/coupons", headers=auth(tb)).json()
    assert {(x["title"], x["owner_id"], x["count"]) for x in listed} == {
        ("按摩券", b, 3),
        ("原諒券", a, 1),
    }

    # B 用一張 → A 收到推播
    with client.websocket_connect(f"/api/v1/ws?token={ta}") as ws:
        r = client.post(
            f"/api/v1/coupons/{c['id']}/adjust", json={"delta": -1}, headers=auth(tb)
        ).json()
        assert ws.receive_json()["type"] == "coupon.changed"
    assert r["count"] == 2
    assert any(
        p["user_id"] == a and "用了 1 張按摩券" in p["title"] and p["body"] == "還剩 2 張"
        for p in pushes
    )

    # 不會變成負數
    for _ in range(5):
        client.post(f"/api/v1/coupons/{c['id']}/adjust", json={"delta": -1}, headers=auth(tb))
    assert client.get("/api/v1/coupons", headers=auth(ta)).json()[0]["count"] == 0
    # A 再送一張
    r = client.post(f"/api/v1/coupons/{c['id']}/adjust", json={"delta": 1}, headers=auth(ta)).json()
    assert r["count"] == 1

    # 編輯、刪除
    r = client.patch(
        f"/api/v1/coupons/{mine['id']}", json={"title": "免生氣券", "count": 5}, headers=auth(tb)
    ).json()
    assert r["title"] == "免生氣券" and r["count"] == 5
    assert client.delete(f"/api/v1/coupons/{mine['id']}", headers=auth(tb)).status_code == 204
    assert len(client.get("/api/v1/coupons", headers=auth(ta)).json()) == 1

    logs = client.get("/api/v1/coupons/logs", headers=auth(ta)).json()
    assert logs[0]["action"] == "deleted" and logs[0]["title"] == "免生氣券"
    used = [x for x in logs if x["action"] == "adjust" and x["delta"] < 0]
    assert len(used) == 3 and all(x["by_user"] == b for x in used)  # 3 → 0 只記真正扣掉的


def test_coupon_validation(client: TestClient, setup_done: None) -> None:
    ta = login(client, 0)
    assert client.post("/api/v1/coupons", json={"title": ""}, headers=auth(ta)).status_code == 422
    assert (
        client.post(
            "/api/v1/coupons", json={"title": "x", "count": -1}, headers=auth(ta)
        ).status_code
        == 422
    )
    assert (
        client.post("/api/v1/coupons/nope/adjust", json={"delta": 1}, headers=auth(ta)).status_code
        == 404
    )
    assert client.get("/api/v1/coupons").status_code == 401
