# TourPlanner

Multi-agent lên kế hoạch du lịch Việt Nam. Chạy local, dùng cá nhân.

## Chạy

```bash
uv sync                    # cài deps
cp .env.example .env       # rồi điền ROUTER_API_KEY (bắt buộc), TAVILY_API_KEY (tuỳ chọn)
uv run uvicorn app.main:app --reload --port 1234
```

Mở http://127.0.0.1:1234 — gõ một câu vào ô prompt:

- `tìm quán bún chả ngon ở Hà Nội` → trả danh sách ngay trong trang (~20 giây)
- `lên kế hoạch 3 ngày ở Đà Nẵng` → mở form, rồi xuất file HTML (~1–2 phút)

File kế hoạch được ghi vào `output/`.

## Đọc code theo thứ tự này

| File | Vai trò |
|---|---|
| [`app/state.py`](app/state.py) | Toàn bộ kiểu dữ liệu — **đọc đầu tiên** |
| [`app/graph.py`](app/graph.py) | Sơ đồ luồng multi-agent |
| [`app/tools.py`](app/tools.py) | 4 tool lấy dữ liệu thật |
| [`app/agents.py`](app/agents.py) | 3 agent, cùng một pattern |
| [`app/planner.py`](app/planner.py) | Cluster địa lý, chia ngày, tính tiền |

Kế hoạch và trạng thái dự án: [`.claude/skills/project-plan/SKILL.md`](.claude/skills/project-plan/SKILL.md)
