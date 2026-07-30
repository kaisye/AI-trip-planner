"""Web app: mot o prompt duy nhat.

4 endpoint:
  POST /api/route  - phan loai y dinh (nhanh hay plan day du)
  POST /api/quick  - truy van nhanh, tra danh sach ngay
  POST /api/plan   - chay ca pipeline, stream tien do bang SSE
  GET  /output/... - tai file HTML da xuat
"""

import json
import traceback
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from pydantic import BaseModel

from app import agents, router_node
from app.graph import build_graph
from app.render import OUTPUT_DIR
from app.state import Preferences, TripRequest

app = FastAPI(title="TourPlanner")
_graph = build_graph()

_TEMPLATES = Path(__file__).parent / "templates"

# Ten node -> cau hien tren UI khi node do chay xong.
_PROGRESS = {
    "weather": "Da lay du bao thoi tiet",
    "fetch_stay": "Da tim xong cho o",
    "fetch_food": "Da tim xong quan an",
    "fetch_play": "Da tim xong diem tham quan",
    "plan_days": "Da xep lich theo ngay va thoi tiet",
    "budget": "Da tinh ngan sach",
    "render": "Da xuat file HTML",
}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (_TEMPLATES / "index.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------- router


class Prompt(BaseModel):
    prompt: str


@app.post("/api/route")
def route(body: Prompt) -> dict:
    """Buoc dau tien. Neu la plan day du thi kem luon option so thich cho form."""
    intent = router_node.route(body.prompt)
    result = intent.model_dump()

    if intent.kind == "plan" and intent.city:
        result["options"] = router_node.preference_options(intent.city).model_dump()
    return result


# ------------------------------------------------------------ truy van nhanh


class QuickBody(BaseModel):
    category: str
    city: str
    note: str = ""


@app.post("/api/quick")
def quick(body: QuickBody) -> dict:
    """Goi dung MOT agent. Khong xuat file, khong tinh ngan sach."""
    finder = {"food": agents.food_agent, "stay": agents.stay_agent, "play": agents.play_agent}
    places = finder[body.category](body.city, body.note, count=6)
    return {"places": [p.model_dump() for p in places]}


# ------------------------------------------------------------ plan day du


class PlanBody(BaseModel):
    city: str
    start_date: str
    days: int
    budget_total: int
    preferences: Preferences = Preferences()


@app.post("/api/plan")
def plan(body: PlanBody) -> StreamingResponse:
    """Chay ca graph, stream tien do tung node ve UI (Server-Sent Events)."""
    # Chia ngan sach 45/30/25 nhu da chot. Nguoi dung chi nhap tong.
    request = TripRequest(
        city=body.city,
        start_date=body.start_date,
        days=body.days,
        budget_stay=int(body.budget_total * 0.45),
        budget_food=int(body.budget_total * 0.30),
        budget_play=int(body.budget_total * 0.25),
        preferences=body.preferences,
    )

    def events():
        try:
            final: dict = {}
            # graph.stream() tra ve tung update {ten_node: state_moi} khi node xong.
            for update in _graph.stream({"request": request}):
                for node, patch in update.items():
                    final.update(patch)
                    yield _sse({"step": _PROGRESS.get(node, node)})

            yield _sse({
                "done": True,
                "file": final.get("html_path", ""),
                "warnings": final.get("warnings", []),
                "total": final.get("budget").total if final.get("budget") else 0,
            })
        except Exception as e:
            traceback.print_exc()
            yield _sse({"error": str(e)})

    return StreamingResponse(events(), media_type="text/event-stream")


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@app.get("/output/{filename}")
def output(filename: str) -> FileResponse:
    # Chan path traversal: chi cho phep ten file nam ngay trong OUTPUT_DIR.
    path = (OUTPUT_DIR / filename).resolve()
    if path.parent != OUTPUT_DIR.resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="Khong tim thay file")
    return FileResponse(path, media_type="text/html")
