"""3 agent chuyen trach: an - o - choi.

Ca 3 cung MOT pattern, chi khac cau search va mo ta yeu cau:

    search web  ->  LLM chon loc tu ket qua  ->  lam giau du lieu (toa do, anh)

Dat chung mot file de nhin thay ro su giong nhau do. Muon them agent thu 4
(vd: agent mua sam) thi copy 4 dong cua food_agent la xong.
"""

from concurrent.futures import ThreadPoolExecutor

from app import tools
from app.llm import ask_json
from app.state import Category, Place, PlaceList

# Quy tac quan trong nhat cua ca he thong: LLM khong duoc bia dia diem.
SYSTEM = """Ban la tro ly du lich am hieu Viet Nam.

QUY TAC BAT BUOC:
- CHI duoc chon dia diem xuat hien trong KET QUA TIM KIEM duoc cung cap.
- TUYET DOI khong tu nghi ra ten quan, ten khach san, dia chi hay URL.
- Neu ket qua tim kiem khong du, tra ve it dia diem hon - khong duoc bia them.
- source_url phai la mot URL co that trong ket qua tim kiem.

VE GIA (price_min / price_max, don vi VND):
- Uu tien con so co trong ket qua tim kiem.
- Khong co thi uoc tinh theo mat bang gia Viet Nam, va cho mot KHOANG rong hop ly.
- price_min/price_max = 0 neu that su khong doan duoc.

VE indoor: true neu dia diem o trong nha (bao tang, quan an co phong may,
trung tam thuong mai), false neu ngoai troi (bai bien, nui, pho di bo).

VE rating: chi dien khi ket qua tim kiem co noi ro diem so (vd "4.5/5 tren
Google Maps"). Khong co thi de trong - TUYET DOI khong tu cham diem.
"""

_UNIT = {
    "food": "gia mot nguoi mot bua",
    "stay": "gia mot dem cho mot phong doi",
    "play": "gia ve vao cua mot nguoi (0 neu mien phi)",
}

# Luat rieng cho tung nhom, noi them vao SYSTEM. Nhom nao khong co thi bo qua.
_RULES = {
    "food": """
TRUONG name PHAI LA TEN QUAN, KHONG PHAI TEN MON:
- Dung: "Pho Thin 13 Lo Duc", "Bun cha Huong Lien", "Banh canh co Cuc".
- Sai: "Pho Ha Noi", "Bun thang", "Xoi khuc" - day la ten mon, link Google Maps
  se vo dung. Ket qua tim kiem chi ke ten mon ma khong noi quan nao => BO QUA.

DA DANG LOAI MON (quan trong):
- Moi mon chi duoc toi da 2 quan. Mot danh sach toan quan hai san la SAI, du
  ket qua tim kiem co nhieu quan hai san den may.
- Nguoi dung neu mon yeu thich => xep len dau, nhung KHONG qua mot nua so quan.
  Phan con lai phai la mon khac de ho doi vi trong ca chuyen.
- Nguoi dung neu kieng ky (an chay, di ung) => bat buoc tuan thu, va van phai
  da dang trong pham vi cho phep.
- Van phai chon DU so luong duoc yeu cau khi ket qua tim kiem con quan phu hop.
  Thieu so luong se lam trong khung gio an trong lich trinh.
- Phan lon phai la quan an BUA CHINH (an no). Toi da 1 quan an vat / che /
  ca phe trong ca danh sach: cac muc nay se duoc xep vao bua trua va bua toi,
  mot lich trinh an trua bang che la SAI.

UU TIEN QUAN DIA PHUONG:
- Uu tien quan lau nam, quan binh dan dong khach dia phuong, va quan co dau
  hieu danh gia that trong ket qua (diem so, so luot danh gia, nhieu nguon nhac den).
- HA UU TIEN ket qua tu trang co nhan (TRANG DAT CHO/QUANG CAO): do la noi dung
  tra tien, khong phai danh gia that. Chi lay khi khong con nguon nao khac.
""",
}


def food_agent(city: str, need: str, count: int = 6, with_coords: bool = False) -> list[Place]:
    """Tim quan an dang trai nghiem.

    Tim bang HAI goc: mot cau hoi theo mon (de moi ra nhieu loai mon khac nhau)
    va mot cau hoi theo danh gia. Chi mot cau thi ket qua de bi don vao mot mon,
    nhat la khi nguoi dung co neu so thich.
    """
    queries = [
        f"cac mon an dac san {city} an o dau ngon",
        f"quan an ngon {city} {need} danh gia google maps dia chi",
    ]
    return _find("food", city, need, queries, count, with_coords)


def stay_agent(city: str, need: str, count: int = 5, with_coords: bool = False) -> list[Place]:
    """Tim cho o. Khong lay duoc gia phong theo ngay tu nguon mien phi,
    nen gia o day la mat bang gia tham khao - nguoi dung tu dat qua link."""
    queries = [f"khach san homestay {city} {need} danh gia gia phong"]
    return _find("stay", city, need, queries, count, with_coords)


def play_agent(city: str, need: str, count: int = 8, with_coords: bool = False) -> list[Place]:
    """Tim diem tham quan / vui choi. Day la agent DUY NHAT lay anh:
    Wikipedia chi co anh cho danh thang, tra nham anh neu tim quan an."""
    queries = [f"dia diem tham quan vui choi noi tieng {city} {need} nen di"]
    places = _find("play", city, need, queries, count, with_coords)
    _fill_images(places)
    return places


# ------------------------------------------------------------- pattern chung


def _find(
    category: Category,
    city: str,
    need: str,
    queries: list[str],
    count: int,
    with_coords: bool,
) -> list[Place]:
    snippets = "\n\n".join(tools.search_snippets(q, max_results=8) for q in queries)

    result = ask_json(
        SYSTEM + _RULES.get(category, ""),
        f"""Thanh pho: {city}
Yeu cau cua nguoi dung: {need or "khong co yeu cau dac biet"}
Can chon: {count} dia diem thuoc nhom "{category}".
Don vi gia: {_UNIT[category]}.

KET QUA TIM KIEM:
{snippets}

Hay chon ra toi da {count} dia diem tot nhat tu ket qua tren, xep theo do nen di.
Truong "why" viet mot cau ngan bang tieng Viet, noi ro diem dac biet.

Prompt nay viet khong dau cho gon, nhung KET QUA TRA VE phai la tieng Viet CO DAU
day du: giu nguyen ten rieng co dau nhu trong ket qua tim kiem.""",
        PlaceList,
    )

    places = result.places[:count]
    for p in places:
        p.category = category  # phong khi LLM dien sai nhom

    if with_coords:
        _fill_coords(places, city)
    return places


def _fill_coords(places: list[Place], city: str) -> None:
    """Nominatim gioi han 1 req/giay nen chay tuan tu (tools.geocode tu cho)."""
    for p in places:
        if coords := tools.geocode(p.name, city):
            p.lat, p.lon = coords


def _fill_images(places: list[Place]) -> None:
    """Wikipedia khong gioi han toc do -> lay anh song song cho nhanh."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        for place, url in zip(places, pool.map(lambda p: tools.wiki_image(p.name), places)):
            place.image_url = url
