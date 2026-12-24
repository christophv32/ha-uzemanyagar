// The card in a simulated browser: with one tank and with several cars.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { JSDOM } from "jsdom";

const source = readFileSync(new URL("../../custom_components/uzemanyagar/frontend/uzemanyagar-card.js", import.meta.url), "utf8");

function render(cars = [], config = {}) {
  const { window } = new JSDOM("<body></body>", { runScripts: "outside-only" });
  window.eval(source);
  const hass = { entities: {}, states: {} };
  const add = (id, key, state, attributes) => {
    hass.entities[id] = { entity_id: id, platform: "uzemanyagar", translation_key: key };
    hass.states[id] = { state, attributes, last_updated: "1" };
  };
  add("sensor.b", "benzin", "600", { uzemanyag: "benzin", tele_tank: 30000, tank: 50, datum: "2027-01-11", valtozas: null });
  add("sensor.d", "gazolaj", "640", { uzemanyag: "gazolaj", tele_tank: 32000, tank: 50, datum: "2027-01-11", valtozas: null });
  cars.forEach((c, i) => add(`sensor.c${i}`, "auto", c.state, c));
  const card = window.document.createElement("uzemanyagar-card");
  card.setConfig(config);
  card.hass = hass;
  return card.shadowRoot;
}
const text = (el) => el.textContent.replace(/\s+/g, " ").trim();
const golf = { state: "33000", auto: "Golf", uzemanyag: "benzin", tank: 55 };
const van = { state: "44800", auto: "<b>Furgon</b>", uzemanyag: "gazolaj", tank: 70 };

test("without cars the single tank is shown", () => {
  const root = render();
  assert.match(text(root.querySelector(".tank")), /30.000 Ft ?tele tank, 50 liter/);
  assert.equal(root.querySelector(".car"), null);
});

test("every car has its own row", () => {
  const root = render([golf, van]);
  const rows = [...root.querySelectorAll(".car")].map(text);
  assert.equal(rows.length, 2);
  assert.match(rows[0], /^95 Golf ?55 liter ?33.000 Ft$/);
  assert.match(rows[1], /^D <b>Furgon<\/b> ?70 liter ?44.800 Ft$/);
  assert.equal(root.querySelector(".tank"), null);
});

test("the cars can be switched off", () => {
  const root = render([golf], { cars: false });
  assert.equal(root.querySelector(".car"), null);
  assert.ok(root.querySelector(".tank"));
});

test("a car without a price", () => {
  assert.match(text(render([{ ...golf, state: "unknown" }]).querySelector(".car")), /–$/);
});
