"""Свой прайс на упаковку СДЭК (цены из ЛК) — для тех договоров, где калькулятор API упаковку не считает."""
import re

from .catalog import SERVICES, SERVICES_BY_CODE

PRICED = [s for s in SERVICES if s.group == "pack"]


def prices_to_text(prices: dict[str, float]) -> str:
    lines = []
    for s in PRICED:
        p = prices.get(s.code)
        lines.append(f"{s.title} = {p:g}" if p is not None else f"{s.title} = ")
    return "\n".join(lines)


def parse_prices(text: str) -> dict[str, float]:
    """Строки «Название = цена» (как в выводе /prices) или «КОД = цена». Пустая цена — нет в прайсе."""
    by_title = {s.title.lower(): s.code for s in PRICED}
    out: dict[str, float] = {}
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Строка {n}: нужно «Название = цена»")
        name, _, value = line.rpartition("=")
        name = name.strip()
        code = name.upper() if name.upper() in SERVICES_BY_CODE else by_title.get(name.lower())
        if not code:
            raise ValueError(f"Строка {n}: не знаю упаковку «{name}» — оставьте названия как в списке")
        value = re.sub(r"[^\d.,]", "", value).replace(",", ".")
        if not value:
            continue
        try:
            price = float(value)
        except ValueError:
            raise ValueError(f"Строка {n}: цена должна быть числом")
        if price < 0 or price > 100000:
            raise ValueError(f"Строка {n}: странная цена")
        out[code] = price
    return out
