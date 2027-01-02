from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Optional

DATE_PATTERNS = [
    re.compile(r"(20\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})"),
    re.compile(r"(20\d{2})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일"),
    re.compile(r"(?<!\d)(\d{2})\.(\d{1,2})\.(\d{1,2})"),
]


def parse_date(text: str, default_year: Optional[int] = None) -> Optional[date]:
    if not text:
        return None
    cleaned = re.sub(r"\([^)]*\)", "", text)
    match = DATE_PATTERNS[0].search(cleaned) or DATE_PATTERNS[1].search(cleaned)
    if match:
        year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
        return _safe_date(year, month, day)
    short_year = DATE_PATTERNS[2].search(cleaned)
    if short_year:
        year = 2000 + int(short_year.group(1))
        return _safe_date(year, int(short_year.group(2)), int(short_year.group(3)))
    year = default_year or date.today().year
    short = re.search(r"(\d{1,2})[.\-/월]\s*(\d{1,2})", cleaned)
    if short:
        return _safe_date(year, int(short.group(1)), int(short.group(2)))
    return None


def parse_period(text: str, default_year: Optional[int] = None) -> tuple[Optional[date], Optional[date]]:
    if not text:
        return None, None
    cleaned = text.replace("～", "~").replace("–", "~").replace("—", "~")
    parts = re.split(r"\s*[~\-]\s*", cleaned, maxsplit=1)
    year = default_year or date.today().year
    start = parse_date(parts[0], year)
    end = parse_date(parts[1], start.year if start else year) if len(parts) > 1 else start
    if start and end and end < start:
        end = _safe_date(end.year + 1, end.month, end.day)
    return start, end


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def to_iso(value: Optional[date]) -> str:
    return value.isoformat() if value else ""


def from_iso(text: str) -> Optional[date]:
    if not text:
        return None
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def daterange(start: date, end: date) -> list[date]:
    days = []
    current = start
    while current <= end:
        days.append(current)
        current += timedelta(days=1)
    return days


def overlaps(start: Optional[date], end: Optional[date], window_start: date, window_end: date) -> bool:
    if not start and not end:
        return True
    show_start = start or window_start
    show_end = end or show_start
    return show_start <= window_end and show_end >= window_start


def clip_calendar_span(
    start: Optional[date], end: Optional[date], calendar_from: Optional[date]
) -> tuple[Optional[date], Optional[date]]:
    if not start:
        return None, None
    show_end = end or start
    if calendar_from:
        if show_end < calendar_from:
            return None, None
        if start < calendar_from:
            start = calendar_from
    return start, show_end


def exhibition_span(item: dict) -> tuple[Optional[date], Optional[date]]:
    start = from_iso(item.get("start_date") or "")
    end = from_iso(item.get("end_date") or "") or start
    return start, end


def pick_calendar_rows(rows: list[dict], today: date, limit: int = 5) -> list[dict]:
    ongoing: list[dict] = []
    upcoming: list[dict] = []
    for row in rows:
        start, end = exhibition_span(row)
        if not start or not end:
            continue
        if end < today:
            continue
        if start > today:
            upcoming.append(row)
        else:
            ongoing.append(row)
    picked = ongoing[:limit]
    if len(picked) < limit:
        picked.extend(upcoming[: limit - len(picked)])
    return picked


def detect_region(text: str, priority_regions: list[str]) -> str:
    blob = text or ""
    checks = [
        ("익산", ["익산", "전북 익산", "전라북도 익산"]),
        ("과천", ["과천", "국립현대미술관 과천"]),
        ("안양", ["안양", "경기 안양", "경기도 안양", "평촌", "동안구", "만안구"]),
        ("서울", [
            "서울", "서초", "종로", "강남", "용산", "여의도", "영등포", "한남",
            "한가람", "예술의전당", "세종문화", "리움", "DDP", "서울시립",
            "퐁피두", "더현대", "한화", "국립현대", "신사하우스", "세화",
            "국제갤러리", "아트선재", "코엑스", "삼청",
        ]),
    ]
    tags = []
    for label, keywords in checks:
        if label in priority_regions and any(word in blob for word in keywords):
            tags.append(f"[{label}]")
    return " ".join(tags)


OUTSIDE_REGIONS = (
    "부산",
    "대구",
    "광주",
    "대전",
    "울산",
    "제주",
    "강릉",
    "전주",
    "청주",
    "창원",
    "인천",
)


def item_text(item: dict) -> str:
    return " ".join(
        [
            item.get("title") or "",
            item.get("venue") or "",
            item.get("venue_address") or "",
            item.get("region_tag") or "",
            item.get("raw_text") or "",
        ]
    )


def is_main_region(item: dict, main_regions: list[str]) -> bool:
    text = item_text(item)
    tag = item.get("region_tag") or ""
    if any(region in tag for region in main_regions):
        return True
    if any(region in text for region in main_regions):
        return True
    if any(word in text for word in INCLUDED_VENUE_WORDS):
        return True
    if any(word in text for word in OUTSIDE_REGIONS):
        return False
    return True


INCLUDED_VENUE_WORDS = (
    "한가람",
    "예술의전당",
    "세종문화",
    "평촌",
    "여의도",
    "용산",
    "한남",
    "종로",
    "과천",
    "퐁피두",
    "한화",
    "더현대",
    "리움",
    "호암",
    "국립현대",
    "국립중앙박물관",
    "삼성",
    "워커힐",
    "SK",
    "서울시립",
    "롯데뮤지엄",
    "아모레퍼시픽",
    "디뮤지엄",
    "일민",
    "DDP",
    "소마",
    "공예박물관",
    "안양문화",
    "평촌",
    "신사하우스",
    "세화",
    "국제갤러리",
    "아트선재",
    "코엑스",
    "삼청",
)


def is_ongoing(item: dict, today: date | None = None) -> bool:
    today = today or date.today()
    end = from_iso(item.get("end_date") or "") or from_iso(item.get("start_date") or "")
    return bool(end and end >= today)


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


SIDE_SHOW_WORDS = (
    "도슨트",
    "키즈",
    "young explorers",
    "교육",
    "특강",
    "전시 연계",
    "연계 프로그램",
    "워크숍",
    "워크샵",
)
SIDE_STOPWORDS = {
    "도슨트",
    "키즈",
    "전시",
    "프로그램",
    "특강",
    "정규",
    "투어",
    "young",
    "explorers",
    "교육",
    "연계",
    "워크숍",
    "워크샵",
}


def venue_key(row: dict) -> str:
    venue = clean_text(row.get("venue") or "")
    return re.sub(r"\s+", "", venue).lower()


def title_key(title: str) -> str:
    text = clean_text(title)
    text = re.sub(r"[《》〈〉「」『』\[\]\(\)【】]", "", text)
    return re.sub(r"[\s,.:：·\-_/]+", "", text).lower()


def is_side_show(title: str) -> bool:
    text = (title or "").lower()
    return any(word in text for word in SIDE_SHOW_WORDS)


def _span_days(row: dict) -> int:
    start, end = exhibition_span(row)
    if not start:
        return 0
    show_end = end or start
    return max(0, (show_end - start).days)


def _same_venue(left: dict, right: dict) -> bool:
    a, b = venue_key(left), venue_key(right)
    if not a or not b:
        return False
    return a == b or a in b or b in a


def _dates_overlap_rows(left: dict, right: dict) -> bool:
    start_a, end_a = exhibition_span(left)
    start_b, end_b = exhibition_span(right)
    if not start_a or not start_b:
        return False
    return overlaps(start_a, end_a or start_a, start_b, end_b or start_b)


def _same_title_dates(left: dict, right: dict) -> bool:
    if _dates_overlap_rows(left, right):
        return True
    short, long = sorted((_span_days(left), _span_days(right)))
    return short <= 1 and long >= 7


def _title_tokens(title: str) -> set[str]:
    parts = re.findall(r"[가-힣]{2,}|[A-Za-z]{3,}", title or "")
    return {part.lower() for part in parts if part.lower() not in SIDE_STOPWORDS}


def _related_side_show(left: dict, right: dict) -> bool:
    left_title = left.get("title") or ""
    right_title = right.get("title") or ""
    if is_side_show(left_title) == is_side_show(right_title):
        return False
    main, side = (right, left) if is_side_show(left_title) else (left, right)
    main_key = title_key(main.get("title") or "")
    side_key = title_key(side.get("title") or "")
    if main_key and (main_key in side_key or side_key in main_key):
        return True
    shared = _title_tokens(main.get("title") or "") & _title_tokens(side.get("title") or "")
    return bool(shared)


def same_exhibition(left: dict, right: dict) -> bool:
    if not _same_venue(left, right):
        return False
    left_key = title_key(left.get("title") or "")
    right_key = title_key(right.get("title") or "")
    if not left_key or not right_key:
        return False
    if left_key == right_key:
        return _same_title_dates(left, right)
    if _package_show(left.get("title") or "") or _package_show(right.get("title") or ""):
        return False
    if min(len(left_key), len(right_key)) >= 6 and (left_key in right_key or right_key in left_key):
        return _dates_overlap_rows(left, right) or _same_title_dates(left, right)
    if _related_side_show(left, right) and _dates_overlap_rows(left, right):
        return True
    return False


def _better_show(current: dict, incoming: dict) -> dict:
    current_side = is_side_show(current.get("title") or "")
    incoming_side = is_side_show(incoming.get("title") or "")
    current_package = _package_show(current.get("title") or "")
    incoming_package = _package_show(incoming.get("title") or "")
    if current_side != incoming_side:
        winner, other = (incoming, current) if current_side else (current, incoming)
    elif current_package != incoming_package:
        winner, other = (incoming, current) if current_package else (current, incoming)
    elif _messy_title(current.get("title") or "") != _messy_title(incoming.get("title") or ""):
        winner, other = (incoming, current) if _messy_title(current.get("title") or "") else (current, incoming)
    elif _span_days(incoming) != _span_days(current):
        winner, other = (incoming, current) if _span_days(incoming) > _span_days(current) else (current, incoming)
    elif bool(incoming.get("image_url")) != bool(current.get("image_url")):
        winner, other = (incoming, current) if incoming.get("image_url") else (current, incoming)
    else:
        winner, other = current, incoming
    merged = dict(winner)
    for field in ("venue", "venue_address", "image_url", "summary", "region_tag", "reservation_url", "source_urls", "poster"):
        if not merged.get(field) and other.get(field):
            merged[field] = other[field]
    if other.get("image_bytes") and not merged.get("image_bytes"):
        merged["image_bytes"] = other["image_bytes"]
    if other.get("has_visual") or other.get("has_art"):
        merged["has_visual"] = merged.get("has_visual") or other.get("has_visual")
        merged["has_art"] = merged.get("has_art") or other.get("has_art")
    return merged


def _package_show(title: str) -> bool:
    text = title or ""
    return "+" in text and any(word in text for word in ("통합", "얼리버드", "패키지"))


def _messy_title(title: str) -> bool:
    text = title or ""
    return bool(re.search(r"20\d{2}[./-]\d{1,2}", text)) or "전시서울" in text or len(text) > 48


def collapse_shows(rows: list[dict]) -> list[dict]:
    items = [dict(row) for row in rows if clean_text(row.get("title") or "")]
    parent = list(range(len(items)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if same_exhibition(items[i], items[j]):
                union(i, j)

    grouped: dict[int, list[dict]] = {}
    for index, item in enumerate(items):
        grouped.setdefault(find(index), []).append(item)

    collapsed = []
    for group in grouped.values():
        chosen = group[0]
        for item in group[1:]:
            chosen = _better_show(chosen, item)
        collapsed.append(chosen)

    kept = []
    for row in collapsed:
        if _package_show(row.get("title") or ""):
            covered = any(
                other is not row
                and _same_venue(row, other)
                and not _package_show(other.get("title") or "")
                and title_key(other.get("title") or "")
                and title_key(other.get("title") or "") in title_key(row.get("title") or "")
                for other in collapsed
            )
            if covered:
                continue
        kept.append(row)
    return kept


def clip_summary(text: str, limit: int = 30) -> str:
    text = clean_text(text)
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"
