#!/usr/bin/env python3
"""Media helpers: resolve Google News URLs, fetch cover images and logos,
download/resize/cache them, and embed images into HTML as data URIs.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import mimetypes
import re
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps

from company_aliases import color_for, lookup_domain, monogram

UA = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_HTML_BYTES = 3 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 30_000_000


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    except Exception:
        pass


_URL_CACHE_LOCK = threading.Lock()


def resolve_google_news_url(url: str, cache_path: Path | None = None) -> str:
    """Resolve a news.google.com/rss/articles/... link to the publisher URL.

    This is best-effort. If Google changes the page or batchexecute payload,
    callers should fall back to the original Google News link.
    """
    if "news.google.com/rss/articles/" not in (url or ""):
        return url
    with _URL_CACHE_LOCK:
        cache = _load_json(cache_path, {}) if cache_path else {}
        if url in cache and cache[url]:
            return cache[url]

    try:
        page = requests.get(url, headers=UA, timeout=15)
        page.raise_for_status()
        html = page.text[:MAX_HTML_BYTES]
        m = re.search(r'data-n-a-ts="(\d+)"\s+data-n-a-sg="([^"]+)"', html)
        if not m:
            m = re.search(r'data-n-a-sg="([^"]+)"\s+data-n-a-ts="(\d+)"', html)
            if not m:
                return url
            sg, ts = m.group(1), m.group(2)
        else:
            ts, sg = m.group(1), m.group(2)

        article_id = url.split("/articles/")[1].split("?")[0]
        inner = json.dumps(
            [
                "garturlreq",
                [
                    ["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
                    "X",
                    "X",
                    1,
                    [1, 1, 1],
                    1,
                    1,
                    None,
                    0,
                    0,
                    None,
                    0,
                ],
                article_id,
                int(ts),
                sg,
            ]
        )
        payload = "f.req=" + requests.utils.quote(json.dumps([[["Fbv4je", inner, None, "generic"]]]))
        resp = requests.post(
            "https://news.google.com/_/DotsSplashUi/data/batchexecute",
            data=payload.encode(),
            headers={**UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
            timeout=15,
        )
        resp.raise_for_status()
        urls = re.findall(r'https?://[^\\"\s\]]+', resp.text)
        if urls:
            resolved = urls[0].replace("\\u003d", "=").replace("\\u0026", "&")
            with _URL_CACHE_LOCK:
                cache[url] = resolved
                if cache_path:
                    _save_json(cache_path, cache)
            return resolved
    except Exception:
        pass
    return url


def _absolute_image_url(src: str, base: str) -> str:
    if not src:
        return ""
    src = src.strip()
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("data:"):
        return ""
    return urljoin(base, src)


def _meta_image(html: str, base_url: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for attrs in (
        {"property": "og:image"},
        {"name": "og:image"},
        {"name": "twitter:image"},
        {"property": "twitter:image"},
    ):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            return _absolute_image_url(tag["content"], base_url)
    # JSON-LD image
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except Exception:
            continue
        candidates = data if isinstance(data, list) else [data]
        for entry in candidates:
            if not isinstance(entry, dict):
                continue
            image = entry.get("image")
            if isinstance(image, str):
                return _absolute_image_url(image, base_url)
            if isinstance(image, list) and image:
                first = image[0]
                if isinstance(first, str):
                    return _absolute_image_url(first, base_url)
                if isinstance(first, dict) and first.get("url"):
                    return _absolute_image_url(first["url"], base_url)
    return ""


def fetch_og_image(article_url: str) -> str:
    if not article_url or not article_url.startswith("http"):
        return ""
    if "news.google.com/rss/articles/" in article_url:
        return ""
    try:
        resp = requests.get(article_url, headers=UA, timeout=12, allow_redirects=True)
        if not resp.ok:
            return ""
        content_type = resp.headers.get("content-type", "")
        if "html" not in content_type and "xml" not in content_type:
            return ""
        html = resp.text[:MAX_HTML_BYTES]
        return _meta_image(html, resp.url)
    except Exception:
        return ""


def _safe_image_bytes(content: bytes) -> bytes | None:
    if not content or len(content) < 200 or len(content) > MAX_IMAGE_BYTES:
        return None
    try:
        img = Image.open(io.BytesIO(content))
        img.load()
        if img.width < 80 or img.height < 60:
            return None
        return content
    except Exception:
        return None


def download_image(url: str, dest: Path, max_width: int = 960, quality: int = 78, square: bool = False) -> bool:
    if not url or not url.startswith("http"):
        return False
    if dest.exists() and dest.stat().st_size > 500:
        return True
    try:
        resp = requests.get(url, headers=UA, timeout=15, stream=True)
        if not resp.ok:
            return False
        content_type = resp.headers.get("content-type", "").lower()
        if not any(t in content_type for t in ("image/jpeg", "image/png", "image/webp", "image/gif")):
            return False
        chunks: list[bytes] = []
        total = 0
        for chunk in resp.iter_content(64 * 1024):
            total += len(chunk)
            if total > MAX_IMAGE_BYTES:
                return False
            chunks.append(chunk)
        content = b"".join(chunks)
        if not _safe_image_bytes(content):
            return False
        img = Image.open(io.BytesIO(content))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        if square:
            side = min(img.width, img.height)
            left = (img.width - side) // 2
            top = (img.height - side) // 2
            img = img.crop((left, top, left + side, top + side))
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, max(1, int(img.height * ratio))), Image.LANCZOS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest, "WEBP", quality=quality, method=4)
        return True
    except Exception:
        return False


def fetch_favicon(domain: str, dest: Path, size: int = 256) -> bool:
    if not domain:
        return False
    url = f"https://www.google.com/s2/favicons?domain={domain}&sz={size}"
    return download_image(url, dest, max_width=128, quality=82, square=True)


def _rel_path(path: Path, base: Path) -> str:
    try:
        return str(path.relative_to(base))
    except Exception:
        return str(path)


def build_media(
    item: dict[str, Any],
    out_dir: Path,
    period_slug: str,
    no_images: bool = False,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Build the media object for one main card.

    Cover images are stored under media/<slug>/covers/, logos under
    media/<slug>/logos/. The returned paths are relative to out_dir.
    """
    company = item.get("company") or item.get("company_guess") or item.get("title", "")
    color = color_for(company)
    monogram_text = monogram(company)
    media: dict[str, Any] = {
        "cover_path": "",
        "cover_credit": "",
        "cover_source_url": item.get("url", ""),
        "logo_path": "",
        "logo_domain": "",
        "logo_fallback": monogram_text,
        "logo_color": color,
    }
    if no_images:
        return media

    cover_dir = out_dir / "media" / period_slug / "covers"
    logo_dir = out_dir / "media" / period_slug / "logos"
    cover_dir.mkdir(parents=True, exist_ok=True)
    logo_dir.mkdir(parents=True, exist_ok=True)

    # Resolve Google News links to the publisher for citations and OG images.
    original_url = item.get("url", "")
    if allow_network and "news.google.com/rss/articles/" in original_url:
        resolved = resolve_google_news_url(original_url, out_dir / ".cache" / "urls.json")
        if resolved and resolved != original_url:
            item["url"] = resolved
            item["google_news_url"] = original_url
            media["cover_source_url"] = resolved
            original_url = resolved

    cover_url = item.get("image_url") or ""
    if allow_network and not cover_url and original_url:
        cover_url = fetch_og_image(original_url)
    if cover_url:
        digest = hashlib.sha256(cover_url.encode()).hexdigest()[:16]
        cover_path = cover_dir / f"{digest}.webp"
        if download_image(cover_url, cover_path):
            media["cover_path"] = _rel_path(cover_path, out_dir)
            media["cover_credit"] = item.get("source", "")
            media["cover_source_url"] = original_url

    if allow_network:
        domain = lookup_domain(company, allow_network=True)
        if domain:
            digest = hashlib.sha256(domain.encode()).hexdigest()[:16]
            logo_path = logo_dir / f"{digest}.webp"
            if fetch_favicon(domain, logo_path):
                media["logo_path"] = _rel_path(logo_path, out_dir)
                media["logo_domain"] = domain

    return media


def image_data_uri(path: Path | str, out_dir: Path | None = None) -> str:
    p = Path(path)
    if not p.is_absolute() and out_dir is not None:
        p = out_dir / p
    if not p.exists():
        return ""
    try:
        mime = mimetypes.guess_type(str(p))[0] or "image/webp"
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    except Exception:
        return ""


def png_data_uri(path: Path | str) -> str:
    p = Path(path)
    if not p.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
