FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1 PYTHONDONTWRITEBYTECODE=1 AEGIS_CONTAINER=1 AEGIS_NETWORK=offline AEGIS_STATE=/state AEGIS_BIND=0.0.0.0
WORKDIR /srv/Aegis-GitHub/aegis-capital
# Keep the application and locked dependencies in one layer on small VFS hosts.
RUN --mount=type=bind,target=/build --mount=type=secret,id=ca,target=/run/trust.pem \
    set -eu; if [ -f /run/trust.pem ]; then export PIP_CERT=/run/trust.pem SSL_CERT_FILE=/run/trust.pem; fi; \
    pip install --no-cache-dir uv==0.9.26; \
    useradd --uid 10001 --create-home aegis; install -d -o aegis /state; \
    cd /build/Aegis-GitHub/aegis-capital; cp -R pyproject.toml uv.lock src /srv/Aegis-GitHub/aegis-capital; cd /srv/Aegis-GitHub/aegis-capital; mkdir /srv/docs; cp /build/docs/* /srv/docs/; \
    chmod -R a+rX /srv; uv sync --frozen --no-dev
USER aegis
EXPOSE 3000
ENTRYPOINT ["/srv/Aegis-GitHub/aegis-capital/.venv/bin/aegis-ops"]
CMD ["serve"]
