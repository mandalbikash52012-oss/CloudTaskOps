"""SSRF-resistant HTTP service checker.

The checker validates the target, resolves DNS itself, rejects non-public
addresses, then pins the connection to the validated IP with curl's
``--resolve``. Redirects are disabled and timeouts/body size are capped.
"""

from __future__ import annotations

import ipaddress
import socket
import subprocess
from urllib.parse import urlparse

from flask import current_app


class UnsafeTargetError(ValueError):
    """Raised when a monitoring target is not permitted."""


def validate_target(url: str) -> tuple[str, int, str, int, str]:
    """Return (url, port, host, scheme, pinned_ip) or raise UnsafeTargetError."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeTargetError("Only http and https URLs are allowed.")
    if parsed.username or parsed.password:
        raise UnsafeTargetError("Credentials in monitoring URLs are not allowed.")
    host = parsed.hostname
    if not host:
        raise UnsafeTargetError("A hostname is required.")
    if len(url) > 500:
        raise UnsafeTargetError("URL is too long.")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port not in range(1, 65536):
        raise UnsafeTargetError("Invalid port.")

    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise UnsafeTargetError(f"Host could not be resolved: {exc}") from exc

    addresses = {info[4][0] for info in infos}
    if not addresses:
        raise UnsafeTargetError("Host resolved to no addresses.")
    for raw in addresses:
        address = ipaddress.ip_address(raw)
        if not address.is_global:
            raise UnsafeTargetError("Private, loopback or reserved addresses are not permitted.")

    # Pin to the first validated address to prevent DNS rebinding between
    # validation and connection.
    pinned = sorted(addresses)[0]
    return url, port, host, parsed.scheme, pinned


def check_url(url: str, timeout: int | None = None) -> dict:
    """Perform one checked HTTP request and return structured measurements."""
    timeout = timeout or current_app.config["MONITOR_TIMEOUT_SECONDS"]
    url, port, host, _scheme, pinned = validate_target(url)

    resolve_host = f"[{host}]" if ":" in host else host
    resolve_value = f"{resolve_host}:{port}:{pinned}"
    path = urlparse(url).path or "/"
    if urlparse(url).query:
        path += "?" + urlparse(url).query

    command = [
        "curl",
        "--silent",
        "--show-error",
        "--no-location",
        "--output",
        "/dev/null",
        "--connect-timeout",
        "3",
        "--max-time",
        str(timeout),
        "--max-filesize",
        "65536",
        "--resolve",
        resolve_value,
        "--write-out",
        "%{http_code} %{time_total}",
        url,
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout + 3,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "status_code": None, "response_ms": None, "error": "Request timed out"}

    if result.returncode != 0:
        message = (
            result.stderr.strip().splitlines()[-1]
            if result.stderr.strip()
            else (f"curl exited with {result.returncode}")
        )
        return {"ok": False, "status_code": None, "response_ms": None, "error": message[:300]}

    try:
        code_text, seconds_text = result.stdout.strip().split()
        status_code = int(code_text)
        response_ms = int(float(seconds_text) * 1000)
    except (ValueError, AttributeError):
        return {
            "ok": False,
            "status_code": None,
            "response_ms": None,
            "error": "Unexpected probe response",
        }

    return {
        "ok": 200 <= status_code < 400,
        "status_code": status_code,
        "response_ms": response_ms,
        "error": None if 200 <= status_code < 400 else f"HTTP {status_code}",
    }
