from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from util.logger import get_logger
from util.season import palette, season_name
from util.show_images import official_image_for, reset_used_images, take_unique_art

ROOT = Path(__file__).resolve().parent.parent
POSTER_DIR = ROOT / "web" / "posters"
FONT_REGULAR = [
    Path(r"C:\Windows\Fonts\malgun.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansKR-Regular.otf"),
    Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
]
FONT_BOLD = [
    Path(r"C:\Windows\Fonts\malgunbd.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansKR-Bold.otf"),
    Path("/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"),
]
LOGGER = get_logger()


def _font(size: int, bold: bool = False):
    paths = FONT_BOLD + FONT_REGULAR if bold else FONT_REGULAR + FONT_BOLD
    for path in paths:
        if not path.exists():
            continue
        try:
            return ImageFont.truetype(str(path), size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def poster_id(row: dict) -> str:
    key = "|".join((row.get("title") or "", row.get("venue") or "", row.get("start_date") or ""))
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def poster_rel(row: dict) -> str:
    return f"posters/{poster_id(row)}.jpg"


def _designed_title(title: str) -> str:
    raw = title or "OWNEX"
    marked = re.search(r"[〈《](.+?)[〉》]", raw)
    if marked:
        return marked.group(1).strip()
    clean = raw.replace("〈", "").replace("〉", "").replace("《", "").replace("》", "")
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) > 52:
        return clean[:50].rstrip() + "…"
    return clean or "OWNEX"


def _tokens(text: str) -> list[str]:
    tokens: list[str] = []
    buf = ""
    for char in text:
        if char.isspace():
            if buf:
                tokens.append(buf)
                buf = ""
            tokens.append(" ")
            continue
        buf += char
    if buf:
        tokens.append(buf)
    return tokens


def _wrap(draw, text: str, font, max_width: int, limit: int = 5) -> list[str]:
    text = (text or "").replace("\n", " ").strip()
    if not text:
        return [""]
    lines: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            lines.append(current.strip())
        current = ""

    for token in _tokens(text):
        if token == " ":
            if current and draw.textlength(current + " ", font=font) <= max_width:
                current += " "
            elif current:
                flush()
            continue
        trial = current + token
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
            continue
        if current.strip():
            flush()
        if draw.textlength(token, font=font) <= max_width:
            current = token
            continue
        for char in token:
            trial = current + char
            if draw.textlength(trial, font=font) <= max_width:
                current = trial
            else:
                flush()
                current = char
    flush()
    return (lines or [""])[:limit]


def _wrap_title(draw, text: str, font, max_width: int, limit: int = 5) -> list[str]:
    text = (text or "").replace("\n", " ").strip()
    if not text:
        return [""]
    marked = re.search(r"[:：]", text)
    if marked and draw.textlength(text, font=font) > max_width:
        left = text[: marked.end()].strip()
        right = text[marked.end() :].strip()
        if right:
            head = [left] if draw.textlength(left, font=font) <= max_width else _wrap(draw, left, font, max_width, limit)
            tail = _wrap(draw, right, font, max_width, limit)
            return (head + tail)[:limit]
    return _wrap(draw, text, font, max_width, limit)


def _open_art(data: bytes) -> Image.Image | None:
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
        if image.width < 200 or image.height < 200:
            return None
        return image
    except Exception:
        return None


def _hex(color: str) -> tuple[int, int, int]:
    value = (color or "").lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _blend(start: tuple[int, int, int], end: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    amount = min(1.0, max(0.0, amount))
    return tuple(int(a + (b - a) * amount) for a, b in zip(start, end))


def _designed_canvas(title: str) -> Image.Image:
    width, height = 900, 1120
    colors = palette()
    season = season_name()
    papers = {
        "winter": ("#d7efff", "#d7efff", "#eaf6ff"),
        "spring": ("#e7f3ea", "#e7f3ea", "#eef6e8"),
        "summer": ("#f3f7d4", "#eef3c4", "#f7f8e4"),
        "fall": ("#f6e4dc", "#fde8df", "#f7ece4"),
    }
    marks = {
        "winter": "#7aa7c7",
        "spring": "#3f7a68",
        "summer": "#8a9220",
        "fall": "#b85a48",
    }
    blush, mist, cream = papers.get(season, papers["fall"])
    ink = "#3a2430" if season == "fall" else colors["ink"]
    mark = marks.get(season, "#b85a48")
    canvas = Image.new("RGB", (width, height), blush)
    draw = ImageDraw.Draw(canvas)
    top, mid, bottom = _hex(blush), _hex(mist), _hex(cream)
    for y in range(height):
        t = y / max(height - 1, 1)
        color = _blend(top, mid, t / 0.55) if t < 0.55 else _blend(mid, bottom, (t - 0.55) / 0.45)
        draw.line((0, y, width, y), fill=color)
    clean = _designed_title(title)
    max_w, max_h = width - 100, 560
    title_size = 60
    title_font = _font(title_size, bold=True)
    lines = _wrap_title(draw, clean, title_font, max_w, 6)
    line_h = 72
    fitted = False
    for max_lines in (3, 4, 5):
        for size in range(108, 57, -2):
            trial_font = _font(size, bold=True)
            trial_lines = _wrap_title(draw, clean, trial_font, max_w, 20)
            trial_h = int(size * 1.2)
            widest = max((draw.textlength(line, font=trial_font) for line in trial_lines), default=0)
            if len(trial_lines) > max_lines:
                continue
            if len(clean) > 1 and any(len(line) == 1 for line in trial_lines):
                continue
            if widest <= max_w and len(trial_lines) * trial_h <= max_h:
                title_size = size
                title_font = trial_font
                lines = trial_lines
                line_h = trial_h
                fitted = True
                break
        if fitted:
            break
    brand_size = max(60, int(round(title_size * 0.76)))
    brand = _font(brand_size, bold=True)
    label = "OWNEX"
    gap = max(10, int(brand_size * 0.16))
    brand_w = sum(draw.textlength(ch, font=brand) for ch in label) + gap * (len(label) - 1)
    x = (width - brand_w) / 2
    brand_y = 96
    for ch in label:
        draw.text((x, brand_y), ch, font=brand, fill=mark)
        x += draw.textlength(ch, font=brand) + gap
    block_h = len(lines) * line_h
    y = brand_y + brand_size + 90 + max(0, (height - (brand_y + brand_size + 90) - 80 - block_h) / 2)
    for line in lines:
        draw.text(((width - draw.textlength(line, font=title_font)) / 2, y), line, font=title_font, fill=ink)
        y += line_h
    return canvas


def is_designed_poster(data: bytes) -> bool:
    try:
        picture = Image.open(io.BytesIO(data))
        return picture.size == (900, 1120)
    except Exception:
        return False


def _craft_letterbox(url: str, opened: Image.Image | None) -> bool:
    if not opened or not url:
        return False
    return ("craftmuseum.seoul.go.kr" in url or "filedown" in url) and opened.width > opened.height * 1.12


def _load_official_art(title: str) -> tuple[str, bytes] | None:
    from util.email_report import _download_picture

    url = official_image_for(title)
    if not url:
        return None
    loaded = _download_picture(url)
    if not loaded:
        return None
    return url, loaded[0]


def make_poster(row: dict, art_bytes: bytes | None = None) -> bytes:
    art = _open_art(art_bytes) if art_bytes else None
    if art:
        max_w, max_h = 1600, 1800
        ratio = min(1.0, max_w / art.width, max_h / art.height)
        art_w = max(1, int(art.width * ratio))
        art_h = max(1, int(art.height * ratio))
        canvas = art.resize((art_w, art_h), Image.Resampling.LANCZOS) if ratio < 0.999 else art
    else:
        canvas = _designed_canvas(row.get("title") or "OWNEX")
    buffer = io.BytesIO()
    canvas.save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def ensure_poster(row: dict, fetch_missing: bool = True, force: bool = False) -> str:
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    path = ROOT / "web" / poster_rel(row)
    title = row.get("title") or ""
    want_official = bool(official_image_for(title))
    saved_url = (row.get("image_url") or "").strip()
    existing_bytes: bytes | None = None
    existing_real = False
    if path.exists() and path.stat().st_size > 2000:
        try:
            existing_bytes = path.read_bytes()
            existing_real = not is_designed_poster(existing_bytes) and "noimg" not in saved_url.lower()
        except OSError:
            existing_bytes = None

    art_bytes: bytes | None = None
    art_url = ""

    if want_official:
        official = _load_official_art(title)
        if official:
            art_url, art_bytes = official

    if not art_bytes and existing_real and existing_bytes:
        art_bytes = existing_bytes
        if saved_url.startswith("http"):
            art_url = saved_url
        elif want_official:
            art_url = official_image_for(title)

    if not art_bytes and (fetch_missing or want_official or force):
        try:
            from util.email_report import find_representative_art

            found_url, found_bytes = find_representative_art(row)
            found_bytes = take_unique_art(found_bytes)
            if found_url and found_bytes:
                art_url = found_url
                art_bytes = found_bytes
        except Exception as exc:
            LOGGER.info(f"[홈] 작품 사진을 찾지 못했습니다: {title[:30]} / {exc}")

    if art_bytes:
        opened = _open_art(art_bytes)
        if art_url:
            row["image_url"] = art_url
        elif saved_url.startswith("http"):
            row["image_url"] = saved_url
        row["has_art"] = True
        official_url = official_image_for(title)
        row["letterbox"] = bool(
            official_url
            or (opened and opened.width > opened.height * 1.12)
            or _craft_letterbox(art_url or saved_url, opened)
        )
    elif existing_real and existing_bytes:
        row["has_art"] = True
        if saved_url.startswith("http"):
            row["image_url"] = saved_url
    elif not want_official:
        row["has_art"] = False

    need_write = force or art_bytes is not None or not path.exists() or (path.exists() and not existing_real)
    if not need_write and existing_real:
        row["has_art"] = True
        if saved_url.startswith("http"):
            row["image_url"] = saved_url
        row["letterbox"] = _craft_letterbox(saved_url, _open_art(existing_bytes))
        return poster_rel(row)

    path.write_bytes(make_poster(row, art_bytes))
    row["has_art"] = bool(art_bytes)
    LOGGER.info(f"[홈] {'작품' if art_bytes else '오넥스 그림'} 포스터 저장: {title[:30]}")
    return poster_rel(row)
