"""Gunicorn settings for the container. Values can be overridden with GUNICORN_* env vars."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8080')}"
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
threads = 2
timeout = 30
graceful_timeout = 20
# Log to stdout/stderr so the platform (Container Apps, Docker) collects them.
accesslog = "-"
errorlog = "-"
# Do not trust X-Forwarded-* headers from arbitrary clients.
forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1")
# Do not put request data in temp files on the read-only root filesystem.
worker_tmp_dir = "/dev/shm"
# No runtime control socket inside the container: one less interface, and the
# root filesystem is read-only.
control_socket_disable = True
