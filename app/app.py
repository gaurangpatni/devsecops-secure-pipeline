"""fleet-status: a small read-only API for the remote-operations team.

It reports the state of each robotaxi in the fleet. The data is a fixed
sample list; there is no database, no login and no cookies, so the
security checks in the pipeline have a small, real web app to work on.

Azure App Service starts this file with Gunicorn and looks for the object
called ``app`` in ``app.py``.
"""

from flask import Flask, abort, jsonify

app = Flask(__name__)

# Sample data. A real service would read this from the vehicles themselves.
VEHICLES = {
    "RT-101": {"id": "RT-101", "status": "driving", "battery_percent": 82, "zone": "Mitte"},
    "RT-102": {"id": "RT-102", "status": "charging", "battery_percent": 37, "zone": "Kreuzberg"},
    "RT-103": {"id": "RT-103", "status": "needs_help", "battery_percent": 64, "zone": "Neukoelln"},
}

# Headers that tell the browser to be strict with this site. ZAP checks the
# live app for them, and the unit tests check them on every response.
SECURITY_HEADERS = {
    # Pages may load nothing from anywhere (they need no scripts, styles or
    # images), may not change their base address or send forms anywhere, and
    # may not be shown inside another site's frame.
    "Content-Security-Policy": "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    # Never show this site inside a frame on another site (clickjacking).
    "X-Frame-Options": "DENY",
    # Do not guess file types; trust the Content-Type we send.
    "X-Content-Type-Options": "nosniff",
    # Use HTTPS only for the next year.
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    # Do not tell other sites which page the user came from.
    "Referrer-Policy": "no-referrer",
    # Vehicle status changes all the time: never store it in a cache.
    "Cache-Control": "no-store",
    # Switch off browser features this API never needs.
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # Other sites may not embed or read these responses.
    "Cross-Origin-Resource-Policy": "same-origin",
}


@app.after_request
def add_security_headers(response):
    """Add the security headers to every response, errors included."""
    response.headers.update(SECURITY_HEADERS)
    return response


STATUS_PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>fleet-status</title></head>
<body>
<h1>fleet-status</h1>
<p>Robotaxis reporting: {count}. Data: <a href="/vehicles">/vehicles</a>,
health: <a href="/health">/health</a>.</p>
</body>
</html>
"""


@app.get("/")
def index():
    """A small status page for people. Being a real web page, it is where
    ZAP checks the browser-protection headers (CSP, framing)."""
    return STATUS_PAGE.format(count=len(VEHICLES)), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.get("/health")
def health():
    """Used by people and monitoring to check the app is up."""
    return jsonify(status="ok")


@app.get("/vehicles")
def list_vehicles():
    """Every vehicle and its current state."""
    return jsonify(vehicles=list(VEHICLES.values()))


@app.get("/vehicles/<vehicle_id>")
def get_vehicle(vehicle_id):
    """One vehicle. Unknown IDs get a 404, never an error page."""
    vehicle = VEHICLES.get(vehicle_id.upper())
    if vehicle is None:
        abort(404)
    return jsonify(vehicle)


@app.errorhandler(404)
def not_found(_error):
    """Answer unknown pages with a short JSON message."""
    return jsonify(error="not found"), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    """The API is read-only: anything but GET is refused."""
    return jsonify(error="method not allowed"), 405
