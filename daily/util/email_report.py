from __future__ import annotations

import base64
import io
import json
import os
import re
import smtplib
import time
from datetime import date
from email.header import Header
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont

from util.config_loader import load_env_file
from util.google_calendar import can_send_gmail, gmail_service, logged_in_email
from util.logger import get_logger
from util.clock import today_seoul
from util.mail_list import mail_heading, wanted_email_groups
from util.normalize import clip_calendar_span, from_iso
from util.season import palette, season_name

LOGGER = get_logger()
FONT_REGULAR = [
    Path(r"C:\Windows\Fonts\malgun.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansKR-Regular.otf"),
]
FONT_BOLD = [
    Path(r"C:\Windows\Fonts\malgunbd.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansKR-Bold.otf"),
]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    paths = FONT_BOLD + FONT_REGULAR if bold else FONT_REGULAR + FONT_BOLD
    for path in paths:
        if not path.exists():
            continue
        try:
            return ImageFont.truetype(str(path), size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    text = (text or "").replace("\n", " ").strip()
    if not text:
        return [""]
    lines: list[str] = []
    current = ""
    for char in text:
        trial = current + char
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines[:6]


def _period(row: dict, calendar_from: date | None) -> str:
    start, end = clip_calendar_span(
        from_iso(row.get("start_date") or ""),
        from_iso(row.get("end_date") or ""),
        calendar_from,
    )
    if not start:
        return "기간 미확인"
    if end and end != start:
        return f"{start.isoformat()} ~ {end.isoformat()}"
    return start.isoformat()


def _show_period(row: dict) -> str:
    start = from_iso(row.get("start_date") or "")
    end = from_iso(row.get("end_date") or "")
    if not start:
        return "기간 미확인"
    if end and end != start:
        return f"{start.isoformat()} ~ {end.isoformat()}"
    return start.isoformat()


def rows_like_web(rows: list[dict], when: date | None = None) -> list[dict]:
    day = when or today_seoul()
    key = f"{day.year:04d}-{day.month:02d}"
    picked: list[dict] = []
    for row in rows:
        start = row.get("start_date") or row.get("collected_date") or ""
        end = row.get("end_date") or start
        if not start:
            continue
        if start[:7] <= key and (end or start)[:7] >= key:
            picked.append(row)
    use = picked or list(rows)
    return sorted(use, key=lambda row: (row.get("start_date") or "", row.get("title") or ""))


def make_schedule_card(rows: list[dict], calendar_from: date | None, heading: str = "오늘의 전시") -> bytes:
    colors = palette()
    width = 900
    height = max(1280, 220 + len(rows) * 118)
    image = Image.new("RGB", (width, height), colors["bg"])
    draw = ImageDraw.Draw(image)
    title_font = _font(42, bold=True)
    item_font = _font(28, bold=True)
    meta_font = _font(22)
    small_font = _font(18)
    draw.rectangle((40, 40, width - 40, height - 40), fill=colors["paper"])
    draw.text((70, 70), heading, font=title_font, fill=colors["ink"])
    draw.text((70, 130), today_seoul().isoformat(), font=small_font, fill=colors["accent"])
    y = 180
    for index, row in enumerate(rows, start=1):
        draw.rectangle((70, y, width - 70, y + 4), fill=colors["accent"])
        y += 20
        title_lines = _wrap(draw, f"{index}. {row.get('title') or ''}", item_font, width - 160)
        for line in title_lines:
            draw.text((70, y), line, font=item_font, fill=colors["ink"])
            y += 36
        venue = " ".join(part for part in [row.get("venue") or "", row.get("venue_address") or ""] if part)
        for line in _wrap(draw, venue, meta_font, width - 160)[:3]:
            draw.text((70, y), line, font=meta_font, fill=colors["ink"])
            y += 30
        draw.text((70, y), _show_period(row), font=meta_font, fill=colors["accent"])
        y += 48
        if y > height - 120:
            break
    draw.text((70, height - 90), "매일 아침 자동으로 보낸 일정입니다.", font=small_font, fill=colors["accent"])
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


HEADERS = {"User-Agent": "Mozilla/5.0"}
WIKI_HEADERS = {
    "User-Agent": "Ownex/1.0 (personal art-exhibition helper; student project)",
    "Accept": "application/json",
}
SKIP_HINTS = (
    "logo", "icon", "sprite", "favicon", "button",
    "sns", "share", "facebook", "instagram", "youtube", "ytimg", "youtu.be", "arrow", "footer",
    "untitled_sculpture_by_georg_baselitz",
    "ci-", "symbol", "wa.png", "contact", "menu", "search", "parking",
    "noimg", "no_img", "placeholder",
)
PORTRAIT_HINTS = (
    "portrait", "headshot", "mandelmann", "photograph_published",
    "wild_men_of_paris", "sol_lewitt.jpg", "georg_baselitz_by",
    "photograph_of", "self-portrait",
    "working_in_front", "_working_", "taken_by_",
    "20260630_071238",
    "서도호_작가", "김보희_작가", "윤형근_작가",
    "akr20260826025600005_04",
    "akr20260825000900005_03",
    "akr20260826181400005_05",
    "6205_20741",
)
POSTER_HINTS = ("poster", "포스터", "og-image", "key-visual", "main-kv", "/kv-", "sns-")
ART_HINTS = ("/upload/exhibition/", "/upload/notice/", "/imageShow/", "photogallery", "artwork", "work", "작품", "/common/exhibition/filedown")
# 작가 이름 페이지는 인물 사진이 나오므로, 작품 제목만 적습니다.
ARTIST_QUERIES = (
    (("큐비스트", "큐비드", "피카소", "브라크", "세잔", "Picasso", "Braque", "Cezanne"),
     ("Girl with a Mandolin", "Cubism", "Houses at l'Estaque")),
    (("나전장의 도안실", "나전칠기", "나전장"),
     ("나전칠기", "Najeonchilgi")),
    (("옻나무에서 칠기로", "漆-"),
     ("나전칠기", "Ottchil")),
    (("뱅크시", "BANKSY", "Banksy"),
     ("Girl with Balloon",)),
    (("가우디", "Gaudi", "Gaudí"),
     ("Sagrada Familia", "Casa Batllo")),
    (("서도호", "Do Ho Suh"),
     ("둥지/들", "완벽한 집", "Seoul Home")),
    (("하정우", "Either act or forget"),
     ("하정우 무제 가면", "Either act or forget painting")),
    (("구정아", "Koo Jeong", "우스모스", "OUSSSMOS"),
     ("OUSSSMOS", "Mobiousss")),
    (("박서보", "Park Seo-Bo", "Park Seo Bo"),
     ("Ecriture", "Dansaekhwa")),
    (("유영국", "Yoo Youngkuk", "Yoo Young-kuk"),
     ("산-Blue", "산-Red", "Yoo Youngkuk Mountain")),
    (("솔 르윗", "솔르윗", "LeWitt", "Lewitt"),
     ("Incomplete open cubes", "Four-Sided Pyramid", "Sol LeWitt wall drawing")),
    (("바젤리츠", "Baselitz"),
     ("나뉜 소 두 마리", "프랑스에서의 엘케")),
    (("윤형근", "Yun Hyong"),
     ("Umber-Blue", "Burnt Umber and Ultramarine")),
    (("김보희", "Kim Bohie", "Kim Bo-hie"),
     ("Towards Kim Bohie", "The Days Kim Bohie")),
    (("함양아",),
     ("Undefined Panorama", "정의되지 않은 파노라마 4.0")),
)
ARTWORK_FIRST = ("큐비스트", "큐비드", "피카소", "브라크", "세잔", "Picasso", "뱅크시", "BANKSY", "Banksy", "가우디", "Gaudi", "Gaudí")


def _abs_url(page_url: str, src: str) -> str:
    src = (src or "").strip().split(" ")[0]
    if not src or src.startswith("data:"):
        return ""
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("http"):
        return src
    from urllib.parse import urljoin
    return urljoin(page_url, src)


def _url_score(url: str) -> int:
    low = url.lower()
    if any(hint in low for hint in SKIP_HINTS) or low.endswith(".svg"):
        return -100
    if "frieze-seoul" in low or "6_0a09c8844ba8f0936c20bd791130d6b6" in low:
        return -100
    if "thumbyn=y" in low:
        return -100
    if any(hint in low for hint in PORTRAIT_HINTS):
        return -100
    if "photo-museum-info" in low:
        return -100
    if "centrepompidou-hanwha.kr" in low and "/notice/" in low:
        return -100
    score = 0
    if any(hint in low for hint in POSTER_HINTS):
        score += 12
    if any(hint in low for hint in ART_HINTS):
        score += 25
    if low.endswith((".jpg", ".jpeg")) or ".jpg" in low or ".jpeg" in low:
        score += 20
    if low.endswith(".png"):
        score += 4
    if "/upload/exhibition/" in low and (".jpg" in low or ".jpeg" in low):
        score += 18
    if "/exhibition/detail" in low:
        score += 8
    return score


def _crop_art(data: bytes, box: tuple[float, float, float, float] | None) -> bytes:
    if not data or not box:
        return data
    try:
        picture = Image.open(io.BytesIO(data)).convert("RGB")
        width, height = picture.size
        left, top, right, bottom = box
        cropped = picture.crop((
            max(0, int(width * left)),
            max(0, int(height * top)),
            min(width, int(width * right)),
            min(height, int(height * bottom)),
        ))
        if min(cropped.size) < 200:
            return data
        buffer = io.BytesIO()
        cropped.save(buffer, format="JPEG", quality=92)
        return buffer.getvalue()
    except Exception:
        return data


def _download_picture(url: str) -> tuple[bytes, int] | None:
    if not url or not url.startswith("http") or _url_score(url) < 0:
        return None
    try:
        headers = WIKI_HEADERS if "wiki" in url.lower() else HEADERS
        response = requests.get(url, timeout=12, headers=headers, allow_redirects=True)
        if response.status_code >= 400 or len(response.content) < 4000:
            return None
        picture = Image.open(io.BytesIO(response.content)).convert("RGB")
        width, height = picture.size
        if min(width, height) < 300:
            return None
        ratio = width / max(height, 1)
        if ratio > 2.6 or ratio < 0.38:
            return None
        score = _url_score(url) + min(width, height) // 40
        if 0.65 <= ratio <= 1.55:
            score += 18
        buffer = io.BytesIO()
        picture.thumbnail((2000, 2000))
        picture.save(buffer, format="JPEG", quality=92)
        return buffer.getvalue(), score
    except Exception:
        return None


def _title_tokens(title: str) -> list[str]:
    skip = {"교육", "프로그램", "서울시립", "상시", "까지", "모집", "해외", "한국문화원", "일본", "전시회"}
    tokens = re.findall(r"[가-힣]{2,}|[A-Za-z]{4,}", title or "")
    return [token for token in tokens if token not in skip][:6]


ARTIST_HINTS = (
    "작품", "전경", "대표작", "대표", "피카소", "브라크", "세잔", "들로네",
    "김환기", "유영국", "박래현", "나전", "칠기", "picasso", "braque",
    "cezanne", "painting", "sculpture", "artwork", "collection",
)


def _caption_score(text: str) -> int:
    lowered = (text or "").lower()
    score = 0
    if any(hint in lowered for hint in POSTER_HINTS):
        score += 10
    for hint in ARTIST_HINTS:
        if hint.lower() in lowered:
            score += 22
    return score


def _extract_image_urls(page_url: str, html: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    found: list[tuple[str, str]] = []
    for img in soup.find_all(["img", "source"]):
        caption = " ".join(
            part for part in [img.get("alt") or "", img.get("title") or ""] if part
        )
        parent = img.find_parent(["figure", "a", "li", "div"])
        if parent:
            caption += " " + parent.get_text(" ", strip=True)[:80]
        for attr in ("src", "data-src", "data-original", "srcset"):
            value = img.get(attr) or ""
            for part in value.split(","):
                url = _abs_url(page_url, part)
                if url:
                    found.append((url, caption))
    for match in re.findall(r"url\((['\"]?)([^)'\"]+)\1\)", html, flags=re.I):
        url = _abs_url(page_url, match[1])
        if url:
            found.append((url, ""))
    return found


def _related_pages(page_url: str, html: str, tokens: list[str]) -> list[str]:
    from urllib.parse import urljoin, urlparse

    soup = BeautifulSoup(html, "lxml")
    host = urlparse(page_url).netloc
    related: list[str] = []
    for link in soup.find_all("a", href=True):
        text = " ".join(link.get_text(" ", strip=True).split())
        href = urljoin(page_url, link["href"])
        if urlparse(href).netloc != host:
            continue
        if tokens and any(token in text or token in href for token in tokens):
            related.append(href.split("#")[0])
        if any(part in href for part in ("/exhibition/", "/exhibits", "/press/", "imageShow")):
            related.append(href.split("#")[0])
    return related


def _seed_pages(row: dict) -> list[str]:
    pages = []
    try:
        from util.show_images import official_pages_for

        pages.extend(official_pages_for(row.get("title") or ""))
    except Exception:
        pass
    for key in ("reservation_url", "source_urls"):
        value = row.get(key) or ""
        for part in value.split("|"):
            url = part.strip()
            if url.startswith("http"):
                pages.append(url)
    first = pages[0] if pages else ""
    if "centrepompidou-hanwha.kr" in first:
        pages.extend(
            [
                "https://www.centrepompidou-hanwha.kr/exhibition/list",
                "https://www.centrepompidou-hanwha.kr/press/list",
            ]
        )
    try:
        from util.sources_featured import featured_pages_for

        pages.extend(featured_pages_for(row.get("title") or ""))
    except Exception:
        pass
    return pages


def _title_match(row: dict, url: str, caption: str) -> int:
    blob = f"{url} {caption}".lower()
    score = 0
    for token in _title_tokens(row.get("title") or ""):
        if token.lower() in blob:
            score += 36
    return score


def find_visual(row: dict) -> tuple[str, bytes | None]:
    if row.get("image_bytes"):
        return (row.get("image_url") or ""), row.get("image_bytes")
    tokens = _title_tokens(row.get("title") or "")
    pages: list[str] = []
    seen_pages: set[str] = set()
    for seed in _seed_pages(row):
        if seed not in seen_pages:
            pages.append(seed)
            seen_pages.add(seed)
    image_urls: list[tuple[str, str]] = []
    seen_images: set[str] = set()
    for page in pages[:8]:
        try:
            response = requests.get(page, timeout=12, headers=HEADERS)
            html = response.text
        except Exception:
            continue
        for image_url, caption in _extract_image_urls(page, html):
            if image_url not in seen_images:
                image_urls.append((image_url, caption))
                seen_images.add(image_url)
        for related in _related_pages(page, html, tokens):
            if related not in seen_pages and len(pages) < 10:
                if "/exhibition/detail" in related:
                    pages.insert(1, related)
                else:
                    pages.append(related)
                seen_pages.add(related)
    ranked = sorted(
        image_urls,
        key=lambda item: _url_score(item[0]) + _caption_score(item[1]) + _title_match(row, item[0], item[1]),
        reverse=True,
    )
    best: tuple[str, bytes, int] | None = None
    for image_url, caption in ranked[:16]:
        loaded = _download_picture(image_url)
        if not loaded:
            continue
        data, score = loaded
        score += _caption_score(caption)
        if best is None or score > best[2]:
            best = (image_url, data, score)
    if best:
        return best[0], best[1]
    return "", None


def _artist_queries(row: dict) -> list[str]:
    blob = " ".join(
        part
        for part in (
            row.get("title") or "",
            row.get("summary") or "",
            row.get("score_reason") or "",
            row.get("venue") or "",
        )
        if part
    )
    queries: list[str] = []
    lowered = blob.lower()
    for keys, extras in ARTIST_QUERIES:
        if any(key.lower() in lowered or key in blob for key in keys):
            queries.extend(extras)
    title = re.sub(r"[〈〉《》\(\)]", "", row.get("title") or "")
    name = re.split(r"[:：]", title, 1)[0].strip()
    if 2 <= len(name) <= 24 and "교육" not in name:
        queries.extend([f"{name} artwork", f"{name} painting", name])
    seen: set[str] = set()
    unique: list[str] = []
    for query in queries:
        if query not in seen:
            seen.add(query)
            unique.append(query)
    return unique[:6]


def _wiki_thumb(title: str) -> tuple[str, bytes] | None:
    from urllib.parse import quote

    for lang in ("en", "ko"):
        url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title)}"
        try:
            data = requests.get(url, timeout=12, headers=WIKI_HEADERS).json()
        except Exception:
            continue
        thumb = (data.get("originalimage") or data.get("thumbnail") or {}).get("source") or ""
        if not thumb:
            continue
        loaded = _download_picture(thumb)
        if loaded:
            return thumb, loaded[0]
    return None


def _commons_image(query: str) -> tuple[str, bytes] | None:
    try:
        data = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            timeout=14,
            headers=WIKI_HEADERS,
            params={
                "action": "query",
                "format": "json",
                "origin": "*",
                "generator": "search",
                "gsrsearch": query,
                "gsrnamespace": 6,
                "gsrlimit": 8,
                "prop": "imageinfo",
                "iiprop": "url|mime|size",
                "iiurlwidth": 1600,
            },
        ).json()
    except Exception:
        return None
    pages = (data.get("query") or {}).get("pages") or {}
    ranked = sorted(
        pages.values(),
        key=lambda item: ((item.get("imageinfo") or [{}])[0].get("size") or 0),
        reverse=True,
    )
    for page in ranked:
        info = (page.get("imageinfo") or [{}])[0]
        mime = (info.get("mime") or "").lower()
        if "svg" in mime:
            continue
        url = info.get("thumburl") or info.get("url") or ""
        if any(hint in url.lower() for hint in ("logo", "icon", "map", "flag") + PORTRAIT_HINTS):
            continue
        title = str(page.get("title") or "").lower()
        if any(hint in title for hint in PORTRAIT_HINTS):
            continue
        loaded = _download_picture(url)
        if loaded:
            return url, loaded[0]
    return None


def _side_program(title: str) -> bool:
    text = title or ""
    return any(part in text for part in ("도슨트", "[교육]", "교육프로그램", "다양한 교육과 프로그램", "Museum Encounters"))


def _inherit_artist_art(title: str) -> bool:
    text = title or ""
    return "큐비스트" in text and "도슨트" in text


def find_representative_art(row: dict) -> tuple[str, bytes | None]:
    if row.get("image_bytes"):
        return (row.get("image_url") or ""), row.get("image_bytes")
    title = row.get("title") or ""
    blob = " ".join(
        part
        for part in (title, row.get("summary") or "", row.get("score_reason") or "")
        if part
    )
    lowered = blob.lower()
    mapped: list[str] = []
    for keys, extras in ARTIST_QUERIES:
        if any(key.lower() in lowered or key in blob for key in keys):
            mapped.extend(extras)
    seen: set[str] = set()

    def wiki_pages(pages: list[str]) -> tuple[str, bytes] | None:
        for query in pages:
            if query in seen:
                continue
            seen.add(query)
            found = _wiki_thumb(query)
            if found:
                LOGGER.info(f"[시각] 대표작: {title[:30]} / {query}")
                return found
        return None

    # 1순위: 그 전시 공식 포스터·홍보 그림
    # 2순위: 작가·전시 대표 작품. 인물 사진은 쓰지 않습니다.
    # 3순위: 둘 다 없을 때만 오넥스 그림.
    try:
        from util.show_images import official_image_for

        official = official_image_for(title)
        if official:
            loaded = _download_picture(official)
            if loaded:
                LOGGER.info(f"[시각] 공식 포스터: {title[:30]}")
                return official, loaded[0]
    except Exception:
        pass
    try:
        from util.show_images import curated_artworks_for, curated_crop_for

        for curated in curated_artworks_for(title):
            loaded = _download_picture(curated)
            if loaded:
                LOGGER.info(f"[시각] 지정 대표작: {title[:30]}")
                return curated, _crop_art(loaded[0], curated_crop_for(title))
    except Exception:
        pass
    if mapped and (not _side_program(title) or _inherit_artist_art(title)):
        pages = list(mapped)
        if _inherit_artist_art(title):
            pages = ["Houses at l'Estaque", "Cubism"] + pages
        found = wiki_pages(pages)
        if found:
            return found
    if not _side_program(title):
        url, data = find_visual(row)
        if data:
            return url, data
    image_url = (row.get("image_url") or "").strip()
    if not _side_program(title) and image_url.startswith("http") and _url_score(image_url) > 0:
        loaded = _download_picture(image_url)
        if loaded:
            return image_url, loaded[0]
    return "", None


def enrich_visuals(items: list[dict], budget_sec: int = 420) -> None:
    started = time.monotonic()
    for item in items:
        if time.monotonic() - started > budget_sec:
            LOGGER.info("[시각] 시간이 길어 나머지 사진 확인은 건너뛰고 메일·달력으로 갑니다.")
            break
        row = {
            "title": item.get("title") or "",
            "reservation_url": item.get("reservation_url") or item.get("source_url") or "",
            "source_urls": " | ".join(item.get("source_url_list") or [item.get("source_url") or ""]),
            "image_url": item.get("image_url") or "",
            "image_bytes": item.get("image_bytes"),
        }
        try:
            url, data = find_representative_art(row)
        except Exception as exc:
            item["has_visual"] = bool(item.get("image_url") or item.get("image_bytes"))
            LOGGER.info(f"[시각] 건너뜀: {(item.get('title') or '')[:40]} ({exc})")
            continue
        if data:
            item["image_url"] = url or item.get("image_url") or ""
            item["image_bytes"] = data
            item["has_visual"] = True
            LOGGER.info(f"[시각] 작품 사진 있음: {(item.get('title') or '')[:40]}")
        else:
            item["has_visual"] = False
            LOGGER.info(f"[시각] 작품 사진 없음: {(item.get('title') or '')[:40]}")


def _poster_file(row: dict) -> Path | None:
    rel = (row.get("poster") or "").strip()
    if not rel:
        try:
            from util.web_posters import poster_rel

            rel = poster_rel(row)
        except Exception:
            return None
    for base in (
        ROOT / "web",
        ROOT / "data" / "ownex-pages",
        ROOT,
        ROOT.parent,
        ROOT.parent / "web",
        ROOT.parent.parent / "web",
        ROOT.parent.parent / "data" / "ownex-pages",
    ):
        path = base / rel
        try:
            if path.exists() and path.stat().st_size > 2000:
                return path
        except OSError:
            continue
    return None


def _is_designed_poster(data: bytes) -> bool:
    try:
        picture = Image.open(io.BytesIO(data))
        return picture.size == (900, 1120)
    except Exception:
        return False


def _ownex_card(row: dict) -> bytes | None:
    try:
        from util.web_posters import make_poster

        return make_poster(row, None)
    except Exception:
        return None


def collect_posters(rows: list[dict]) -> list[bytes | None]:
    posters: list[bytes | None] = []
    for row in rows:
        path = _poster_file(row)
        if path:
            saved = path.read_bytes()
            if _is_designed_poster(saved):
                try:
                    from util.web_posters import ensure_poster

                    ensure_poster(row, fetch_missing=True)
                    path = _poster_file(row)
                    if path:
                        saved = path.read_bytes()
                except Exception as exc:
                    LOGGER.info(f"[메일] 작품·포스터를 다시 찾지 못했습니다: {(row.get('title') or '')[:40]} / {exc}")
                if not _is_designed_poster(saved):
                    posters.append(saved)
                    LOGGER.info(f"[메일] 홈과 같은 전시 사진을 넣었습니다: {(row.get('title') or '')[:40]}")
                    continue
                url, image_bytes = find_representative_art(row)
                if url:
                    row["image_url"] = url
                if image_bytes:
                    posters.append(image_bytes)
                    LOGGER.info(f"[메일] 대표 작품이나 전시 포스터를 넣었습니다: {(row.get('title') or '')[:40]}")
                    continue
                card = _ownex_card(row)
                posters.append(card or saved)
                LOGGER.info(f"[메일] 작품 사진이 없어 오넥스 카드를 넣었습니다: {(row.get('title') or '')[:40]}")
            else:
                posters.append(saved)
                LOGGER.info(f"[메일] 홈과 같은 전시 사진을 넣었습니다: {(row.get('title') or '')[:40]}")
            continue
        if row.get("image_bytes"):
            posters.append(row["image_bytes"])
            LOGGER.info(f"[메일] 전시 느낌의 작품 사진을 넣었습니다: {(row.get('title') or '')[:40]}")
            continue
        url, image_bytes = find_representative_art(row)
        if url:
            row["image_url"] = url
        if not image_bytes:
            image_bytes = _ownex_card(row)
            posters.append(image_bytes)
            if image_bytes:
                LOGGER.info(f"[메일] 작품 사진이 없어 오넥스 카드를 넣었습니다: {(row.get('title') or '')[:40]}")
            else:
                LOGGER.info(f"[메일] 작품 사진이 없어 일정 그림을 씁니다: {(row.get('title') or '')[:40]}")
            continue
        posters.append(image_bytes)
        LOGGER.info(f"[메일] 홈과 같은 전시 사진을 넣었습니다: {(row.get('title') or '')[:40]}")
    return posters


PUBLIC_HOME = "https://yinxiakr-crypto.github.io/ownex/"


def _home_url() -> str:
    # Mail must never use ownex.localhost or a PC-only address.
    return PUBLIC_HOME


def _count_saved(saved: dict) -> tuple[int, int]:
    notes = saved.get("notes") if isinstance(saved, dict) else {}
    feels = saved.get("feels") if isinstance(saved, dict) else []
    visits = 0
    if isinstance(notes, dict):
        visits = sum(
            1
            for note in notes.values()
            if isinstance(note, dict) and (note.get("visited") is True or note.get("visited") == "true")
        )
    reviews = len(feels) if isinstance(feels, list) else 0
    return visits, reviews


def _saved_from_data_js(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
        payload = json.loads(re.sub(r"^window\.OWNEX\s*=\s*", "", text.strip()).rstrip(";"))
    except (OSError, json.JSONDecodeError):
        return {}
    saved = payload.get("saved") if isinstance(payload, dict) else {}
    return saved if isinstance(saved, dict) else {}


def _activity_counts() -> tuple[int, int]:
    visits = 0
    reviews = 0
    family = ROOT / "data" / "family"
    feels_path = family / "feels.json"
    if feels_path.exists():
        try:
            payload = json.loads(feels_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = []
        if isinstance(payload, list):
            reviews = max(reviews, len(payload))
    if family.exists():
        for path in family.glob("*.json"):
            if path.name in {"users.json", "feels.json", "mail_subscribers.json"}:
                continue
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            notes = payload.get("notes") if isinstance(payload, dict) else {}
            if not isinstance(notes, dict):
                continue
            count = sum(1 for note in notes.values() if isinstance(note, dict) and note.get("visited"))
            visits = max(visits, count)
    for path in (
        ROOT / "data.js",
        ROOT.parent / "data.js",
        ROOT / "web" / "data.js",
        ROOT.parent.parent / "web" / "data.js",
    ):
        more_visits, more_reviews = _count_saved(_saved_from_data_js(path))
        visits = max(visits, more_visits)
        reviews = max(reviews, more_reviews)
    return visits, reviews


def _html_body(rows: list[dict], calendar_from: date | None, has_card: bool, heading: str = "오늘의 전시") -> str:
    blocks = []
    for index, row in enumerate(rows, start=1):
        url = row.get("reservation_url") or ""
        link = f'<p><a href="{url}">예약/안내 페이지</a></p>' if url else ""
        poster = f'<p><img src="cid:poster{index}" alt="전시 작품" style="max-width:100%;border-radius:8px;"></p>'
        blocks.append(
            f"""
            <div style="margin:0 0 28px 0;padding:0 0 16px 0;border-bottom:1px solid #e6d5b8;">
              <h2 style="margin:0 0 8px 0;font-size:20px;line-height:1.4;">{index}. {row.get('title') or ''}</h2>
              <p style="margin:0 0 6px 0;color:#555;font-size:16px;">{row.get('venue') or ''} {row.get('venue_address') or ''}</p>
              <p style="margin:0 0 10px 0;color:#8a3b12;font-size:16px;"><b>{_show_period(row)}</b></p>
              <p style="margin:0 0 10px 0;font-size:16px;line-height:1.5;">{row.get('summary') or ''}</p>
              {poster}
              {link}
            </div>
            """
        )
    card = (
        '<p><img src="cid:schedulecard" alt="오늘 전시 일정표" style="max-width:100%;border-radius:8px;"></p>'
        if has_card
        else ""
    )
    visits, reviews = _activity_counts()
    home = _home_url()
    colors = palette()
    btn_ink = colors["ink"] if season_name() == "summer" else "#ffffff"
    glance = f"""
      <table role="presentation" cellpadding="0" cellspacing="0" style="margin:16px 0 20px 0;">
        <tr>
          <td style="padding:10px 16px;background:{colors['bg']};color:{colors['paper']};border-radius:12px;text-align:center;">
            <div style="font-size:22px;font-weight:700;">{visits}</div>
            <div style="font-size:12px;">방문</div>
          </td>
          <td style="width:10px;"></td>
          <td style="padding:10px 16px;background:{colors['bg']};color:{colors['paper']};border-radius:12px;text-align:center;">
            <div style="font-size:22px;font-weight:700;">{reviews}</div>
            <div style="font-size:12px;">Review</div>
          </td>
          <td style="width:10px;"></td>
          <td style="background:{colors['accent']};border-radius:12px;text-align:center;">
            <a href="{home}" target="_blank" style="display:block;padding:14px 18px;color:{btn_ink};text-decoration:none;font-weight:700;font-size:15px;">오넥스 홈 · 앱 열기</a>
          </td>
        </tr>
      </table>
    """
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Type" content="text/html; charset=utf-8">
</head>
<body>
    <div style="font-family:'Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',sans-serif;max-width:640px;margin:0 auto;color:#222;">
      <h1 style="font-size:24px;line-height:1.4;">{heading}</h1>
      <p>나만의 전시를 통해 다른 세상과 만나보세요.</p>
      {glance}
      {card}
      {''.join(blocks)}
      <p style="margin:24px 0 0 0;font-size:12px;color:#888;">오넥스에 들어가 ‘메일수신을 거부합니다’에 표시하면 더 이상 보내지 않습니다.</p>
    </div>
</body>
</html>
    """


def _smtp_account() -> tuple[str, str]:
    load_env_file()
    address = (os.getenv("GMAIL_ADDRESS") or "").strip()
    password = (os.getenv("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    return address, password


def _send_built_message(message: MIMEMultipart, to_address: str, extra: list[str] | None = None) -> None:
    smtp_user, smtp_password = _smtp_account()
    envelope = [to_address] + [addr for addr in (extra or []) if addr and addr.lower() != to_address.lower()]
    if smtp_user and smtp_password:
        message["From"] = smtp_user
        last_error = None
        for attempt in range(3):
            try:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as server:
                    server.starttls()
                    server.login(smtp_user, smtp_password)
                    server.sendmail(smtp_user, envelope, message.as_bytes())
                return
            except Exception as exc:
                last_error = exc
        raise last_error
    if not can_send_gmail():
        raise RuntimeError("메일 보내기 방법이 아직 없습니다.")
    message["From"] = to_address
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
    gmail_service().users().messages().send(userId="me", body={"raw": raw}).execute()


def send_exhibition_email(rows: list[dict], cfg, calendar_from: date | None = None, force_freq: str | None = None) -> bool:
    mail_cfg = cfg["email"] if cfg.has_section("email") else None
    if mail_cfg and mail_cfg.get("enabled", "true").lower() != "true":
        return False
    if not rows:
        return False
    smtp_user, smtp_password = _smtp_account()
    if not (smtp_user and smtp_password) and not can_send_gmail():
        LOGGER.info("[메일] 지메일 앱 비밀번호가 없어 건너뜁니다.")
        return False
    try:
        owner = (mail_cfg.get("to", "") if mail_cfg else "").strip() or smtp_user or logged_in_email()
        today = today_seoul()
        if force_freq:
            groups = {force_freq: [owner]}
        else:
            groups = wanted_email_groups(owner, today)
        if not groups:
            LOGGER.info("[메일] 오늘 받을 사람이 없어 건너뜁니다.")
            return False
        rows = rows_like_web(rows, today)
        posters = collect_posters(rows)
        home = _home_url()
        LOGGER.info(f"[메일] 홈 주소는 {home} 입니다.")
        sent_any = False
        for freq, recipients in groups.items():
            heading = mail_heading(freq)
            to_address = recipients[0]
            extra = recipients[1:]
            card = make_schedule_card(rows, calendar_from, heading)
            message = MIMEMultipart("related")
            message["To"] = to_address
            if extra:
                message["Bcc"] = ", ".join(extra)
            message["Subject"] = Header(f"{heading} {today.isoformat()}", "utf-8")
            alt = MIMEMultipart("alternative")
            alt.attach(MIMEText(f"{heading} {today.isoformat()}\n나만의 전시를 통해 다른 세상과 만나보세요.\n", "plain", "utf-8"))
            alt.attach(MIMEText(_html_body(rows, calendar_from, True, heading), "html", "utf-8"))
            message.attach(alt)
            card_part = MIMEImage(card, _subtype="jpeg")
            card_part.add_header("Content-ID", "<schedulecard>")
            card_part.add_header("Content-Disposition", "inline", filename="today-exhibitions.jpg")
            message.attach(card_part)
            for index, poster in enumerate(posters, start=1):
                payload = poster or make_schedule_card([rows[index - 1]], calendar_from, heading)
                image_part = MIMEImage(payload, _subtype="jpeg")
                image_part.add_header("Content-ID", f"<poster{index}>")
                safe_name = re.sub(r"[^\w가-힣]+", "_", (rows[index - 1].get("title") or "poster")[:40]) or "poster"
                image_part.add_header("Content-Disposition", "inline", filename=f"{safe_name}.png")
                message.attach(image_part)
            _send_built_message(message, to_address, extra)
            LOGGER.info(f"[메일] {heading} 목록 {len(rows)}개를 {len(recipients)}명에게 보냈습니다.")
            sent_any = True
        return sent_any
    except Exception as exc:
        LOGGER.info(f"[메일] 보내기 실패: {exc}")
        return False
