"""Noi duy nhat trong he thong tao client Claude va goi LLM.

Moi agent deu goi qua 2 ham o day: ask_text() va ask_json().
Muon doi model, doi nha cung cap, them log -> chi sua file nay.
"""

import json
import os
from typing import TypeVar

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)

MODEL = os.getenv("MODEL", "claude-opus-5")

# effort thap = nhanh + re. Du cho viec chon loc/xep hang dia diem.
# Doi thanh "medium"/"high" neu thay ket qua so sai.
EFFORT = "low"

# 9router la proxy tuong thich Anthropic API nen dung thang SDK chinh chu,
# chi doi base_url. De trong ROUTER_BASE_URL = goi thang api.anthropic.com.
_client = anthropic.Anthropic(
    api_key=os.getenv("ROUTER_API_KEY"),
    base_url=os.getenv("ROUTER_BASE_URL") or None,
    timeout=120.0,
)

# Mot so proxy khong hieu output_config. Lan dau bi tu choi thi tat han di.
_use_effort = True


def ask_text(system: str, user: str, max_tokens: int = 2000) -> str:
    """Goi Claude, tra ve text tho."""
    global _use_effort

    kwargs = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    if _use_effort:
        kwargs["output_config"] = {"effort": EFFORT}

    try:
        response = _client.messages.create(**kwargs)
    except anthropic.BadRequestError as e:
        if _use_effort and "output_config" in str(e):
            _use_effort = False
            return ask_text(system, user, max_tokens)
        raise

    return "".join(b.text for b in response.content if b.type == "text")


def ask_json(system: str, user: str, schema: type[T], max_tokens: int = 4000) -> T:
    """Goi Claude va ep ket qua ve dung mot Pydantic model.

    Dung cach mo ta schema trong prompt (thay vi structured output cua API)
    de chay duoc tren moi proxy. Sai JSON thi thu lai dung 1 lan.
    """
    instruction = (
        f"{system}\n\n"
        "Tra loi CHI bang mot doi tuong JSON hop le, khong kem giai thich hay markdown.\n"
        f"JSON phai khop schema sau:\n{json.dumps(schema.model_json_schema(), ensure_ascii=False)}"
    )

    raw = ask_text(instruction, user, max_tokens)
    try:
        return schema.model_validate_json(_strip_fence(raw))
    except Exception as e:
        # Noi ro sai o dau thi lan 2 gan nhu luon sua dung. Chi bao "khong hop le"
        # thi model hay tra lai y het cu.
        retry = ask_text(
            instruction,
            f"{user}\n\nJSON lan truoc bi loi:\n{e}\n\nSua dung nhung cho do va tra lai JSON.",
            max_tokens,
        )
        return schema.model_validate_json(_strip_fence(retry))


def _strip_fence(text: str) -> str:
    """Bo ```json ... ``` neu model lo boc them."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    return text.strip()
