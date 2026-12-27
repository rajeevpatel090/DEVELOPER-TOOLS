"""Strict SSRF-protected outbound HTTP helper.

Allows only HTTPS public hosts (HTTP/localhost allowed only when ALLOW_LOCAL_TARGETS=true).
Resolves DNS, rejects private/loopback/link-local/reserved IPs, connects to the checked IP,
disables redirects, enforces a 10s timeout, and caps response body size.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

import httpx

from backend.errors import AppError

_LOCAL_HOSTNAMES = {"localhost", "localhost.localdomain"}
_BLOCKED_HOSTNAMES = {"metadata.google.internal", "metadata", "169.254.169.254", "100.100.100.200"}


@dataclass(frozen=True)
class SafeHttpResponse:
    status_code: int
    body: bytes
    headers: dict[str, str]
    resolved_ip: str


def _is_disallowed_ip(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
    *,
    allow_local: bool,
) -> bool:
    if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        return True
    if not allow_local and (ip.is_private or ip.is_loopback or ip.is_reserved):
        return True
    return False


def validate_url_syntax(url: str, *, allow_local: bool) -> tuple[str, str, int, str]:
    """Validate URL scheme/host and return ``(scheme, hostname, port, normalized_url)``."""
    cleaned = url.strip()
    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise AppError(
            code="invalid_url",
            message="URL must use https:// (or http://localhost in local dev mode).",
            status_code=400,
        )
    if not parsed.hostname:
        raise AppError(code="invalid_url", message="URL must include a hostname.", status_code=400)
    if parsed.username or parsed.password:
        raise AppError(
            code="invalid_url",
            message="URLs must not embed credentials.",
            status_code=400,
        )

    host = parsed.hostname.lower().strip("[]")
    if host in _BLOCKED_HOSTNAMES:
        raise AppError(
            code="ssrf_blocked",
            message="Cloud metadata endpoints are blocked.",
            status_code=400,
        )

    is_local_host = host in _LOCAL_HOSTNAMES
    try:
        ip_literal = ipaddress.ip_address(host)
        if ip_literal.is_loopback:
            is_local_host = True
    except ValueError:
        ip_literal = None

    if scheme == "http" and not (allow_local and is_local_host):
        raise AppError(
            code="https_required",
            message="Only https:// URLs are allowed for external targets.",
            status_code=400,
        )

    if ip_literal is not None and _is_disallowed_ip(ip_literal, allow_local=allow_local):
        raise AppError(
            code="ssrf_blocked",
            message="Target IP address is private, loopback, or link-local and is blocked.",
            status_code=400,
        )

    port = parsed.port or (443 if scheme == "https" else 80)
    normalized = urlunsplit((scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))
    return scheme, host, port, normalized


def extract_domain(url: str) -> str:
    parsed = urlsplit(url.strip())
    if not parsed.hostname:
        raise AppError(code="invalid_url", message="URL must include a hostname.", status_code=400)
    return parsed.hostname.lower().strip("[]")


async def resolve_checked_ip(host: str, port: int, *, allow_local: bool) -> str:
    """Resolve DNS asynchronously and return the first safe IP address."""
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo,
            host,
            port,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise AppError(
            code="dns_failed",
            message=f"Could not resolve hostname '{host}'.",
            status_code=400,
        ) from exc

    if not infos:
        raise AppError(
            code="dns_failed",
            message=f"No IP addresses found for '{host}'.",
            status_code=400,
        )

    checked_ips: list[str] = []
    for info in infos:
        raw_ip = str(info[4][0])
        try:
            ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if _is_disallowed_ip(ip, allow_local=allow_local):
            raise AppError(
                code="ssrf_blocked",
                message=f"Hostname '{host}' resolved to a blocked IP address.",
                status_code=400,
            )
        checked_ips.append(raw_ip)

    if not checked_ips:
        raise AppError(
            code="ssrf_blocked",
            message=f"No allowed IP addresses found for '{host}'.",
            status_code=400,
        )
    return checked_ips[0]


async def safe_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    content: bytes | None = None,
    allow_local: bool = False,
    timeout_seconds: float = 10.0,
    max_response_bytes: int = 65_536,
) -> SafeHttpResponse:
    """Execute an outbound HTTP request pinned to the DNS-verified IP address."""
    scheme, host, port, _normalized = validate_url_syntax(url, allow_local=allow_local)
    resolved_ip = await resolve_checked_ip(host, port, allow_local=allow_local)

    parsed = urlsplit(url.strip())
    host_header = parsed.netloc
    ip_netloc = f"[{resolved_ip}]:{port}" if ":" in resolved_ip else f"{resolved_ip}:{port}"
    pinned_url = urlunsplit((scheme, ip_netloc, parsed.path or "/", parsed.query, ""))

    req_headers = dict(headers or {})
    req_headers["Host"] = host_header

    extensions: dict[str, object] = {}
    if scheme == "https":
        extensions["sni_hostname"] = host

    timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        async with client.stream(
            method.upper(),
            pinned_url,
            headers=req_headers,
            content=content,
            extensions=extensions,
        ) as resp:
            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes():
                total += len(chunk)
                if total > max_response_bytes:
                    chunks.append(chunk[: max(0, max_response_bytes - (total - len(chunk)))])
                    break
                chunks.append(chunk)

            return SafeHttpResponse(
                status_code=resp.status_code,
                body=b"".join(chunks),
                headers={k.lower(): v for k, v in resp.headers.items()},
                resolved_ip=resolved_ip,
            )
