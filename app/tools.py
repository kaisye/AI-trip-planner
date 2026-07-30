"""4 tool lay du lieu that. Agent chi duoc chon loc tu ket qua o day.

  web_search  - nguon CHINH tim ten quan/diem den (Tavily, het quota -> DuckDuckGo)
  geocode     - lay toa do de cluster theo dia ly (Nominatim, gioi han 1 req/giay)
  weather     - du bao theo ngay (Open-Meteo, mien phi, khong can key)
  wiki_image  - anh cho diem tham quan (Wikipedia tieng Viet)
"""

import json
import os
import threading
import time
from datetime import date, timedelta
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

CACHE_DIR = Path(__file__).parent.parent / ".cache"
CACHE_DIR.mkdir(exist_ok=True)


# ------------------------------------------------------------- web search


def web_search(query: str, max_results: int = 6) -> list[dict]:
    """Tra ve [{title, url, content}]. Khong bao gio nem loi - het nguon thi tra list rong."""
    if TAVILY_API_KEY and TAVILY_API_KEY.startswith("tvly"):
        try:
            return _tavily(query, max_results)
        except Exception as e:
            print(f"[search] Tavily loi ({e}), chuyen sang DuckDuckGo")
    try:
        return _duckduckgo(query, max_results)
    except Exception as e:
        print(f"[search] DuckDuckGo loi: {e}")
        return []


def _tavily(query: str, max_results: int) -> list[dict]:
    r = httpx.post(
        "https://api.tavily.com/search",
        json={
            "api_key": TAVILY_API_KEY,
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",
        },
        timeout=20,
    )
    r.raise_for_status()
    return [
        {"title": x.get("title", ""), "url": x.get("url", ""), "content": x.get("content", "")}
        for x in r.json().get("results", [])
    ]


def _duckduckgo(query: str, max_results: int) -> list[dict]:
    from ddgs import DDGS

    with DDGS() as ddgs:
        return [
            {"title": x.get("title", ""), "url": x.get("href", ""), "content": x.get("body", "")}
            for x in ddgs.text(query, region="vn-vi", max_results=max_results)
        ]


# Trang dat cho / dat phong / marketing du lich. Bai tren day thuong la noi dung
# tra tien chu khong phai danh gia that, nen chi DANH DAU - agent tu quyet dinh
# ha uu tien hay khong. Voi stay_agent thi mot so trang o day lai la nguon dung.
_PROMOTED = (
    "pasgo.vn", "booking.com", "agoda.com", "klook.com", "traveloka.com",
    "vinpearl.com", "vinwonders.com", "mytour.vn", "ivivu.com", "luhanhvietnam.com.vn",
)


def search_snippets(query: str, max_results: int = 6) -> str:
    """Ep ket qua search thanh text de nhet vao prompt cua agent."""
    results = web_search(query, max_results)
    if not results:
        return "(khong tim thay ket qua)"

    blocks = []
    for r in results:
        tag = " (TRANG DAT CHO/QUANG CAO)" if any(d in r["url"] for d in _PROMOTED) else ""
        blocks.append(f"[{r['title']}]{tag}\n{r['url']}\n{r['content'][:500]}")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------- geocode

_geocode_cache_file = CACHE_DIR / "geocode.json"
_geocode_cache: dict[str, list | None] = (
    json.loads(_geocode_cache_file.read_text("utf-8")) if _geocode_cache_file.exists() else {}
)
# Nominatim cho toi da 1 request/giay -> khoa lai va ngu giua cac lan goi.
_nominatim_lock = threading.Lock()
_last_call = 0.0


def geocode(name: str, city: str) -> tuple[float, float] | None:
    """Tra ve (lat, lon) hoac None. Cache vinh vien ra file de khoi goi lai."""
    key = f"{name}|{city}".lower()
    if key in _geocode_cache:
        hit = _geocode_cache[key]
        return (hit[0], hit[1]) if hit else None

    global _last_call
    with _nominatim_lock:
        wait = 1.1 - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        try:
            r = httpx.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": f"{name}, {city}, Vietnam", "format": "json", "limit": 1},
                headers={"User-Agent": "TourPlanner/0.1 (personal use)"},
                timeout=15,
            )
            data = r.json()
        except Exception as e:
            print(f"[geocode] loi voi '{name}': {e}")
            data = []
        _last_call = time.time()

    result = [float(data[0]["lat"]), float(data[0]["lon"])] if data else None
    _geocode_cache[key] = result
    _geocode_cache_file.write_text(json.dumps(_geocode_cache, ensure_ascii=False), "utf-8")
    return (result[0], result[1]) if result else None


# ---------------------------------------------------------------- weather

_WEATHER_CODES = {
    0: "Troi quang", 1: "Nang nhe", 2: "Co may", 3: "Nhieu may",
    45: "Suong mu", 48: "Suong mu",
    51: "Mua phun", 53: "Mua phun", 55: "Mua phun",
    61: "Mua nho", 63: "Mua vua", 65: "Mua to",
    80: "Mua rao", 81: "Mua rao", 82: "Mua rao lon",
    95: "Dong", 96: "Dong", 99: "Dong",
}


def weather(lat: float, lon: float, start_date: str, days: int) -> list[dict]:
    """Tra ve [{date, text, rainy, temp_min, temp_max}] cho tung ngay.

    Open-Meteo chi du bao ~16 ngay. Ngoai tam do tra list rong -> bo qua buoc
    xep trong nha/ngoai troi (nguoi dung da chot chi len plan trong 2 tuan).
    """
    end_date = (date.fromisoformat(start_date) + timedelta(days=days - 1)).isoformat()
    try:
        r = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "Asia/Bangkok",
                # start_date va end_date di voi nhau; khong duoc kem forecast_days.
                "start_date": start_date,
                "end_date": end_date,
            },
            timeout=15,
        )
        daily = r.json()["daily"]
    except Exception as e:
        print(f"[weather] loi: {e}")
        return []

    out = []
    for i, day_str in enumerate(daily["time"][:days]):
        code = daily["weather_code"][i]
        rain_chance = daily["precipitation_probability_max"][i] or 0
        out.append({
            "date": day_str,
            "text": f"{_WEATHER_CODES.get(code, 'Khong ro')}, {daily['temperature_2m_min'][i]:.0f}-{daily['temperature_2m_max'][i]:.0f}C",
            "rainy": code >= 51 or rain_chance >= 60,
            "rain_chance": rain_chance,
        })
    return out


# -------------------------------------------------------------- wiki_image


def wiki_image(name: str) -> str:
    """Anh tu Wikipedia tieng Viet. Chi co cho diem tham quan noi tieng.

    Khong co thi tra chuoi rong - template phai dep ca khi thieu anh.
    Tim kiem cua Wikipedia rat de tra nham trang, nen loc lai 2 lop:
    tieu de phai trung tu voi ten, va anh phai la anh chup (khong phai .svg
    kieu co / huy hieu).
    """
    try:
        r = httpx.get(
            "https://vi.wikipedia.org/w/api.php",
            params={
                "action": "query", "format": "json", "prop": "pageimages",
                "generator": "search", "gsrsearch": name, "gsrlimit": 3,
                "pithumbsize": 800,
            },
            headers={"User-Agent": "TourPlanner/0.1 (personal use)"},
            timeout=15,
        )
        pages = r.json().get("query", {}).get("pages", {})
    except Exception as e:
        print(f"[wiki_image] loi voi '{name}': {e}")
        return ""

    words = {w for w in _normalize(name).split() if len(w) > 2}
    for page in sorted(pages.values(), key=lambda p: p.get("index", 99)):
        thumb = page.get("thumbnail", {}).get("source", "")
        if not thumb or ".svg" in thumb.lower():
            continue
        if words & set(_normalize(page.get("title", "")).split()):
            return thumb
    return ""


def _normalize(text: str) -> str:
    """Bo dau tieng Viet + ha chu thuong, de so khop ten khong dau voi co dau."""
    import unicodedata

    stripped = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in stripped if unicodedata.category(c) != "Mn").replace("đ", "d")
