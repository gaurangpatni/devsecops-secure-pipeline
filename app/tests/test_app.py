"""Unit tests for fleet-status. Run with: pytest app/tests"""

import pytest

from app import SECURITY_HEADERS, app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_status_page_is_html_and_counts_the_fleet(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert "Robotaxis reporting: 3" in response.get_data(as_text=True)


def test_health_says_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_vehicles_returns_the_whole_fleet(client):
    vehicles = client.get("/vehicles").get_json()["vehicles"]
    assert {v["id"] for v in vehicles} == {"RT-101", "RT-102", "RT-103"}


def test_one_vehicle_by_id_in_any_letter_case(client):
    response = client.get("/vehicles/rt-102")
    assert response.status_code == 200
    assert response.get_json()["status"] == "charging"


def test_unknown_vehicle_is_a_json_404(client):
    response = client.get("/vehicles/RT-999")
    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_the_api_is_read_only(client):
    response = client.post("/vehicles", json={"id": "RT-200"})
    assert response.status_code == 405


@pytest.mark.parametrize("path", ["/", "/health", "/vehicles", "/vehicles/RT-101", "/does-not-exist"])
def test_every_response_has_every_security_header(client, path):
    response = client.get(path)
    for name, value in SECURITY_HEADERS.items():
        assert response.headers.get(name) == value, name


def test_no_cookies_are_set(client):
    assert "Set-Cookie" not in client.get("/vehicles").headers
