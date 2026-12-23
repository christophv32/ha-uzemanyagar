"""Reads the real sources once: python -m tests.live"""
import asyncio
import importlib
from pathlib import Path
import sys
import types

import aiohttp

# without the package's __init__, which needs Home Assistant
package = types.ModuleType("fuel")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components/uzemanyagar")]
sys.modules["fuel"] = package
api = importlib.import_module("fuel.api")


async def main():
    failed = False
    async with aiohttp.ClientSession() as session:
        client = api.FuelApi(session)
        for name, call in (("bulletin", client.bulletin), ("rates", client.rates), ("nav", client.nav)):
            try:
                result = await call()
                print(name, "OK", str(result if name != "bulletin" else (result[0], result[1]["Hungary"]))[:300])
            except api.FuelApiError as err:
                failed = True
                print(name, "FAILED", err)
    sys.exit(failed)


asyncio.run(main())
