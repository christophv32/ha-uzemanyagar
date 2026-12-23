"""Turns the published files into prices (no Home Assistant imports, so it is easy to test)."""
from __future__ import annotations

from datetime import date, timedelta
import html
import io
import re
from typing import Any
import zipfile

MONTHS = ["január", "február", "március", "április", "május", "június", "július", "augusztus",
          "szeptember", "október", "november", "december"]
COUNTRIES = {
    "Austria": "Ausztria", "Belgium": "Belgium", "Bulgaria": "Bulgária", "Croatia": "Horvátország", "Cyprus": "Ciprus",
    "Czechia": "Csehország", "Denmark": "Dánia", "Estonia": "Észtország", "Finland": "Finnország", "France": "Franciaország",
    "Germany": "Németország", "Greece": "Görögország", "Hungary": "Magyarország", "Ireland": "Írország", "Italy": "Olaszország",
    "Latvia": "Lettország", "Lithuania": "Litvánia", "Luxembourg": "Luxemburg", "Malta": "Málta", "Netherlands": "Hollandia",
    "Poland": "Lengyelország", "Portugal": "Portugália", "Romania": "Románia", "Slovakia": "Szlovákia",
    "Slovenia": "Szlovénia", "Spain": "Spanyolország", "Sweden": "Svédország",
}
_BULLETIN_FUELS = (("benzin", r"super\s*95"), ("gazolaj", r"automotive gas oil"), ("lpg", r"lpg motor"))


class ParseError(Exception):
    """The file does not look as expected."""


def _cells(row: str, strings: list[str]) -> dict[str, str]:
    out = {}
    for match in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', row, re.S):
        value = re.search(r"<(?:v|t)[^>]*>(.*?)</(?:v|t)>", match[3] or "", re.S)
        if value:
            out[match[1]] = strings[int(value[1])] if 't="s"' in match[2] else html.unescape(value[1])
    return out


def _bulletin_date(value: str) -> date:
    if re.fullmatch(r"\d{5}(\.0+)?", value):  # Excel day number
        return date(1899, 12, 30) + timedelta(days=int(float(value)))
    if match := re.search(r"(\d{4})-(\d\d)-(\d\d)", value):
        return date(int(match[1]), int(match[2]), int(match[3]))
    if match := re.search(r"(\d\d?)[/.](\d\d?)[/.](\d{4})", value):
        return date(int(match[3]), int(match[2]), int(match[1]))
    raise ParseError(f"no date in the bulletin: {value[:40]}")


def parse_bulletin(content: bytes) -> tuple[date, dict[str, dict[str, float]]]:
    """Weekly Oil Bulletin, prices with taxes: the day and EUR per litre by country and fuel."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            sheet = book.read("xl/worksheets/sheet1.xml").decode()
            shared = book.read("xl/sharedStrings.xml").decode()
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError) as err:
        raise ParseError(f"not the expected workbook: {err}") from err
    strings = [
        html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", item, re.S)))
        for item in re.findall(r"<si>(.*?)</si>", shared, re.S)
    ]
    rows = [_cells(r, strings) for r in re.findall(r"<row .*?</row>", sheet, re.S)]
    if len(rows) < 10:
        raise ParseError("the bulletin is too short")
    columns = {
        fuel: next((c for c, title in rows[0].items() if re.search(pattern, title, re.I | re.S)), None)
        for fuel, pattern in _BULLETIN_FUELS
    }
    if not columns["benzin"] or not columns["gazolaj"]:
        raise ParseError("the fuel columns are missing")
    day = _bulletin_date(rows[1].get("A", ""))
    prices: dict[str, dict[str, float]] = {}
    for row in rows[2:]:
        if (name := row.get("A", "").strip()) in COUNTRIES:
            prices[name] = {f: float(row[c]) / 1000 for f, c in columns.items() if c and row.get(c)}
    if not prices.get("Hungary"):
        raise ParseError("Hungary is missing from the bulletin")
    return day, prices


def parse_rates(text: str) -> dict[date, float]:
    """HUF for one EUR by day, from the file of the European Central Bank."""
    rates = {}
    for match in re.finditer(r"""<Cube time=["'](\d{4}-\d\d-\d\d)["']>(.*?)</Cube>""", text, re.S):
        if rate := re.search(r"""currency=["']HUF["'] rate=["']([\d.]+)["']""", match[2]):
            rates[date.fromisoformat(match[1])] = float(rate[1])
    if not rates:
        raise ParseError("no HUF rate")
    return rates


def rate_for(rates: dict[date, float], day: date) -> float:
    """The rate of the day, or of the last working day before it."""
    earlier = [d for d in rates if d <= day]
    return rates[max(earlier) if earlier else min(rates)]


def nav_year_links(text: str) -> list[tuple[int, str]]:
    """Yearly price pages, the latest first."""
    links = {int(y): url for url, y in re.findall(r'href="([^"]*/(\d{4})-[^"/]*uzemanyag[^"]*)"', text)}
    return sorted(links.items(), reverse=True)


def _text(cell: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cell))).strip()


def parse_nav(text: str, year: int) -> dict[str, dict[str, int]]:
    """Monthly prices as ``{"2027-01": {"benzin": 640, ...}}`` in HUF per litre."""
    table = re.search(r"<table.*?</table>", text, re.S | re.I)
    if not table:
        raise ParseError("no price table on the NAV page")
    rows = [
        [_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S | re.I)]
        for row in re.findall(r"<tr.*?</tr>", table[0], re.S | re.I)
    ]
    columns: dict[str, int] = {}
    for n, title in enumerate(rows[0]):
        low = title.lower()
        if "védett" in low:  # the capped price of 2026, only for some of the drivers
            continue
        for fuel, word in (("benzin", "95"), ("gazolaj", "gázolaj"), ("lpg", "lpg")):
            if n and word in low:
                columns.setdefault(fuel, n)
    out: dict[str, dict[str, int]] = {}
    for row in rows[1:]:
        month = re.match(r"([a-záéíóöőúüű]+)(?:\s*\((\d{4})\))?", row[0].lower()) if row else None
        if not month or month[1] not in MONTHS:
            continue
        prices = {f: int(row[c]) for f, c in columns.items() if c < len(row) and row[c].isdigit()}
        if prices:
            out[f"{month[2] or year}-{MONTHS.index(month[1]) + 1:02}"] = prices
    if not out:
        raise ParseError("no months in the NAV table")
    return out


def next_month(day: date) -> str:
    return f"{day.year + day.month // 12}-{day.month % 12 + 1:02}"


def month_name(key: str) -> str:
    return MONTHS[int(key[5:]) - 1]


def in_huf(prices: dict[str, dict[str, float]], rate: float) -> dict[str, dict[str, float]]:
    return {c: {f: round(p * rate, 1) for f, p in fuels.items()} for c, fuels in prices.items()}


def neighbours(prices: dict[str, dict[str, float]], fuel: str, countries: list[str]) -> list[dict[str, Any]]:
    """The chosen countries and Hungary, the cheapest first."""
    home = prices.get("Hungary", {}).get(fuel)
    if home is None:
        return []
    out = [
        {"orszag": COUNTRIES[c], "ar": prices[c][fuel], "kulonbseg": round(prices[c][fuel] - home, 1), "itthon": c == "Hungary"}
        for c in {*countries, "Hungary"}
        if fuel in prices.get(c, {})
    ]
    return sorted(out, key=lambda i: i["ar"])
