# Minimal reverse-proxy sidecar. No scoring logic, no baked-in upstream target.
FROM python:3.12-alpine

WORKDIR /app
# copy ONLY the proxy -- no other source files enter the image
COPY proxy.py /app/proxy.py

# LISTEN_PORT has a safe default. The upstream target is intentionally NOT declared here --
# it must be supplied at runtime via the environment (docker run -e ...=...). Never baked in.
ENV LISTEN_PORT=8080
EXPOSE 8080

ENTRYPOINT ["python", "/app/proxy.py"]
