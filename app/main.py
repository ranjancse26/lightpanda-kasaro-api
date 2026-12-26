from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException
from markdownify import markdownify
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from app.schemas import ExtractRequest, ExtractResponse

app = FastAPI(
    title="Lightpanda + Kasaro Scraping API",
    description="Lightweight webpage extraction using Lightpanda over CDP and a Kasaro HTTP proxy.",
    version="1.0.0",
)


def validate_public_url(url: str) -> str:
    """Basic URL and DNS checks. Add network-level egress controls for production."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only absolute HTTP/HTTPS URLs are supported.")

    hostname = parsed.hostname
    if hostname.lower() in {"localhost", "localhost.localdomain"}:
        raise HTTPException(status_code=400, detail="Localhost URLs are not allowed.")

    try:
        addresses = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        raise HTTPException(status_code=400, detail="The target hostname could not be resolved.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            raise HTTPException(status_code=400, detail="Private, loopback, and non-public IP targets are not allowed.")

    return url


@app.get("/health")
def health():
    return {"status": "ok", "browser": "lightpanda", "proxy_configured": True}


@app.post("/v1/extract", response_model=ExtractResponse)
def extract(request: ExtractRequest):
    target_url = validate_public_url(str(request.url))

    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(
                f"http://{__import__('os').environ.get('LIGHTPANDA_HOST', '127.0.0.1')}:"
                f"{__import__('os').environ.get('LIGHTPANDA_PORT', '9222')}"
            )
            page = browser.new_page()
            page.set_default_navigation_timeout(request.timeout_ms)
            response = page.goto(
                target_url,
                wait_until=request.wait_until,
                timeout=request.timeout_ms,
            )

            html = page.content()
            title = page.title()
            markdown = markdownify(html, heading_style="ATX", strip=["script", "style"]).strip()
            status_code = response.status if response else None

            page.close()
            browser.close()

        content = markdown if request.output_format == "markdown" else html
        return ExtractResponse(
            url=target_url,
            title=title,
            status_code=status_code,
            output_format=request.output_format,
            content=content,
        )

    except PlaywrightTimeoutError:
        raise HTTPException(status_code=504, detail="Navigation timed out.")
    except PlaywrightError as exc:
        raise HTTPException(status_code=502, detail=f"Browser extraction failed: {str(exc)[:300]}")
