"""Toan bo kieu du lieu cua he thong. Doc file nay dau tien.

3 nhom:
  1. Place            - mot dia diem (quan an / khach san / cho choi)
  2. Intent + TripRequest - dau vao, sau khi router doc prompt cua nguoi dung
  3. PlanState        - state chay xuyen suot LangGraph
"""

from typing import Literal, TypedDict
from urllib.parse import quote_plus

from pydantic import BaseModel, Field, computed_field, field_validator
from pydantic.json_schema import SkipJsonSchema

# food = quan an, stay = cho o, play = diem tham quan / vui choi
Category = Literal["food", "stay", "play"]


# ---------------------------------------------------------------- 1. Dia diem


class Place(BaseModel):
    """Mot dia diem. Agent CHI duoc dien tu ket qua web search, khong tu bia."""

    name: str
    category: Category
    area: str = Field("", description="Quan/phuong/khu vuc, vd 'Quan 1', 'Pho co'")
    why: str = Field("", description="Mot dong ly do nen den")

    # Gia luon la KHOANG va luon la uoc tinh. VND.
    # food/play: moi nguoi. stay: moi dem.
    price_min: int = 0
    price_max: int = 0

    rating: float | None = None
    source_url: str = Field("", description="Trang web search da lay thong tin nay")

    # indoor quyet dinh viec xep lich khi troi mua
    indoor: bool = False

    # Cac truong duoi day do TOOL dien, khong phai LLM. SkipJsonSchema xoa chung
    # khoi model_json_schema() - tuc la khoi cai schema ma llm.ask_json() dan vao
    # prompt. Khong nhin thay thi LLM khong dien bua vao duoc.
    lat: SkipJsonSchema[float | None] = None
    lon: SkipJsonSchema[float | None] = None
    image_url: SkipJsonSchema[str] = ""

    @field_validator("lat", "lon", "rating", mode="before")
    @classmethod
    def _empty_to_none(cls, v: object) -> object:
        """LLM hay tra "" thay vi null cho so bo trong -> coi nhu khong co."""
        return None if v == "" else v

    # computed_field = tinh tu cac truong tren, va TU DONG co mat khi
    # serialize sang JSON tra ve cho UI. LLM khong dien nhung truong nay.
    @computed_field
    @property
    def maps_url(self) -> str:
        """Link Google Maps luon tao duoc, khong can API."""
        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(self.name)}"

    @computed_field
    @property
    def price_text(self) -> str:
        if not self.price_max:
            return "chua ro gia"
        return f"{self.price_min // 1000}-{self.price_max // 1000}k (uoc tinh)"

    @property
    def price_avg(self) -> int:
        return (self.price_min + self.price_max) // 2


class PlaceList(BaseModel):
    """Vo boc de LLM tra ve mot danh sach Place (JSON goc phai la object)."""

    places: list[Place]


# ------------------------------------------------------- 2. Dau vao nguoi dung


class Preferences(BaseModel):
    """4 nhom so thich da chot voi nguoi dung."""

    food: str = Field("", description="Am thuc & kieng ky, vd 'an chay, khong an cay'")
    intensity: str = Field("", description="Cuong do lich trinh: thu gian / vua / day dac")
    company: str = Field("", description="Di cung ai: mot minh / cap doi / gia dinh co tre nho / nhom ban")
    style: str = Field("", description="Phong cach: van hoa / thien nhien / an choi / check-in")

    def as_prompt(self) -> str:
        parts = [v for v in (self.food, self.intensity, self.company, self.style) if v]
        return "; ".join(parts) if parts else "khong co yeu cau dac biet"


class TripRequest(BaseModel):
    """Che do PLAN DAY DU - sau khi nguoi dung dien form."""

    city: str
    start_date: str = Field(description="YYYY-MM-DD")
    days: int = Field(ge=1, le=7)

    # Ngan sach VND. Nguoi dung nhap tong, he thong chia 45/30/25.
    budget_stay: int
    budget_food: int
    budget_play: int

    preferences: Preferences = Preferences()

    @property
    def budget_total(self) -> int:
        return self.budget_stay + self.budget_food + self.budget_play


class QuickQuery(BaseModel):
    """Che do TRUY VAN NHANH - chi goi 1 agent, khong xuat file."""

    category: Category
    city: str = Field("", description="De trong neu prompt khong noi ro dia diem")
    note: str = Field("", description="Yeu cau them lay tu prompt, vd 'quan chay', 'gia re'")


class Intent(BaseModel):
    """Ket qua cua router_node: nguoi dung muon gi."""

    kind: Literal["quick", "plan"]
    quick: QuickQuery | None = None

    # Voi kind="plan", router chi trich duoc thanh pho + so ngay tu prompt.
    # Ngay di / ngan sach / so thich se do form thu thap tiep.
    city: str = ""
    days: int = 0


# ------------------------------------------------------------ 3. Ke hoach


class PlanItem(BaseModel):
    """Mot muc trong lich trinh mot ngay."""

    slot: str = Field(description="Sang / Trua / Chieu / Toi")
    place: Place
    note: str = ""
    alternatives: list[Place] = []


class DayPlan(BaseModel):
    day: int
    date: str
    weather: str = ""
    rainy: bool = False
    items: list[PlanItem] = []


class Budget(BaseModel):
    """Tinh bang Python, khong bao gio de LLM cong tien."""

    stay: int = 0
    food: int = 0
    play: int = 0
    limit: int = 0

    @property
    def total(self) -> int:
        return self.stay + self.food + self.play

    @property
    def over(self) -> bool:
        return bool(self.limit) and self.total > self.limit

    @property
    def diff(self) -> int:
        return self.total - self.limit


class PlanState(TypedDict, total=False):
    """State chay xuyen suot LangGraph (xem graph.py de thay luong).

    3 agent chay song song ghi vao 3 key khac nhau (hotels/foods/attractions)
    nen khong can reducer.
    """

    request: TripRequest
    forecast: list[dict]  # {date, text, rainy} moi ngay - lay truoc khi goi agent
    hotels: list[Place]
    foods: list[Place]
    attractions: list[Place]
    days: list[DayPlan]
    budget: Budget
    warnings: list[str]
    html_path: str
