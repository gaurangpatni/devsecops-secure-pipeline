"""fleet-status: a small read-only API that reports the state of test vehicles.

It is the service the pipeline in this repository protects. It is kept small on
purpose: three JSON endpoints, no database, no authentication, no cookies.
The interesting part is how it is built, scanned and released, not what it does.
"""

from __future__ import annotations

import re

from flask import Flask, Response, abort, jsonify
from werkzeug.exceptions import HTTPException

from .fleet import VEHICLES

__version__ = "1.0.0"

# Vehicle IDs look like "rt-0042". Anything else is rejected before lookup.
VEHICLE_ID = re.compile(r"^rt-\d{4}$")

# Sent on every response, including errors. Each one is checked by the unit
# tests and by the OWASP ZAP baseline scan in CI (see security/zap-rules.tsv).
SECURITY_HEADERS = {
    # JSON API only: nothing may be loaded, framed, or submitted from a response.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Embedder-Policy": "require-corp",
    "Cross-Origin-Resource-Policy": "same-origin",
    # Vehicle state changes all the time and must never be served from a cache.
    "Cache-Control": "no-store",
    # Browsers ignore this over plain HTTP; it applies once TLS is terminated
    # in front of the container (Azure Container Apps ingress).
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}


def create_app() -> Flask:
    app = Flask(__name__)
    app.json.sort_keys = False

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.errorhandler(HTTPException)
    def json_error(err: HTTPException):
        # JSON errors with no stack trace or framework banner.
        return jsonify(error=err.name, status=err.code), err.code

    @app.get("/")
    def index():
        return jsonify(
            service="fleet-status",
            version=__version__,
            endpoints=["/healthz", "/api/v1/vehicles", "/api/v1/vehicles/<vehicle_id>"],
        )

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.get("/api/v1/vehicles")
    def list_vehicles():
        return jsonify(vehicles=[{"id": v["id"], "state": v["state"]} for v in VEHICLES.values()])

    @app.get("/api/v1/vehicles/<vehicle_id>")
    def get_vehicle(vehicle_id: str):
        if not VEHICLE_ID.fullmatch(vehicle_id):
            abort(400)
        vehicle = VEHICLES.get(vehicle_id)
        if vehicle is None:
            abort(404)
        return jsonify(vehicle)

    return app
