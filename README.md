# Lightpanda + Kasaro Scraping API

A small FastAPI service that connects to a locally running Lightpanda CDP server. Lightpanda routes its outbound browsing traffic through a Kasaro HTTP residential proxy using `--http-proxy`.

## Architecture

```mermaid
flowchart TD
    A["Client / API Consumer"] -->|"HTTP Request :8000"| B["FastAPI Application"]

    B -->|"Scraping Request"| C["Playwright CDP Client"]

    C -->|"CDP Connection"| D["Lightpanda Browser :9222"]

    D -->|"HTTP Proxy Traffic"| E["Kasaro Residential Proxy"]

    E -->|"Residential IP Routing"| F["Target Website"]

    F -->|"HTML / Web Content"| E
    E -->|"Proxy Response"| D
    D -->|"Rendered Page Content"| C
    C -->|"Extracted Content"| B
    B -->|"JSON / Markdown / HTML"| A

    style A fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    style B fill:#dcfce7,stroke:#16a34a,color:#14532d
    style C fill:#fef3c7,stroke:#d97706,color:#78350f
    style D fill:#ede9fe,stroke:#7c3aed,color:#4c1d95
    style E fill:#ffedd5,stroke:#ea580c,color:#9a3412
    style F fill:#f3f4f6,stroke:#6b7280,color:#1f2937
```

## Project structure

```text
lightpanda-kasaro-api/
├── app/
│   ├── __init__.py
│   ├── main.py
│   └── schemas.py
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh
├── requirements.txt
└── README.md
```

## Requirements

- Docker Engine and Docker Compose
- A Kasaro HTTP proxy endpoint and credentials
- A machine architecture supported by the Lightpanda Python package

The `lightpanda` Python package bundles the Lightpanda executable and exposes its CLI. This project uses that CLI to start `lightpanda serve`; it does not download an unpinned binary during the Docker build.

## Configure

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Set your real proxy URL:

```env
KASARO_PROXY_URL=http://v1_rotate:URL_ENCODED_PROXY_KEY@proxy.kasaro.com:9876
```

URL-encode reserved characters in the proxy password (for example `@`, `#`, `/`, `:`). Do not commit `.env` or put credentials in the Dockerfile.

## Run without Docker

Requires Python 3.10 or newer and a platform supported by the `lightpanda` package (Linux or macOS; Windows via WSL2). Native Windows is not supported by the `lightpanda` wheel.

Install Python dependencies:

```bash
python -m venv .venv
# macOS/Linux:
. .venv/bin/activate
# Windows (WSL2):
# .venv/Scripts/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `KASARO_PROXY_URL` (see Configure).

Start Lightpanda in the background:

```bash
lightpanda serve \
  --host 127.0.0.1 \
  --port 9222 \
  --http-proxy "$KASARO_PROXY_URL" \
  --log-level info > lightpanda.log 2>&1 &
```

On Windows (WSL2), run Lightpanda in a separate terminal since `&` backgrounding is shell-specific.

Wait for Lightpanda's CDP endpoint to become ready:

```bash
for i in $(seq 1 45); do
  curl -fsS "http://127.0.0.1:9222/json/version" && break
  sleep 1
done
```

Start the FastAPI app:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Check the API:

```bash
curl http://localhost:8000/health
```

## Build and run (Docker)

```bash
docker compose up --build -d
```

Check the API:

```bash
curl http://localhost:8000/health
```

Open Swagger UI:

http://localhost:8000/docs

## Extract a page as Markdown

```bash
curl -X POST http://localhost:8000/v1/extract \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com",
    "output_format": "markdown",
    "wait_until": "domcontentloaded",
    "timeout_ms": 30000
  }'
```

For HTML, set `"output_format": "html"`.

## Verify proxy routing

Submit a request to a public IP-echo endpoint, for example:

```bash
curl -X POST http://localhost:8000/v1/extract \
  -H "Content-Type: application/json" \
  -d '{"url":"https://api.ipify.org?format=json","output_format":"html"}'
```

The response body should show the proxy's public exit IP, not the host machine's direct public IP. Actual rotation behavior depends on the Kasaro account's proxy configuration.

## Configuration details

Lightpanda receives the proxy URL directly:

```bash
lightpanda serve \
  --host 127.0.0.1 \
  --port 9222 \
  --http-proxy "$KASARO_PROXY_URL"
```

The API connects to Lightpanda over the local CDP HTTP endpoint. The proxy is not configured in Playwright because Lightpanda handles outbound proxying.

## Important production notes

- The API intentionally does not publish port `9222`; only FastAPI is exposed.
- Add API-key authentication, rate limiting, request-size limits, and structured logging before public deployment.
- The URL validator blocks obvious non-public DNS resolutions, but it is not a complete SSRF defense. Use network-level egress restrictions and revalidate redirects/DNS at the network boundary before exposing this service to untrusted callers.
- Apply per-customer concurrency limits. Each extraction opens a browser page.
- Pin and regularly update dependency versions after testing.
- Do not log `KASARO_PROXY_URL` or include it in error responses.
- Respect target websites' terms and `robots.txt`; this sample does not automatically enforce robots rules.

## Troubleshooting

### Lightpanda does not start

```bash
docker compose logs -f scraping-api
```

Check that the `lightpanda` package installed successfully and that the container architecture is supported.

### Proxy authentication or connection errors

- Confirm the Kasaro username, password, host, and port.
- URL-encode reserved password characters.
- Confirm the proxy allows connections from your deployment environment.
- Test with a simple public URL and inspect Lightpanda logs without printing credentials.

### Browser connection errors

The FastAPI process expects Lightpanda at `127.0.0.1:9222` inside the same container. Do not change this to `localhost` on the host machine or to the Compose service name.

If extraction fails with a Playwright driver error (e.g. `libatomic.so.1` missing), ensure the Docker image installs the required shared libraries. See `Dockerfile` for the `apt-get install` step that includes `libatomic1`.

## References

### Lightpanda

- [Official Website](https://lightpanda.io)
- [Documentation](https://lightpanda.io/docs/)
- [Proxy Configuration](https://lightpanda.io/docs/guides/configure-a-proxy/)
- [Playwright Integration](https://lightpanda.io/docs/usage/cdp/playwright)
- [Python SDK](https://lightpanda.io/docs/guides/use-python/)
- [Markdown and AX Tree](https://lightpanda.io/docs/guides/markdown-axtree)

### Kasaro

- [Official Website](https://kasaro.com/)
- [Documentation](https://kasaro.com/docs/)
- [Python Integration](https://kasaro.com/docs/guides/python/)
- [Geographic Targeting](https://kasaro.com/docs/reference/targeting/)
- [Sessions and Rotation](https://kasaro.com/docs/reference/sessions/)
