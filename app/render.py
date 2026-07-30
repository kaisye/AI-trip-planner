"""Xuat ke hoach ra file HTML bang Jinja2.

Khong co logic nghiep vu o day - chi lay state da hoan chinh va do vao template.
"""

import re
import unicodedata
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.state import PlanState

OUTPUT_DIR = Path(__file__).parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html"]),
)


def _vnd(amount: int) -> str:
    """120000 -> '120k'. Doc nhanh hon con so day du."""
    if not amount:
        return "0"
    return f"{amount // 1000:,}k".replace(",", ".")


_env.filters["vnd"] = _vnd


def render_plan(state: PlanState) -> str:
    """Ghi file HTML, tra ve duong dan tuong doi de UI hien link tai."""
    request = state["request"]
    html = _env.get_template("plan.html").render(
        request=request,
        hotels=state.get("hotels", []),
        days=state.get("days", []),
        budget=state.get("budget"),
        warnings=state.get("warnings", []),
        generated_at=datetime.now().strftime("%d/%m/%Y %H:%M"),
    )

    # Bo dau tieng Viet truoc khi tao ten file, neu khong "Da Nang" thanh "-----".
    ascii_city = unicodedata.normalize("NFD", request.city.lower().replace("đ", "d"))
    ascii_city = "".join(c for c in ascii_city if unicodedata.category(c) != "Mn")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_city).strip("-") or "chuyen-di"
    path = OUTPUT_DIR / f"{slug}-{request.start_date}-{datetime.now():%H%M%S}.html"
    path.write_text(html, encoding="utf-8")
    return path.name
