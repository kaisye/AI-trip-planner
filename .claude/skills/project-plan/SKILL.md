---
name: project-plan
description: Kế hoạch tổng thể, spec đã chốt, và trạng thái thực hiện của dự án TourPlanner. Đọc khi bắt đầu phiên làm việc, khi cần biết làm gì tiếp theo, hoặc trước khi thay đổi kiến trúc/cấu trúc file. Sau khi hoàn thành một hạng mục, PHẢI cập nhật mục "Lộ trình & trạng thái" trong file này.
---

# TourPlanner — Kế hoạch & Trạng thái

## Mục tiêu

Hệ thống multi-agent lập kế hoạch du lịch Việt Nam, chạy local, dùng cá nhân.
Đồng thời là **codebase để học multi-agent** — mọi quyết định code phải ưu tiên
sự rõ ràng, dễ đọc, dễ hiểu hơn là "chuẩn production".

## Nguyên tắc code (BẮT BUỘC — không thương lượng)

1. **Đơn giản nhất có thể.** Mỗi file một khái niệm, mỗi hàm một việc.
   Không tạo abstraction đón đầu, không design pattern khi chưa cần.
2. **Không file thừa.** Chỉ tạo file có trong mục "Cấu trúc file" bên dưới.
   Muốn thêm file mới → hỏi user trước.
3. **Agent chỉ chọn từ kết quả tool trả về** — tuyệt đối không để LLM tự
   sinh tên địa điểm, địa chỉ, hay URL.
4. **Không để LLM làm toán.** Cộng tiền, so sánh ngân sách → Python thuần.
5. **Structured output bằng Pydantic** cho mọi đầu ra của LLM.
6. **Giá luôn là khoảng + nhãn "ước tính"** (vd "150–250k/người"), ưu tiên
   số moi từ search snippet, LLM chỉ điền chỗ trống.
7. Comment tiếng Việt, chỉ ở chỗ giải thích "tại sao" hoặc khái niệm
   multi-agent quan trọng (phục vụ học tập). Không comment kể lể từng dòng.

## Spec đã chốt với user

| Hạng mục | Quyết định |
|---|---|
| Phạm vi | Việt Nam, 2–4 ngày, một thành phố, plan trong vòng 2 tuần trước chuyến đi |
| Nguồn dữ liệu | Web search là nguồn **chính** (Tavily, fallback DuckDuckGo); OSM/Nominatim chỉ để geocode + xác nhận tồn tại (giới hạn 1 req/s → phải cache) |
| Ảnh | Wikimedia Commons cho điểm tham quan; quán ăn/khách sạn không ảnh — template phải đẹp cả khi thiếu ảnh |
| Thời tiết | Open-Meteo forecast theo ngày (miễn phí, không cần key), xếp hoạt động trong nhà/ngoài trời |
| LLM | Claude qua 9router (OpenAI-compatible endpoint, cấu hình trong .env) |
| Đầu vào | Một ô prompt duy nhất; router phân loại ý định (xem Kiến trúc) |
| Sở thích | Plan đầy đủ: form 4 nhóm (ẩm thực & kiêng kỵ, cường độ, đi cùng ai, phong cách), option sinh động theo địa điểm bằng 1 call LLM nhanh. Truy vấn nhanh: trích thẳng từ prompt |
| Ngân sách | User nhập tổng → tự chia 45/30/25 (ở/ăn/chơi), chỉnh được. Vượt ngân sách vẫn xuất, cảnh báo rõ + đánh dấu mục đắt |
| Đầu ra plan | File HTML: lịch trình theo ngày (đã cluster địa lý), link Google Maps, 1–2 phương án thay thế mỗi mục (lấy từ cụm đã fetch, KHÔNG search riêng) |
| Đầu ra truy vấn nhanh | Danh sách 5–8 gợi ý ngay trong UI (tên, khoảng giá, link Maps, 1 dòng lý do). Không xuất file. Mục tiêu ~20s |
| Hiệu năng | Plan đầy đủ < 2 phút, stream kết quả từng phần ra UI |
| Hạ tầng | Local Windows, uv + venv (không Docker), FastAPI, LangGraph |
| Kiểm chứng quán | Ưu tiên kết quả search có ngày gần, ghi chú độ tin cậy trong HTML. Không có bước verify riêng |
| Chọn quán ăn | **Đa dạng loại món**: tối đa 2 quán/món, món người dùng thích không quá nửa danh sách, tối đa 1 quán ăn vặt. Ưu tiên quán địa phương có đánh giá thật; hạ ưu tiên trang đặt chỗ/quảng cáo (`tools._PROMOTED` đánh dấu sẵn trong kết quả search) |

## Kiến trúc

```
prompt → router ─┬─ truy vấn đơn ──→ 1 agent chuyên trách → danh sách trong UI
                 │   (thiếu địa điểm → hỏi lại đúng 1 câu)
                 │
                 └─ plan đầy đủ ──→ UI mở form (ngày, ngân sách, sở thích)
                                        ↓
                          ┌─ hotel_agent      ┐
                          ├─ food_agent       ├─ chạy song song
                          └─ attraction_agent ┘
                                        ↓
                          planner (cluster địa lý bằng thuật toán → chia ngày)
                                        ↓
                          budget_check (Python cộng tiền, so ngân sách)
                                        ↓
                          weather (Open-Meteo, xếp trong nhà/ngoài trời)
                                        ↓
                          render → file HTML
```

## Cấu trúc file (chỉ được tạo đúng những file này)

```
TourPlanner/
├─ .claude/skills/project-plan/SKILL.md   # file này
├─ pyproject.toml                          # deps quản lý bằng uv
├─ .env.example                            # TAVILY_API_KEY, ROUTER_BASE_URL, ROUTER_API_KEY, MODEL
├─ README.md                               # cách chạy, 5 dòng là đủ
├─ output/                                 # file HTML sinh ra (tự tạo lúc chạy)
├─ .cache/                                 # cache geocode (tự tạo lúc chạy)
└─ app/
   ├─ __init__.py    # rỗng, để `from app import ...` chạy được
   ├─ main.py        # FastAPI: serve UI + /api/route, /api/quick, /api/plan (SSE)
   ├─ state.py       # TOÀN BỘ Pydantic models + LangGraph state — đọc file này đầu tiên để hiểu hệ thống
   ├─ llm.py         # 1 nơi duy nhất tạo client Claude qua 9router
   ├─ tools.py       # web_search (Tavily+DDG fallback), geocode (Nominatim+cache), weather (Open-Meteo), wiki_image
   ├─ router_node.py # phân loại ý định + trích tham số từ prompt
   ├─ agents.py      # hotel/food/attraction — 3 hàm cùng pattern trong 1 file để thấy rõ sự giống nhau
   ├─ planner.py     # cluster toạ độ + chia ngày + budget_check + weather adjust
   ├─ graph.py       # nối các node thành LangGraph — nhìn file này thấy toàn bộ luồng
   ├─ render.py      # Jinja2 → HTML
   └─ templates/
      ├─ index.html  # UI một ô prompt (+ form mở ra khi ý định là plan đầy đủ)
      └─ plan.html   # template file kế hoạch xuất ra
```

## Lộ trình & trạng thái

> Cập nhật ngay sau khi xong mỗi mục: `[ ]` → `[x]`, kèm ngày.

**Phase 0 — Nền móng**
- [x] pyproject.toml + cài deps bằng uv (2026-07-31) — fastapi, langgraph, anthropic, httpx, jinja2, pydantic, ddgs
- [x] .env.example + llm.py (2026-07-31) — `ask_text()` / `ask_json()`
- [x] **Gọi thử 1 câu qua 9router thành công** (2026-07-31) — proxy chạy ở `localhost:20128`,
      model dùng được là nhóm `cc/claude-*`; proxy chấp nhận `output_config` nên `EFFORT` vẫn có tác dụng

**Phase 1 — Tools (chưa có agent nào)**
- [x] tools.py: web_search Tavily + fallback DuckDuckGo (2026-07-31) — đã test thật, DDG trả kết quả tiếng Việt tốt
- [x] tools.py: geocode Nominatim + cache JSON + khoá 1 req/giây (2026-07-31) — đã test thật
- [x] tools.py: weather Open-Meteo + wiki_image (2026-07-31) — đã test thật
- [x] state.py: Place, TripRequest, QuickQuery, Intent, PlanState (2026-07-31)

**Phase 2 — Truy vấn nhanh chạy được (tập con của hệ thống lớn)**
- [x] router_node.py: phân loại ý định + sinh option sở thích theo địa điểm (2026-07-31)
- [x] agents.py: food/stay/play agent, chung một hàm `_find()` (2026-07-31)
- [x] main.py + templates/index.html: UI một ô prompt (2026-07-31) — server chạy, `GET /` trả 200
- [x] **Kiểm tra end-to-end "tìm quán bún chả ngon ở Hà Nội" < 30s** (2026-07-31) — **19.8s**,
      6 quán thật, mọi `source_url` đều là trang có thật trong kết quả search

**Phase 3 — Pipeline plan đầy đủ**
- [x] Form sở thích trong index.html, option sinh động theo địa điểm (2026-07-31)
- [x] graph.py: 3 agent chạy song song (2026-07-31) — có thêm node `weather` chạy **trước** 3 agent, xem lý do ở "Hai lỗi phát hiện khi chạy thật"
- [x] planner.py: cluster địa lý + chia ngày (2026-07-31) — k-means **chia đều theo vòng**, vì k-means thuần chia rất lệch (1 ngày 4 điểm, ngày khác 1 điểm)
- [x] planner.py: budget_check + weather adjust (2026-07-31) — chạy thật: ngày mưa nhận đúng điểm trong nhà
- [x] Stream tiến độ từng node ra UI qua SSE (2026-07-31)

**Phase 4 — Xuất HTML & hoàn thiện**
- [x] render.py + templates/plan.html (2026-07-31) — CSS nội tuyến, không CDN, đẹp cả khi thiếu ảnh
- [x] Phương án thay thế lấy từ cùng cụm đã fetch (2026-07-31)
- [x] Cảnh báo vượt ngân sách + đánh dấu mục đắt (>500k) (2026-07-31)
- [x] **Chạy thử trọn vẹn 1 chuyến thật, đo thời gian < 2 phút** (2026-07-31) —
      Đà Nẵng 3 ngày, ngân sách 5 triệu: **39.5s**, 3 ngày đều đủ 4 khung giờ

## Trạng thái hiện tại (2026-07-31)

**Toàn bộ 4 phase đã xong và đã chạy thật end-to-end.** Không còn mốc nào treo.

## Cấu hình `.env` đã xác nhận chạy được

- `ROUTER_BASE_URL=http://localhost:20128/v1` — 9router chạy local.
- `MODEL` phải là một model nhóm **`cc/claude-*`** (vd `cc/claude-opus-4-8`).
  Xem danh sách thật: `curl http://localhost:20128/v1/models`.
  Model `cx/gpt-*` trả về `content: null` — không đúng shape Anthropic, SDK vỡ.
  Tên model sai chính tả thì proxy báo lỗi 400 rất khó đoán, đối chiếu danh sách trước.

## Bài học khi siết luật cho `food_agent` (2026-07-31)

Yêu cầu "đa dạng món + ưu tiên quán địa phương" phải thêm **bốn** luật, vì sửa
được cái này lại lòi ra cái kia. Đừng bỏ bớt luật nào:

1. **Tìm bằng 2 câu query.** Một câu hỏi theo món (moi ra nhiều loại món), một
   câu hỏi theo đánh giá. Chỉ một câu thì kết quả dồn hết vào một món, nhất là
   khi người dùng có nêu sở thích ("hải sản" → 4/4 quán hải sản).
2. **`name` phải là tên quán, không phải tên món.** Câu query theo món kéo về
   toàn bài listicle, agent lấy luôn "Phở Hà Nội", "Bún thang" làm tên quán →
   link Google Maps vô dụng. Prompt phải nêu ví dụ đúng/sai.
3. **Kết quả phải có dấu tiếng Việt.** Prompt hệ thống viết không dấu cho gọn
   nên model bắt chước, trả về "Quan luon ba Liem". Phải nói rõ một câu.
4. **Phần lớn phải là quán ăn bữa chính.** Ép đa dạng xong thì chè và ăn vặt
   chiếm chỗ bữa trưa (2/3 bữa trưa là quán chè, tiền ăn cả chuyến tụt còn 565k).

## Hai lỗi phát hiện khi chạy thật (đừng làm lại)

1. **Node `weather` phải nằm TRƯỚC 3 agent.** Ban đầu nó nằm trong `plan_days`
   (sau agent). Hậu quả: `play_agent` không biết trời mưa nên chỉ trả về bãi
   biển và đảo; `planner` không còn gì trong nhà để xếp vào ngày mưa — tính năng
   "né mưa" trông như chạy nhưng thực chất vô hiệu. Giờ `fetch_play` đọc
   `state["forecast"]` và yêu cầu thêm điểm trong nhà khi có ngày mưa.
2. **Ràng buộc sức chứa chỉ chặn trên, không chặn dưới.** 7 điểm chia 3 ngày với
   `capacity=3` cho ra 3–3–1, ngày 1 mất hẳn khung Chiều. Đã đổi sang chia theo
   vòng (mỗi vòng từng cụm nhận điểm gần nó nhất), số điểm các ngày chênh tối đa 1.

## Điểm cần theo dõi

- `wiki_image` chỉ đáng tin với điểm tham quan; với quán ăn nó từng trả nhầm
  ảnh món khác. Vì vậy chỉ `play_agent` được gọi tool này — đừng nới ra.
- Geocode 1 req/giây là phần chậm nhất (~20s trong tổng 40s) và nó **nối tiếp
  hoá** 3 agent đang chạy song song, vì tất cả dùng chung một khoá. Muốn nhanh
  hơn nữa thì cắt ở đây trước.
- Nhiều quán ăn nhỏ không có trong Nominatim → thiếu toạ độ, bị `_spread` rải
  đều thay vì gom theo cụm. Chấp nhận được, nhưng đừng tưởng cluster sai.
