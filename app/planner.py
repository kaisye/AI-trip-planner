"""Bien danh sach dia diem roi rac thanh lich trinh theo ngay.

3 viec, deu bang Python thuan - KHONG goi LLM:
  1. cluster()      - gom dia diem gan nhau vao cung mot ngay (k-means tren toa do)
  2. build_days()   - xep vao khung Sang/Trua/Chieu/Toi, ne mua
  3. check_budget() - cong tien va so voi ngan sach

Ly do khong dung LLM o day: LLM xep lich theo dia ly rat kem (sang Quan 1,
trua Quan 7, chieu lai Quan 1) va hay cong sai so hoc.
"""

from datetime import date, timedelta

from app.state import Budget, DayPlan, Place, PlanItem, TripRequest

SLOTS = ["Sang", "Trua", "Chieu", "Toi"]


# ------------------------------------------------------------------ 1. cluster


def cluster(places: list[Place], k: int) -> list[list[Place]]:
    """Chia places thanh k nhom theo vi tri dia ly (k-means don gian).

    Dia diem khong co toa do duoc chia deu vao cac nhom o cuoi.
    """
    if k <= 1:
        return [places]

    located = [p for p in places if p.lat is not None and p.lon is not None]
    unlocated = [p for p in places if p.lat is None or p.lon is None]

    # Qua it diem co toa do de phan cum -> rai deu cho xong.
    if len(located) <= k:
        return _spread(located + unlocated, [[] for _ in range(k)])

    # Khoi tao k tam cum bang cach lay mau deu tren truc kinh do,
    # de cac tam trai ra tren ban do thay vi chum lai mot cho.
    located.sort(key=lambda p: (p.lon, p.lat))
    step = len(located) / k
    centers = [(located[int(i * step)].lat, located[int(i * step)].lon) for i in range(k)]

    groups: list[list[Place]] = []
    for _ in range(10):  # 10 vong la du hoi tu cho vai chuc diem
        groups = _assign(located, centers)
        centers = [
            (sum(q.lat for q in g) / len(g), sum(q.lon for q in g) / len(g)) if g else centers[i]
            for i, g in enumerate(groups)
        ]

    return _spread(unlocated, groups)


def _assign(places: list[Place], centers: list[tuple[float, float]]) -> list[list[Place]]:
    """Chia deu dia diem cho cac cum: moi vong, tung cum lan luot nhan dia diem
    gan no nhat trong so con lai.

    K-means thuan tuy tao cum rat lech - mot ngay 4 diem, ngay khac 1 diem, tuc
    la ngay do trong lich bi trong khung gio. Chia theo vong bao dam so diem cac
    ngay chenh nhau toi da 1, doi lai vai diem phai di vao cum xa thu hai - trong
    pham vi mot thanh pho thi chenh lech do khong dang ke.
    """
    groups: list[list[Place]] = [[] for _ in centers]
    remaining = list(range(len(places)))

    while remaining:
        for group, center in zip(groups, centers):
            if not remaining:
                break
            nearest = min(remaining, key=lambda j: _dist2((places[j].lat, places[j].lon), center))
            group.append(places[nearest])
            remaining.remove(nearest)

    return groups


def _dist2(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Binh phuong khoang cach. Khong can can bac hai vi chi dung de so sanh."""
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _spread(places: list[Place], groups: list[list[Place]]) -> list[list[Place]]:
    """Rai deu cac dia diem con lai vao nhom dang it phan tu nhat."""
    for p in places:
        min(groups, key=len).append(p)
    return groups


# --------------------------------------------------------------- 2. build_days


def build_days(
    request: TripRequest,
    foods: list[Place],
    attractions: list[Place],
    forecast: list[dict],
) -> list[DayPlan]:
    """Xep lich tung ngay: 2 diem tham quan + 2 bua an, ne mua."""
    start = date.fromisoformat(request.start_date)
    groups = cluster(attractions, request.days)
    food_groups = cluster(foods, request.days)

    # Ngay mua thi uu tien cum co nhieu dia diem trong nha nhat.
    rainy = [i for i, w in enumerate(forecast) if w.get("rainy")]
    if rainy:
        groups.sort(key=lambda g: -sum(1 for p in g if p.indoor))
        order = rainy + [i for i in range(request.days) if i not in rainy]
        groups = [g for _, g in sorted(zip(order, groups))]

    days = []
    for i in range(request.days):
        w = forecast[i] if i < len(forecast) else {}
        day = DayPlan(
            day=i + 1,
            date=(start + timedelta(days=i)).isoformat(),
            weather=w.get("text", ""),
            rainy=bool(w.get("rainy")),
        )

        sights = groups[i] if i < len(groups) else []
        meals = food_groups[i] if i < len(food_groups) else []

        # Khung ngay co dinh: tham quan - an trua - tham quan - an toi.
        # Phuong an thay the lay tu chinh cum nay, KHONG search rieng.
        if sights:
            day.items.append(_item("Sang", sights[0], sights[1:3]))
        if meals:
            day.items.append(_item("Trua", meals[0], meals[1:3]))
        if len(sights) > 1:
            day.items.append(_item("Chieu", sights[1], sights[2:4]))
        if len(meals) > 1:
            day.items.append(_item("Toi", meals[1], meals[2:4]))

        days.append(day)
    return days


def _item(slot: str, place: Place, alternatives: list[Place]) -> PlanItem:
    note = ""
    if place.indoor:
        note = "Trong nha - di duoc ca khi mua"
    return PlanItem(slot=slot, place=place, note=note, alternatives=alternatives)


# ------------------------------------------------------------- 3. check_budget


def check_budget(request: TripRequest, days: list[DayPlan], hotels: list[Place]) -> Budget:
    """Cong tien bang Python. Vuot ngan sach van xuat, chi canh bao."""
    nights = max(request.days - 1, 1)
    stay = hotels[0].price_avg * nights if hotels else 0

    food = sum(i.place.price_avg for d in days for i in d.items if i.place.category == "food")
    play = sum(i.place.price_avg for d in days for i in d.items if i.place.category == "play")

    return Budget(stay=stay, food=food, play=play, limit=request.budget_total)


def budget_warnings(budget: Budget, request: TripRequest) -> list[str]:
    """Canh bao cu the theo tung hang muc de nguoi dung biet cat o dau."""
    warnings = []
    if budget.over:
        warnings.append(
            f"Tong chi phi uoc tinh {budget.total // 1000:,}k vuot ngan sach "
            f"{budget.limit // 1000:,}k khoang {budget.diff // 1000:,}k."
        )
    for name, spent, limit in [
        ("Cho o", budget.stay, request.budget_stay),
        ("An uong", budget.food, request.budget_food),
        ("Tham quan", budget.play, request.budget_play),
    ]:
        if limit and spent > limit:
            warnings.append(f"{name}: {spent // 1000:,}k / {limit // 1000:,}k du kien.")
    return warnings
