# fleet-status container image.
#
# Base image: official Python on Alpine, pinned to the Python patch release and
# the Alpine minor release. See docs/adr/0003 for why the tag is pinned and the
# OS packages are upgraded at build time instead of pinning a digest.

# ---- build stage: install hashed dependencies into a virtual environment -----
FROM python:3.13.18-alpine3.24 AS build

WORKDIR /build
COPY requirements.txt .

# --without-pip keeps pip out of the venv that ships; the base image's pip
# installs into it. --require-hashes refuses any package whose hash is not in
# requirements.txt. Bytecode is compiled here because the runtime root
# filesystem is read-only.
RUN python -m venv --without-pip /opt/venv \
 && python -m pip --python /opt/venv/bin/python install \
      --no-cache-dir --require-hashes -r requirements.txt

# ---- runtime stage ------------------------------------------------------------
FROM python:3.13.18-alpine3.24

# Take every Alpine security fix published since the base image was built,
# then remove pip and the bundled pip wheel: nothing installs packages at runtime.
RUN apk upgrade --no-cache \
 && python -m pip uninstall --yes pip \
 && rm -rf /usr/local/lib/python3.13/ensurepip \
 && addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app -s /sbin/nologin app

COPY --from=build /opt/venv /opt/venv
COPY gunicorn.conf.py /srv/gunicorn.conf.py
COPY fleet_status /srv/fleet_status

WORKDIR /srv
ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

# Numeric UID so Kubernetes/Container Apps can verify runAsNonRoot.
USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]

CMD ["gunicorn", "--config", "/srv/gunicorn.conf.py", "fleet_status:create_app()"]
