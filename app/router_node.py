"""Router: doc prompt tu do cua nguoi dung va quyet dinh chay nhanh hay chay day du.

    "tim quan bun cha ngon o Ha Noi"      -> quick, category=food
    "len ke hoach 3 ngay o Da Nang"       -> plan, city=Da Nang, days=3

Day la node dau tien cua graph. Xem so do luong trong graph.py.
"""

from pydantic import BaseModel, Field

from app.llm import ask_json
from app.state import Intent

_SYSTEM = """Ban phan loai y dinh cua nguoi dung trong mot ung dung du lich Viet Nam.

Co 2 loai:
- "quick": nguoi dung chi hoi MOT nhom thong tin. Vi du: "quan an ngon o Hue",
  "khach san gia re Da Lat", "cho choi o Sapa". Dien vao truong quick:
    category = "food" (quan an) | "stay" (cho o) | "play" (tham quan, vui choi)
    city     = thanh pho, de "" neu prompt khong noi
    note     = yeu cau them lay nguyen van tu prompt (vd "gia re", "quan chay")

- "plan": nguoi dung muon mot lich trinh nhieu ngay. Vi du: "len ke hoach 3 ngay
  o Da Nang", "di Hoi An cuoi tuan nay". Dien city va days (0 neu khong noi ro).

Khong doan thanh pho neu nguoi dung khong nhac den - de chuoi rong."""


def route(prompt: str) -> Intent:
    """Phan loai y dinh + trich tham so. Mot lan goi LLM, rat nhanh."""
    return ask_json(_SYSTEM, f'Prompt cua nguoi dung: "{prompt}"', Intent, max_tokens=500)


# ------------------------------------------------- option so thich theo dia diem


class Options(BaseModel):
    """Cac lua chon cho form so thich, sinh rieng cho tung thanh pho."""

    food: list[str] = Field(description="Lua chon am thuc & kieng ky")
    intensity: list[str] = Field(description="Cuong do lich trinh")
    company: list[str] = Field(description="Di cung ai")
    style: list[str] = Field(description="Phong cach trai nghiem")


_OPTIONS_SYSTEM = """Sinh cac lua chon cho form hoi so thich du lich, RIENG cho
thanh pho duoc neu. Moi nhom 4-5 lua chon ngan (duoi 6 tu), bang tieng Viet co dau.

Nhom "style" phai bam dac thu diem den: "san may" cho Da Lat, "may do" cho Hoi An,
"lan bien" cho Nha Trang - khong dung lua chon chung chung.
Cac nhom con lai co the chung, nhung van nen hop voi diem den."""


def preference_options(city: str) -> Options:
    """Goi LLM sinh option dong cho form. Chay ngay khi nguoi dung go xong ten
    thanh pho, nen giu nhanh - day la ly do dung max_tokens nho."""
    return ask_json(_OPTIONS_SYSTEM, f"Thanh pho: {city}", Options, max_tokens=800)
