"""Downloads the public files."""
from __future__ import annotations

import asyncio
from datetime import date
import re

import aiohttp

from .parser import ParseError, nav_year_links, parse_bulletin, parse_nav, parse_rates

BULLETIN_PAGE = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"
BULLETIN_URL = "https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en"
RATES_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
NAV_ROOT = "https://nav.gov.hu"
NAV_URL = f"{NAV_ROOT}/ugyfeliranytu/uzemanyag"

_TIMEOUT = aiohttp.ClientTimeout(total=60)


class FuelApiError(Exception):
    """A source cannot be reached or read."""


class FuelApi:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get(self, url: str) -> bytes:
        try:
            async with self._session.get(url, timeout=_TIMEOUT) as resp:
                resp.raise_for_status()
                return await resp.read()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise FuelApiError(f"{url}: {type(err).__name__} {err}") from err

    async def bulletin(self) -> tuple[date, dict[str, dict[str, float]]]:
        """Weekly average prices of the EU countries."""
        try:
            return parse_bulletin(await self._get(BULLETIN_URL))
        except (FuelApiError, ParseError) as first:
            # the file may have moved: look for it on the page
            page = (await self._get(BULLETIN_PAGE)).decode(errors="replace")
            for path in re.findall(r'href="([^"]*/document/download/[^"]+)"', page):
                if "with" in path.lower() and "tax" in path.lower() and "history" not in path.lower():
                    url = path if path.startswith("http") else f"https://energy.ec.europa.eu{path}"
                    try:
                        return parse_bulletin(await self._get(url.replace("&amp;", "&")))
                    except (FuelApiError, ParseError):
                        continue
            raise FuelApiError(str(first)) from first

    async def rates(self) -> dict[date, float]:
        try:
            return parse_rates((await self._get(RATES_URL)).decode())
        except ParseError as err:
            raise FuelApiError(str(err)) from err

    async def nav(self) -> dict[str, dict[str, int]]:
        """Monthly prices of the last two years."""
        links = nav_year_links((await self._get(NAV_URL)).decode(errors="replace"))
        out: dict[str, dict[str, int]] = {}
        for year, path in links[:2]:
            url = path if path.startswith("http") else NAV_ROOT + path
            try:
                out = parse_nav((await self._get(url)).decode(errors="replace"), year) | out
            except ParseError:
                continue  # next year's page may be there without a table
        if not out:
            raise FuelApiError("NAV: no prices found")
        return out
