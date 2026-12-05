# Gate self-test fixture for Checkov: unpinned base image, runs as root, no
# health check. Never built.
FROM python:latest
ADD https://example.com/app.tar.gz /app/
RUN pip install --trusted-host pypi.org flask
CMD ["python", "-m", "flask", "run", "--host", "0.0.0.0"]
