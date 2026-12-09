"""Public web research through the local Copilot CLI. Only approved queries and result URLs leave the process."""

import asyncio
import hashlib
import ipaddress
import json
import re
import shutil
import socket
from datetime import datetime, timezone
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx


async def run_ept(*args):
    executable = shutil.which("ept") or str(Path.home() / ".ept/bin/ept")
    process = await asyncio.create_subprocess_exec(
        executable,
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        out, _ = await asyncio.wait_for(process.communicate(), timeout=90)
        if process.returncode:
            raise ValueError("公开搜索服务不可用")
        return json.loads(out)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def public_addresses(url):
    parsed = urlsplit(url)
    host = parsed.hostname
    if (
        parsed.scheme not in {"http", "https"}
        or parsed.username
        or parsed.password
        or not host
        or "." not in host
    ):
        return []
    if parsed.port not in {None, 80, 443} or host.endswith(
        (".local", ".internal", ".corp", ".localhost")
    ):
        return []
    addresses = await asyncio.get_running_loop().getaddrinfo(
        host, 443, type=socket.SOCK_STREAM
    )
    ips = [row[4][0] for row in addresses]
    return ips if all(ipaddress.ip_address(ip).is_global for ip in ips) else []


async def candidates(query):
    if not 1 <= len(query) <= 100 or re.search(r"[@\n\r]|\d{7,}|https?://", query):
        raise ValueError("查询含私人或不必要的字段")
    result = await run_ept("websearch", "--query", query)
    entries = (
        result.get("results")
        or result.get("grounding_metadata", {}).get("sources")
        or []
    )
    urls = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("url"), str):
            urls[entry["url"]] = dict(
                url=entry["url"],
                title=entry.get("title", ""),
                snippet=str(entry.get("snippet") or entry.get("description") or "")[
                    :400
                ],
            )
    return list(urls.values())[:10]


class BodyText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "nav", "noscript", "svg", "footer", "header"}:
            self.skip += 1
        if not self.skip and tag in {"tr", "p", "li", "h1", "h2", "h3", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "nav", "noscript", "svg", "footer", "header"}:
            self.skip = max(0, self.skip - 1)
        if not self.skip and tag in {"td", "th"}:
            self.parts.append("\t")

    def handle_data(self, text):
        if not self.skip:
            self.parts.append(text)


async def fetch_public_text(url):
    """Pin each HTTP connection to a checked public address, retaining TLS hostname verification."""
    async with httpx.AsyncClient(trust_env=False, timeout=15) as http:
        for _ in range(4):
            ips = await public_addresses(url)
            if not ips:
                raise ValueError("公开地址校验失败")
            parsed = httpx.URL(url)
            ip = next((v for v in ips if ":" not in v), ips[0])
            async with http.stream(
                "GET",
                parsed.copy_with(host=ip),
                headers={"Host": parsed.netloc.decode()},
                extensions={"sni_hostname": parsed.host},
            ) as r:
                if r.is_redirect and r.headers.get("location"):
                    url = urljoin(url, r.headers["location"])
                    continue
                r.raise_for_status()
                kind = r.headers.get("content-type", "").lower()
                if not any(
                    t in kind for t in ("text/html", "text/plain", "text/markdown")
                ):
                    raise ValueError("网页没有可读取的文本")
                body = bytearray()
                async for chunk in r.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 2_000_000:
                        raise ValueError("公开页面过大")
                content = body.decode(r.charset_encoding or "utf-8", errors="replace")
                if "html" in kind:
                    parser = BodyText()
                    parser.feed(content)
                    content = "".join(parser.parts)
                return {"url": url, "content": content.strip()}
    raise ValueError("网页重定向过多")


async def read_page(candidate):
    url = candidate["url"]
    if not await public_addresses(url):
        raise ValueError("来源不是公开页面")
    try:
        result = await run_ept("webfetch", "--url", url, "--format", "markdown")
        page = result.get("data") or result
    except (OSError, ValueError, asyncio.TimeoutError):
        page = {}
    if not isinstance(page.get("content"), str) or not page["content"].strip():
        page = await fetch_public_text(url)
    final_url = page.get("url") or url
    if len(page.get("content", "").strip()) < 80 or not await public_addresses(
        final_url
    ):
        raise ValueError("未获得公开来源正文")
    return dict(
        id=hashlib.sha256(final_url.encode()).hexdigest()[:20],
        title=page.get("title") or candidate["title"],
        url=final_url,
        text=page["content"],
        published_at=page.get("publishedTime"),
        queried_at=datetime.now(timezone.utc).isoformat(),
    )
