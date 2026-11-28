"""The web API: validation, daily message, chat routing, undo."""


def _goal(client, **kw):
    body = {"name": "Emergency fund", "target": 1000, "deadline": "2027-02-25", "saved": 0}
    body.update(kw)
    return client.post("/api/goal", json=body)


def test_onboarding_and_home(client):
    assert client.get("/api/state").json()["has_goal"] is False
    assert _goal(client, saved=50).status_code == 200
    h = client.get("/api/home").json()
    assert h["goal"]["saved"] == 50 and len(h["goal"]["options"]) == 3


def test_goal_date_must_be_future(client):
    assert _goal(client, deadline="2026-11-01").status_code == 422


def test_fund_take_more_than_saved_is_refused(client):
    _goal(client, saved=20)
    r = client.post("/api/fund", json={"amount": 50, "direction": "take"})
    assert r.status_code == 400 and "only has" in r.json()["detail"]


def test_spending_validation(client):
    _goal(client)
    assert client.post("/api/spending", json={"items": [{"amount": 5, "category": "nope"}]}).status_code == 422
    assert client.post("/api/spending", json={"items": [{"amount": 5, "category": "dining", "date": "2027-03-01"}]}).status_code == 422
    assert client.post("/api/spending", json={"items": [{"amount": 5, "category": "dining", "payment": "card"}]}).status_code == 200
    assert client.get("/api/state").json()["default_payment"] == "card"     # remembered (T04)


def test_delete_and_undo(client):
    _goal(client)
    sid = client.post("/api/spending", json={"items": [{"amount": 9, "category": "dining"}]}).json()["ids"][0]
    row = client.delete(f"/api/entry/spend/{sid}").json()
    assert client.get("/api/activity").json()["items"] == []
    client.post("/api/entry/restore", json=row)
    assert len(client.get("/api/activity").json()["items"]) == 1


def test_daily_asks_about_yesterday_once_then_advises(client):
    from bw import db
    _goal(client)
    db.x("UPDATE goals SET created='2026-11-20T00:00:00'")
    d = client.get("/api/daily").json()
    assert d["kind"] == "question" and d["date"] == "2026-11-25"
    d = client.post("/api/daily/answer", json={"answer": "nothing"}).json()
    assert d["kind"] == "advice"
    adv = client.post("/api/daily/advice").json()
    assert adv["title"] and adv["source"] == "calculated"
    assert client.post("/api/daily/advice").json()["title"] == adv["title"]     # written once a day


def test_chat_routes_in_code(client):
    _goal(client)
    r = client.post("/api/chat", json={"text": "spent $20 on lunch and $4 on snacks"}).json()
    assert r["type"] == "draft" and len(r["draft"]["items"]) == 2
    r = client.post("/api/chat", json={"text": "can I afford a $60 dinner?"}).json()
    assert r["source"] == "calculated" and r["actions"]
    r = client.post("/api/chat", json={"text": "my ssn is 123-45-6789"}).json()
    assert r["source"] == "guardrail"
    r = client.post("/api/chat", json={"text": "How can I reach my goal faster?"}).json()
    assert r["source"] == "guide" and r["actions"]
    assert len(client.get("/api/chat").json()["messages"]) == 8


def test_import_endpoint_and_insights(client):
    from pathlib import Path
    _goal(client)
    f = Path(__file__).resolve().parent.parent / "samples" / "sample_bank_checking.csv"
    r = client.post("/api/import", files={"file": ("bank.csv", f.read_bytes(), "text/csv")}, data={"kind": "bank"}).json()
    assert r["result"]["added"] > 100 and r["review"]["points"]
    assert client.post("/api/import", files={"file": ("x.csv", b"hello", "text/csv")}, data={"kind": "bank"}).status_code == 400
    ins = client.get("/api/insights").json()
    assert ins["spending"]["entries"] > 0 and ins["imports"]


def test_web_app_is_served(client):
    r = client.get("/coach")
    assert r.status_code == 200 and "<div id=\"root\">" in r.text


def test_daily_advice_refreshes_when_its_fact_is_old(client):
    _goal(client)
    first = client.post("/api/daily/advice").json()
    assert first["focus"] == "goal_start"
    client.post("/api/fund", json={"amount": 20})
    assert client.get("/api/daily").json().get("pending") is True
    assert client.post("/api/daily/advice").json()["focus"] != "goal_start"


def test_restore_rejects_bad_rows(client):
    _goal(client)
    assert client.post("/api/entry/restore", json={"kind": "spend", "row": {"id": "a"}}).status_code == 400
    evil = {"id": "x", "date": "2026-11-26", "amount": 5, "category": "dining", "created": "now",
            "amount) VALUES(1);--": 1}
    assert client.post("/api/entry/restore", json={"kind": "spend", "row": evil}).status_code == 400


def test_reached_goal_is_celebrated(client):
    _goal(client, target=100)
    client.post("/api/fund", json={"amount": 100})
    adv = client.post("/api/daily/advice").json()
    assert adv["focus"] == "goal_done" and adv["action"]["to"] == "/you"
