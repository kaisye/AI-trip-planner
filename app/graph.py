"""Noi cac node thanh mot LangGraph. Doc file nay de thay toan bo luong.

                     START
                       |
                    weather        du bao PHAI co truoc: fetch_play doc no
                       |           de biet co can tim diem trong nha khong
        +--------------+--------------+     3 agent chay SONG SONG
        |              |              |     (LangGraph tu dong lam viec nay
     fetch_stay    fetch_food    fetch_play  khi nhieu canh cung xuat phat
        |              |              |      tu mot node)
        +--------------+--------------+
                       |                     cho ca 3 xong moi chay tiep
                  plan_days      cluster dia ly + chia ngay theo thoi tiet
                       |
                   budget        cong tien bang Python, canh bao neu vuot
                       |
                   render        xuat file HTML
                       |
                      END

Muon them buoc moi: viet mot ham nhan state tra dict, roi them 2 dong
add_node + add_edge o cuoi file.
"""

from langgraph.graph import END, START, StateGraph

from app import agents, planner, render, tools
from app.state import PlanState


def weather(state: PlanState) -> dict:
    """Lay du bao TRUOC cac agent.

    Ban dau buoc nay nam sau agent, hau qua: play_agent khong biet troi mua nen
    chi tra ve bai bien / dao, planner khong con gi trong nha de xep vao ngay mua.
    """
    r = state["request"]
    coords = tools.geocode(r.city, "")
    forecast = tools.weather(coords[0], coords[1], r.start_date, r.days) if coords else []
    return {
        "forecast": forecast,
        "warnings": [] if forecast else ["Khong lay duoc du bao thoi tiet cho khoang ngay nay."],
    }


def fetch_stay(state: PlanState) -> dict:
    r = state["request"]
    return {"hotels": agents.stay_agent(r.city, r.preferences.as_prompt(), with_coords=True)}


def fetch_food(state: PlanState) -> dict:
    r = state["request"]
    need = f"{r.preferences.food}. {r.preferences.company}".strip(". ")
    return {"foods": agents.food_agent(r.city, need, count=r.days * 2 + 2, with_coords=True)}


def fetch_play(state: PlanState) -> dict:
    r = state["request"]
    need = f"{r.preferences.style}. {r.preferences.intensity}. {r.preferences.company}".strip(". ")

    # Co ngay mua thi bat buoc agent tim them phuong an trong nha, neu khong
    # ca chuyen se toan bai bien va planner khong co gi de xep vao ngay mua.
    rainy_days = sum(1 for w in state.get("forecast", []) if w.get("rainy"))
    if rainy_days:
        need += (
            f". Du bao co {rainy_days} ngay mua: bat buoc co it nhat {rainy_days * 2} dia diem"
            " TRONG NHA (bao tang, trung tam thuong mai, cho co mai che, khu vui choi trong nha)"
        )

    return {"attractions": agents.play_agent(r.city, need, count=r.days * 2 + 2, with_coords=True)}


def plan_days(state: PlanState) -> dict:
    """Gom cum theo dia ly roi xep vao khung ngay, ne mua."""
    r = state["request"]
    days = planner.build_days(r, state["foods"], state["attractions"], state.get("forecast", []))
    return {"days": days}


def budget(state: PlanState) -> dict:
    r = state["request"]
    b = planner.check_budget(r, state["days"], state["hotels"])
    return {"budget": b, "warnings": state.get("warnings", []) + planner.budget_warnings(b, r)}


def write_html(state: PlanState) -> dict:
    return {"html_path": render.render_plan(state)}


def build_graph():
    """Dung do thi. Goi mot lan luc khoi dong app."""
    g = StateGraph(PlanState)

    g.add_node("weather", weather)
    g.add_node("fetch_stay", fetch_stay)
    g.add_node("fetch_food", fetch_food)
    g.add_node("fetch_play", fetch_play)
    g.add_node("plan_days", plan_days)
    g.add_node("budget", budget)
    g.add_node("render", write_html)

    g.add_edge(START, "weather")

    # 3 canh cung xuat phat tu weather => LangGraph chay 3 node nay song song.
    g.add_edge("weather", "fetch_stay")
    g.add_edge("weather", "fetch_food")
    g.add_edge("weather", "fetch_play")

    # 3 canh cung do ve plan_days => LangGraph doi ca 3 xong moi chay.
    g.add_edge("fetch_stay", "plan_days")
    g.add_edge("fetch_food", "plan_days")
    g.add_edge("fetch_play", "plan_days")

    g.add_edge("plan_days", "budget")
    g.add_edge("budget", "render")
    g.add_edge("render", END)

    return g.compile()
