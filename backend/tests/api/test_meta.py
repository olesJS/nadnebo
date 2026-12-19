import json

from fastapi.testclient import TestClient

from app.api.v1.meta import ACCURACY_FILE


def test_accuracy_serves_the_committed_file(client: TestClient):
    r = client.get("/api/v1/meta/accuracy")
    assert r.status_code == 200
    body = r.json()
    assert body["skyfield_version"]
    checks = body["checks"]
    assert len(checks) >= 6
    ids = {c["id"] for c in checks}
    # Az/El, rise/set, Sun, Earth shadow, β, stars (F12): the SPEC §5 "Accuracy" list.
    assert {"sat_el", "sat_az", "passes", "sun_azel", "shadow", "beta", "stars"} <= ids
    for c in checks:
        assert c["n"] > 0 and c["requirement"] > 0
        assert c["mean"] <= c["max"]
        assert c["max"] < c["requirement"], c["name"]  # the committed numbers meet the SPEC


def test_accuracy_response_matches_file(client: TestClient):
    raw = json.loads(ACCURACY_FILE.read_text(encoding="utf-8"))
    body = client.get("/api/v1/meta/accuracy").json()
    assert [c["id"] for c in body["checks"]] == [c["id"] for c in raw["checks"]]
    assert [c["max"] for c in body["checks"]] == [c["max"] for c in raw["checks"]]
