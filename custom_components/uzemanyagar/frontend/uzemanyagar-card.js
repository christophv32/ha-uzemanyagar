/* Üzemanyagár – Lovelace card. Bundled with the integration, no resource setup needed. */
const PLATFORM = "uzemanyagar";
const FUEL = { benzin: ["95", "95-ös benzin", "#2fb457"], gazolaj: ["D", "Gázolaj", "#e8a317"], lpg: ["LPG", "LPG autógáz", "#3b8fe0"] };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (v) => Math.round(v).toLocaleString("hu-HU");
const signed = (v) => { const r = Math.round(v); return (r > 0 ? "+" : r < 0 ? "−" : "±") + num(Math.abs(r)); };
const MON = ["jan", "febr", "márc", "ápr", "máj", "jún", "júl", "aug", "szept", "okt", "nov", "dec"];

/* Seven segment digits, like on the price sign of a filling station */
const SEG = ["M4 2h12l-3 4H7z", "M18 4v14l-2 2-2-3V8z", "M18 24v14l-4-4v-9l2-3z", "M4 40h12l-3-4H7z", "M2 24v14l4-4v-9l-2-3z", "M2 4v14l2 2 2-3V8z", "M5 21l2-2h6l2 2-2 2H7z"];
const ON = { 0: "012345", 1: "12", 2: "01346", 3: "01236", 4: "1256", 5: "02356", 6: "023456", 7: "012", 8: "0123456", 9: "012356", "-": "6" };
const led = (text) => `<svg class="led" viewBox="0 0 ${text.length * 24} 42">${[...text].map((ch, n) => `<g transform="translate(${n * 24 + 2} 0) skewX(-4)">${SEG.map((d, i) => `<path d="${d}" class="${(ON[ch] || "").includes(i) ? "on" : ""}"/>`).join("")}</g>`).join("")}</svg>`;

class UzemanyagarCard extends HTMLElement {
  static getStubConfig() { return {}; }

  static getConfigForm() {
    const labels = { title: "Cím", fuel: "Kiemelt üzemanyag", lpg: "LPG is", cars: "Autók", countries: "Szomszédos országok", chart: "Havi grafikon", nav: "NAV-ár és a jövő havi változás" };
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "fuel", selector: { select: { mode: "dropdown", options: Object.entries(FUEL).map(([value, f]) => ({ value, label: f[1] })) } } },
        { type: "grid", name: "", schema: ["lpg", "cars", "nav", "countries", "chart"].map((name) => ({ name, default: true, selector: { boolean: {} } })) },
      ],
      computeLabel: (s) => labels[s.name],
    };
  }

  setConfig(config) { this._config = { title: "Üzemanyagár", fuel: "benzin", lpg: true, cars: true, countries: true, chart: true, nav: true, ...config }; this._sel = this._config.fuel; this._key = ""; if (this._hass) this.hass = this._hass; }
  getCardSize() { return 6; }

  set hass(hass) {
    this._hass = hass;
    const data = {}; const stamps = []; const cars = [];
    for (const e of Object.values(hass.entities || {})) {
      const s = e.platform === PLATFORM && hass.states[e.entity_id];
      if (!s) continue;
      stamps.push(s.last_updated);
      const item = { ...s.attributes, v: Number(s.state) };
      if (e.translation_key === "auto") cars.push(item); else data[e.translation_key] = item;
    }
    const key = JSON.stringify([stamps, this._sel, this._config]);
    if (key === this._key) return;
    this._key = key; this._render(data, this._config.cars ? cars : []);
  }

  _render(data, cars) {
    const root = this.shadowRoot || this.attachShadow({ mode: "open" });
    const fuels = Object.keys(FUEL).filter((f) => data[f] && (f !== "lpg" || this._config.lpg));
    if (!fuels.length) { root.innerHTML = `<style>${CSS}</style><ha-card><div class="none">Az Üzemanyagár integráció nincs beállítva.</div></ha-card>`; return; }
    if (!fuels.includes(this._sel)) this._sel = fuels[0];
    const cur = data[this._sel], nav = data[`nav_${this._sel}`] || {};
    root.innerHTML = `<style>${CSS}</style><ha-card style="--f:${FUEL[this._sel][2]}">
      <div class="hero"><div class="glow"></div>
        <div class="totem"><div class="cap">${ICON}<span>Ft/l</span></div>${fuels.map((f) => `<button class="p ${f === this._sel ? "sel" : ""}" data-f="${f}" style="--c:${FUEL[f][2]}"><i>${FUEL[f][0]}</i>${led(data[f].v ? String(Math.round(data[f].v)) : "---")}</button>`).join("")}</div>
        <div class="info"><div class="t">${esc(this._config.title)}</div><div class="n">${FUEL[this._sel][1]}</div>
          ${this._change(cur.valtozas)}
          ${cars.length ? "" : `<div class="tank"><b>${cur.tele_tank ? `${num(cur.tele_tank)} Ft` : "–"}</b><span>tele tank, ${cur.tank} liter</span></div>`}
          <div class="date">${cur.datum ? `országos átlag, ${this._date(cur.datum)}` : ""}</div></div></div>
      ${cars.length ? this._cars(cars) : ""}
      ${this._config.nav ? this._nav(data, fuels) : ""}
      ${this._config.countries && cur.orszagok?.length > 1 ? this._countries(cur) : ""}
      ${this._config.chart && nav.elozmeny?.length > 2 ? this._chart(nav) : ""}
      <div class="src">Forrás: Európai Bizottság, Weekly Oil Bulletin (CC BY 4.0) · EKB · NAV</div></ha-card>`;
    root.querySelectorAll("[data-f]").forEach((b) => b.addEventListener("click", () => { this._sel = b.dataset.f; this.hass = this._hass; }));
  }

  _date(iso) { const [, m, d] = iso.split("-").map(Number); return `${MON[m - 1]}. ${d}.`; }

  _change(v) {
    if (v == null) return '<div class="chg flat">heti változás a jövő héttől</div>';
    const r = Math.round(v);
    return `<div class="chg ${r > 0 ? "up" : r < 0 ? "down" : "flat"}"><ha-icon icon="mdi:${r > 0 ? "arrow-up-bold" : r < 0 ? "arrow-down-bold" : "equal"}"></ha-icon>${r ? `${signed(v)} Ft egy hét alatt` : "nem változott"}</div>`;
  }

  _cars(cars) {
    return `<div class="sec cars"><h4>Teletankolás</h4>${cars.map((c) => `<div class="car"><i style="background:${FUEL[c.uzemanyag][2]}">${FUEL[c.uzemanyag][0]}</i>
      <span class="an">${esc(c.auto)}</span><span class="al">${num(c.tank)} liter</span><b>${c.v ? `${num(c.v)} Ft` : "–"}</b></div>`).join("")}</div>`;
  }

  /* The only price that is announced in advance */
  _nav(data, fuels) {
    const rows = fuels.map((f) => [f, data[`nav_${f}`]]).filter(([, n]) => n && n.v);
    if (!rows.length) return "";
    const n = rows[0][1]; const known = rows.some(([, x]) => x.kovetkezo != null);
    return `<div class="nav ${known ? "known" : ""}"><ha-icon icon="${known ? "mdi:bullhorn-variant" : "mdi:calculator-variant-outline"}"></ha-icon><div>
      <b>${known ? `NAV-ár ${esc(n.kovetkezo_honap)}${n.kovetkezo_honap.endsWith("ber") ? "től" : "tól"}` : `NAV-ár, ${esc(n.honap)}`}</b>
      <div class="nr">${rows.map(([f, x]) => `<span>${FUEL[f][0]} <b>${num(known && x.kovetkezo != null ? x.kovetkezo : x.v)}</b>${known && x.valtozas != null ? `<em class="${x.valtozas > 0 ? "up" : x.valtozas < 0 ? "down" : ""}">${signed(x.valtozas)}</em>` : ""}</span>`).join("")}</div>
      ${known ? "" : `<small>A ${esc(n.kovetkezo_honap)}i ár a hónap vége felé jelenik meg.</small>`}</div></div>`;
  }

  _countries(cur) {
    const c = cur.orszagok; const lo = Math.min(...c.map((i) => i.ar)), hi = Math.max(...c.map((i) => i.ar)); const span = Math.max(hi - lo, 40);
    return `<div class="sec"><h4>Hol olcsóbb?</h4>${c.map((i) => `<div class="c ${i.itthon ? "home" : ""}"><span class="cn">${esc(i.orszag)}</span>
      <span class="bar"><i style="width:${25 + (i.ar - lo) / span * 75}%"></i></span><span class="cp">${num(i.ar)}</span>
      <span class="cd ${i.kulonbseg < -0.5 ? "down" : i.kulonbseg > 0.5 ? "up" : ""}">${i.itthon ? "" : signed(i.kulonbseg)}</span></div>`).join("")}</div>`;
  }

  _chart(nav) {
    const p = nav.elozmeny, W = 440, H = 104; const v = p.map((x) => x[1]); const lo = Math.min(...v), hi = Math.max(...v), span = Math.max(hi - lo, 20);
    const x = (i) => 14 + i / (p.length - 1) * (W - 28), y = (a) => 24 + (hi - a) / span * (H - 56);
    const line = p.map((a, i) => `${x(i).toFixed(1)} ${y(a[1]).toFixed(1)}`).join("L");
    const now = new Date(); const key = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
    const mark = new Set([v.indexOf(lo), v.indexOf(hi), p.length - 1]);
    return `<div class="sec"><h4>NAV-ár havonta, ${FUEL[this._sel][1]}</h4><svg viewBox="0 0 ${W} ${H}" class="chart"><path d="M${line}L${x(p.length - 1)} ${H - 18}L${x(0)} ${H - 18}Z" fill="var(--f)" opacity=".16"/>
      <path d="M${line}" fill="none" stroke="var(--f)" stroke-width="2.5" stroke-linejoin="round"/>
      ${p.map((a, i) => `<circle cx="${x(i)}" cy="${y(a[1])}" r="${a[0] === key ? 5 : 3}" fill="${a[0] > key ? "var(--card-background-color)" : "var(--f)"}" stroke="var(--f)" stroke-width="2"/>${mark.has(i) ? `<text x="${x(i)}" y="${y(a[1]) - 9}" class="val">${num(a[1])}</text>` : ""}${(p.length - 1 - i) % 2 === 0 ? `<text x="${x(i)}" y="${H - 3}">${MON[Number(a[0].slice(5)) - 1]}</text>` : ""}`).join("")}</svg></div>`;
  }
}

const ICON = `<svg viewBox="0 0 24 24" width="17"><path fill="currentColor" d="M18 10a1 1 0 1 1 1-1 1 1 0 0 1-1 1m-6 0H6V5h6m7.8 2.2-3.7-3.7L15 4.6l2.1 2.1A2.5 2.5 0 0 0 18 11.5a2.5 2.5 0 0 0 1-.2v7.2a1 1 0 0 1-2 0V14a2 2 0 0 0-2-2h-1V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v16h10v-7.5h1.5v5a2.5 2.5 0 0 0 5 0V9a2.5 2.5 0 0 0-.7-1.8z"/></svg>`;

const CSS = `
ha-card{overflow:hidden}
.none{padding:20px;color:var(--secondary-text-color)}
.hero{position:relative;display:flex;gap:20px;padding:18px;color:#fff;background:linear-gradient(160deg,#141a33,#26304f 60%,#3b3357)}
.glow{position:absolute;inset:0;background:radial-gradient(circle at 24% 45%,color-mix(in srgb,var(--f) 38%,transparent),transparent 55%);pointer-events:none}
.totem{position:relative;flex:none;width:178px;border-radius:12px;background:#0b0e18;box-shadow:0 0 0 3px #e9ecf3,0 8px 22px rgba(0,0,0,.5);overflow:hidden}
.cap{display:flex;align-items:center;justify-content:space-between;padding:6px 12px;background:var(--f);font-weight:700;font-size:13px}
.p{all:unset;box-sizing:border-box;width:100%;display:flex;align-items:center;justify-content:space-between;padding:9px 12px;cursor:pointer;border-top:1px solid #1e2438;opacity:.75}
.p.sel{background:#171c2e;opacity:1}
.p i{font-style:normal;font-weight:800;font-size:14px;min-width:38px;text-align:center;border-radius:6px;padding:4px 0;background:var(--c)}
.led{height:36px;width:auto}.led path{fill:#1b2135}.led .on{fill:#ffb41f;filter:drop-shadow(0 0 2px rgba(255,170,20,.75))}
.info{position:relative;min-width:0;flex:1}.t{font-size:13px;opacity:.8}.n{font-size:21px;font-weight:700;line-height:1.2}
.chg{display:flex;align-items:center;gap:4px;font-size:13.5px;font-weight:600;margin-top:5px;--mdc-icon-size:17px}
.hero .up{color:#ff8a7a}.hero .down{color:#6fe39a}.hero .flat{color:#c4cbe0;font-weight:400}
.tank{margin-top:12px}.tank b{display:block;font-size:20px}.tank span,.date{font-size:12px;opacity:.8}.date{margin-top:6px}
.nav{display:flex;gap:12px;align-items:flex-start;padding:12px 16px;border-bottom:1px solid var(--divider-color);color:var(--primary-text-color)}
.nav>ha-icon{color:var(--f);margin-top:2px}.nav.known{background:color-mix(in srgb,var(--f) 13%,transparent)}
.nr{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:14px;margin-top:2px}.nr em{font-style:normal;font-weight:700;margin-left:4px;font-size:13px}
.nav small{color:var(--secondary-text-color);font-size:12px}
.up{color:#e0523f}.down{color:#25a35a}
.sec{padding:12px 16px 4px}h4{margin:0 0 6px;font-size:13px;font-weight:600;color:var(--secondary-text-color)}
.c{display:flex;align-items:center;gap:10px;font-size:13.5px;padding:3px 0;color:var(--primary-text-color)}
.cars{padding-bottom:10px;border-bottom:1px solid var(--divider-color)}
.car{display:flex;align-items:center;gap:10px;font-size:14px;padding:4px 0;color:var(--primary-text-color)}
.car i{font-style:normal;font-weight:800;font-size:12px;min-width:34px;text-align:center;border-radius:6px;padding:3px 0;color:#fff}
.an{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.al{color:var(--secondary-text-color);font-size:12.5px}.car b{min-width:76px;text-align:right}
.cn{width:102px;flex:none;overflow:hidden;text-overflow:ellipsis}.bar{flex:1}.bar i{display:block;height:9px;border-radius:5px;background:var(--secondary-text-color);opacity:.4}
.home{font-weight:700}.home .bar i{background:var(--f);opacity:1}.cp{width:34px;text-align:right}.cd{width:38px;text-align:right;font-weight:600}
.chart{width:100%;display:block}.chart text{font-size:10.5px;text-anchor:middle;fill:var(--secondary-text-color)}.chart .val{font-weight:700;font-size:12px;fill:var(--primary-text-color)}
.src{padding:6px 16px 10px;font-size:10.5px;color:var(--secondary-text-color);opacity:.8}
`;

// Home Assistant swaps the element registry while it starts, so register once more afterwards.
const register = () => { if (!customElements.get("uzemanyagar-card")) customElements.define("uzemanyagar-card", class extends UzemanyagarCard {}); };
register();
customElements.whenDefined("home-assistant").then(register);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "uzemanyagar-card")) {
  window.customCards.push({ type: "uzemanyagar-card", name: "Üzemanyagár", description: "Benzin, gázolaj és LPG ára, a NAV-ár változása és a szomszédos országok.", preview: true });
}
