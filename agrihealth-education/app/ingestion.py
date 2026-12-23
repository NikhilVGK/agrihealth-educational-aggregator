import hashlib
import ipaddress
import socket
from urllib.parse import urlparse, urlunparse
import requests
from bs4 import BeautifulSoup
from fastapi import HTTPException
from app.config import settings

USER_AGENT = "PortfolioContentAggregator/1.0 (+educational demo; contact: maintainer)"

def _validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only HTTPS source URLs are accepted")
    host = parsed.hostname.lower().rstrip(".")
    if host not in settings.allowed_hosts:
        raise HTTPException(status_code=403, detail="Source host is not allowlisted")
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        for item in addresses:
            ip = ipaddress.ip_address(item[4][0])
            if not ip.is_global:
                raise HTTPException(status_code=400, detail="Non-public destination addresses are not allowed")
    except socket.gaierror as exc:
        raise HTTPException(status_code=400, detail="Source host could not be resolved") from exc
    return urlunparse(("https", host, parsed.path or "/", "", parsed.query, ""))

def extract_page(url: str) -> dict:
    safe_url = _validate_url(url)
    try:
        response = requests.get(safe_url, headers={"User-Agent": USER_AGENT}, timeout=(3, 8), allow_redirects=False)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Source fetch failed: {type(exc).__name__}") from exc
    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type.lower():
        raise HTTPException(status_code=415, detail="Only HTML pages are supported")
    soup = BeautifulSoup(response.text, "html.parser")
    for node in soup(["script", "style", "noscript", "svg"]):
        node.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else "Untitled page"
    desc_tag = soup.find("meta", attrs={"name": "description"})
    description = desc_tag.get("content", "").strip() if desc_tag else ""
    body_text = " ".join(soup.get_text(" ", strip=True).split())[:100_000]
    digest = hashlib.sha256(body_text.encode("utf-8")).hexdigest()
    return {"title": title[:500], "url": safe_url, "description": description[:4000], "body_text": body_text, "content_hash": digest}
