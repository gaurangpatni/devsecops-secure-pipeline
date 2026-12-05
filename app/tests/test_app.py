import pytest

from fleet_status import SECURITY_HEADERS, create_app


@pytest.fixture()
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_index_lists_endpoints(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json["service"] == "fleet-status"
    assert "/healthz" in resp.json["endpoints"]


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json == {"status": "ok"}


def test_list_vehicles_returns_summary_only(client):
    resp = client.get("/api/v1/vehicles")
    assert resp.status_code == 200
    vehicles = resp.json["vehicles"]
    assert len(vehicles) == 4
    assert set(vehicles[0]) == {"id", "state"}


def test_get_vehicle(client):
    resp = client.get("/api/v1/vehicles/rt-0003")
    assert resp.status_code == 200
    assert resp.json["state"] == "maintenance"


def test_unknown_vehicle_is_404_json(client):
    resp = client.get("/api/v1/vehicles/rt-9999")
    assert resp.status_code == 404
    assert resp.json == {"error": "Not Found", "status": 404}


@pytest.mark.parametrize("bad_id", ["rt-1", "RT-0001", "rt-00011", "..%2f..%2fetc", "<script>"])
def test_malformed_vehicle_id_is_rejected(client, bad_id):
    resp = client.get(f"/api/v1/vehicles/{bad_id}")
    assert resp.status_code in (400, 404)
    assert resp.is_json
    assert "<" not in resp.get_data(as_text=True)


def test_post_is_not_allowed(client):
    resp = client.post("/api/v1/vehicles")
    assert resp.status_code == 405
    assert resp.is_json


@pytest.mark.parametrize("path", ["/", "/healthz", "/api/v1/vehicles", "/does-not-exist"])
def test_security_headers_on_every_response(client, path):
    resp = client.get(path)
    for name, value in SECURITY_HEADERS.items():
        assert resp.headers.get(name) == value, name


def test_csp_blocks_everything_for_a_json_api(client):
    csp = client.get("/").headers["Content-Security-Policy"]
    for directive in ("default-src 'none'", "frame-ancestors 'none'", "form-action 'none'", "base-uri 'none'"):
        assert directive in csp


def test_no_cookies_are_set(client):
    for path in ("/", "/api/v1/vehicles", "/api/v1/vehicles/rt-0001"):
        assert "Set-Cookie" not in client.get(path).headers
