"""Parsers, config flow, entities, change events."""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.uzemanyagar.api import BULLETIN_PAGE, BULLETIN_URL, NAV_ROOT, NAV_URL, RATES_URL
from custom_components.uzemanyagar.const import CARD_URL, DOMAIN, EVENT_CHANGE, VERSION
from custom_components.uzemanyagar.parser import ParseError, nav_year_links, next_month, parse_bulletin, parse_nav, parse_rates, rate_for

from . import fixtures as f

NOW = datetime(2027, 1, 14, 9, 0, tzinfo=timezone.utc)
Y27 = f"{NAV_ROOT}/ugyfeliranytu/uzemanyag/2027-ben-alkalmazhato-uzemanyagarak"
Y26 = f"{NAV_ROOT}/ugyfeliranytu/uzemanyag/2026-ban-alkalmazhato-uzemanyagarak"


def test_bulletin():
    day, prices = parse_bulletin(f.bulletin())
    assert day == date(2027, 1, 11)
    assert prices["Hungary"] == {"benzin": 1.5, "gazolaj": 1.6, "lpg": 1.0}
    assert "lpg" not in prices["Austria"] and len(prices) == 8
    assert parse_bulletin(f.bulletin(as_number=46398))[0] == date(2027, 1, 11)
    with pytest.raises(ParseError):
        parse_bulletin(b"<html>")


def test_rates():
    rates = parse_rates(f.RATES)
    assert rate_for(rates, date(2027, 1, 11)) == 400  # the last one before it
    assert rate_for(rates, date(2027, 1, 12)) == 410


def test_nav():
    assert [y for y, _ in nav_year_links(f.NAV_INDEX)] == [2027, 2026]
    assert parse_nav(f.NAV_2026, 2026) == {"2026-12": {"benzin": 610, "gazolaj": 640, "lpg": 380}, "2026-07": {"benzin": 660, "gazolaj": 670, "lpg": 370}}
    assert parse_nav(f.nav_2027(f.JANUARY), 2027)["2026-12"]["benzin"] == 610
    assert next_month(date(2026, 12, 24)) == "2027-01" and next_month(date(2027, 1, 31)) == "2027-02"


@pytest.fixture
def web(aioclient_mock, freezer):
    freezer.move_to(NOW)

    def serve(book=f.bulletin(), nav=f.nav_2027(f.JANUARY), status=200):
        aioclient_mock.clear_requests()
        aioclient_mock.get(BULLETIN_URL, content=book, status=status)
        aioclient_mock.get(BULLETIN_PAGE, text="", status=status)
        aioclient_mock.get(RATES_URL, text=f.RATES)
        aioclient_mock.get(NAV_URL, text=f.NAV_INDEX, status=status)
        aioclient_mock.get(Y27, text=nav)
        aioclient_mock.get(Y26, text=f.NAV_2026)

    serve()
    return serve


async def setup(hass):
    await hass.config.async_set_time_zone("Europe/Budapest")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"tank": 50, "countries": ["Slovakia", "Austria"]})
    await hass.async_block_till_done()
    return result


async def refresh(hass, freezer):
    freezer.tick(timedelta(hours=6, minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_entities(hass: HomeAssistant, web):
    assert (await setup(hass))["type"] is FlowResultType.CREATE_ENTRY
    petrol = hass.states.get("sensor.uzemanyagar_petrol_95")
    assert petrol.state == "600.0"
    assert petrol.attributes["tele_tank"] == 30000 and petrol.attributes["valtozas"] is None
    assert [(c["orszag"], c["kulonbseg"]) for c in petrol.attributes["orszagok"]] == [("Magyarország", 0), ("Szlovákia", 4), ("Ausztria", 40)]
    nav = hass.states.get("sensor.uzemanyagar_nav_price_petrol_95")
    assert nav.state == "600" and nav.attributes["kovetkezo"] is None and nav.attributes["honap"] == "január"
    assert [m for m, _ in nav.attributes["elozmeny"]] == ["2026-07", "2026-12", "2027-01"]


async def test_change_events(hass: HomeAssistant, web, freezer):
    events = []
    hass.bus.async_listen(EVENT_CHANGE, callback(lambda e: events.append(e.data)))
    await setup(hass)
    await refresh(hass, freezer)
    assert events == []
    web(book=f.bulletin("2027-01-18", (1510, 1580, None, None, None, 1000)), nav=f.nav_2027(f.FEBRUARY, f.JANUARY))
    await refresh(hass, freezer)
    await refresh(hass, freezer)
    assert [(e["tipus"], e["ervenyes"]) for e in events] == [("heti", "2027-01-18"), ("nav", "2027-02")]
    assert events[1]["szoveg"] == "95-ös benzin +12 Ft, Gázolaj −5 Ft" and events[1]["honap"] == "február"
    nav = hass.states.get("sensor.uzemanyagar_nav_price_petrol_95")
    assert (nav.attributes["kovetkezo"], nav.attributes["valtozas"]) == (612, 12)
    assert hass.states.get("sensor.uzemanyagar_petrol_95").attributes["valtozas"] is not None


async def test_keeps_data_when_sources_fail(hass: HomeAssistant, web, freezer):
    await setup(hass)
    web(status=503)
    await refresh(hass, freezer)
    assert hass.states.get("sensor.uzemanyagar_petrol_95").state == "600.0"


async def test_card_served(hass: HomeAssistant, hass_client, web):
    await setup(hass)
    assert (await (await hass_client()).get(CARD_URL)).status == 200


async def choose(hass, entry, step, *inputs):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})
    for user_input in inputs:
        result = await hass.config_entries.options.async_configure(result["flow_id"], user_input)
    await hass.async_block_till_done()
    return result


async def test_cars(hass: HomeAssistant, web):
    await setup(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert menu["type"] is FlowResultType.MENU and menu["menu_options"] == ["settings", "add_car"]

    golf, van = {"name": " Golf ", "fuel": "benzin", "tank": 55}, {"name": "Furgon", "fuel": "gazolaj", "tank": 70}
    await choose(hass, entry, "add_car", golf)
    await choose(hass, entry, "edit_car", {**golf, "tank": 60})  # the only one, no need to pick
    await choose(hass, entry, "add_car", van)
    assert [c["name"] for c in entry.options["cars"]] == ["Golf", "Furgon"]
    state = hass.states.get("sensor.uzemanyagar_golf")
    assert (state.state, state.attributes["tank"], state.attributes["unit_of_measurement"]) == ("36000", 60, "Ft")
    diesel = float(hass.states.get("sensor.uzemanyagar_diesel").state)
    assert float(hass.states.get("sensor.uzemanyagar_furgon").state) == round(diesel * 70)

    for name, error in (("golf", "name_taken"), ("  ", "name_missing")):
        assert (await choose(hass, entry, "add_car", {**van, "name": name}))["errors"] == {"name": error}

    # a new name keeps the sensor
    await choose(hass, entry, "edit_car", {"cars": entry.options["cars"][1]["id"]}, {**van, "name": "Busz"})
    assert hass.states.get("sensor.uzemanyagar_furgon").attributes["auto"] == "Busz"

    # the settings and the cars do not touch each other
    await choose(hass, entry, "settings", {"tank": 40, "countries": ["Austria"]})
    assert len(entry.options["cars"]) == 2
    assert hass.states.get("sensor.uzemanyagar_petrol_95").attributes["tele_tank"] == 24000

    await choose(hass, entry, "remove_car", {"cars": [entry.options["cars"][0]["id"]]})
    assert hass.states.get("sensor.uzemanyagar_golf") is None
    assert hass.states.get("sensor.uzemanyagar_furgon") is not None
    assert entry.options["tank"] == 40 and entry.options["countries"] == ["Austria"]


def test_versions_match():
    manifest = Path(__file__).parents[1] / "custom_components" / DOMAIN / "manifest.json"
    assert json.loads(manifest.read_text(encoding="utf-8"))["version"] == VERSION
