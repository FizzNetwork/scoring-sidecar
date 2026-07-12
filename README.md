# Scoring Sidecar

A minimal reverse-proxy Docker sidecar. Zero embedded logic — it forwards whatever it
receives to an upstream you configure and returns the response unmodified.

## Why

Drop this in front of any scoring/decision service you run internally. It gives you a
stable, generic container to point traffic at, without baking your actual logic into
the image that ships.

## Config

| Env var | Required | Default | Notes |
|---|---|---|---|
| `UPSTREAM_URL` | yes | none | Forward target. Never baked into the image. |
| `LISTEN_PORT` | no | `8080` | Port the sidecar listens on. |

Unset `UPSTREAM_URL` fails loud (502), by design — it never silently passes traffic
nowhere.

## Run

```
docker build -t scoring-sidecar .
docker run -e UPSTREAM_URL=http://your-upstream:port -p 8080:8080 scoring-sidecar
```

## Logging

Connection metadata only — method, path, status, latency. Request/response bodies are
never logged or persisted.

## Test locally

```
python test/mock_upstream_standalone.py 9099   # standalone mock upstream
python proxy.py                                 # separate terminal, UPSTREAM_URL=http://127.0.0.1:9099
```
