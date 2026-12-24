# Üzemanyagár – Home Assistant integráció

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Validate](https://github.com/christophv32/ha-uzemanyagar/actions/workflows/validate.yml/badge.svg)](https://github.com/christophv32/ha-uzemanyagar/actions/workflows/validate.yml)

A **benzin, a gázolaj és az LPG** magyar átlagára a Home Assistantben, a heti változással, a szomszédos országok áraival és a **NAV előre közzétett havi árával**. Hivatalos, nyílt forrásokból, regisztráció nélkül. A kártya vele együtt települ.

<p>
  <img src="images/kartya.png" alt="Ártotem a három üzemanyaggal, országok összehasonlítása, havi grafikon" width="44%">
  <img src="images/valtozas.png" alt="A jövő havi NAV-ár megjelenése után" width="44%">
</p>

*(Balra valódi adatok 2026 decemberéből. Jobbra a januári NAV-ár szemléltetés: így néz ki, amikor megjelenik a következő hónap ára.)*

## Mit mutat?

- **Országos átlagár** literenként, a heti változással, és hogy **mennyibe kerül egy teletankolás** a te tankoddal.
- **Több autó**: mindegyik a saját nevével, üzemanyagával és tankméretével, külön szenzorral.
- **Hol olcsóbb?** Magyarország és a szomszédok ára forintban, országok szabadon választhatók.
- **NAV-ár**: az e havi elszámolási ár, és amint megjelenik, **a jövő havi is, a változással**.
- Havi grafikon az elmúlt egy évről.

## Mit nem tud, és miért?

A „holnaptól drágul” típusú napi bejelentésnek **jelenleg nincs szabadon felhasználható forrása**. A holtankoljak.hu feltételei tiltják az adatai átvételét, ezért ez az integráció nem használja. Ami hivatalosan, előre megjelenik, az a NAV havi ára.

Egyes kutak árát sem mutatja, csak az országos átlagot.

## Telepítés

1. HACS → jobb felső ⋮ → **Egyéni tárolók** (Custom repositories) → `https://github.com/christophv32/ha-uzemanyagar`, típus: **Integration**.
2. Keresd meg az **Üzemanyagár**-t, telepítsd, és indítsd újra a Home Assistantet.
3. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Üzemanyagár**

HACS nélkül: másold a `custom_components/uzemanyagar` mappát a `config/custom_components/` mappába, majd indítsd újra.

<img src="images/beallitas.png" alt="Tankméret és országok beállítása" width="420">

## Több autó

**Beállítások → Eszközök és szolgáltatások → Üzemanyagár → Beállítás** (fogaskerék) → **Autó hozzáadása**. Add meg a nevét, az üzemanyagát és a tankja méretét. Ugyanitt módosíthatod és törölheted is.

Minden autó külön szenzort kap a teletankolás árával. A kártyán egymás alatt látszanak, az egy közös tankmérettel számolt ár helyett. Ha nem veszel fel autót, minden marad a régiben.

## Kártya

Irányítópult → szerkesztés → **Kártya hozzáadása → Üzemanyagár**. Az ártotem soraira koppintva válthatsz a benzin, a gázolaj és az LPG között.

> **Nem látod a kártyát?** Előbb az integrációt kell hozzáadni a **Beállítások → Eszközök és szolgáltatások** alatt, a HACS csak letölti. Utána frissítsd az oldalt, telefonon zárd be és nyisd meg az alkalmazást. A kártya magától bekerül a **Beállítások → Irányítópultok → ⋮ → Erőforrások** közé. Ha az erőforrásaidat YAML-ban vezeted, neked kell felvenned: `/uzemanyagar/uzemanyagar-card.js`, típusa `module`.

```yaml
type: custom:uzemanyagar-card
title: Üzemanyagár
fuel: benzin        # benzin | gazolaj | lpg – ez legyen kiemelve
lpg: true           # LPG is látszódjon
cars: true          # a felvett autók teletankolása
nav: true           # NAV-ár és a jövő havi változás
countries: true     # országok összehasonlítása
chart: true         # havi grafikon
```

## Értesítés árváltozáskor

Új heti átlagárnál és új NAV-árnál `uzemanyagar_valtozas` esemény jön:

```yaml
alias: Üzemanyagár változott
triggers:
  - trigger: event
    event_type: uzemanyagar_valtozas
actions:
  - action: notify.mobile_app_telefonod
    data:
      title: >-
        {% set u = trigger.event.data %}
        {{ '⛽ Megjelent a NAV-ár (' ~ u.honap ~ ')' if u.tipus == 'nav' else '⛽ Heti üzemanyagár' }}
      message: "{{ trigger.event.data.szoveg }}"
mode: queued
```

Az üzenet például: „95-ös benzin +5 Ft, Gázolaj −3 Ft”. Az eseményben: `tipus` (`heti` vagy `nav`), `ervenyes`, `honap`, `arak`, `valtozas`, `szoveg`.

Csak akkor szóljon, ha a benzin legalább 5 forintot változott:

```yaml
conditions:
  - "{{ trigger.event.data.valtozas.benzin | default(0) | abs >= 5 }}"
```

## Entitások

| Entitás | Tartalom |
| --- | --- |
| 95-ös benzin, Gázolaj, LPG | heti országos átlagár (Ft/l), attribútumban a változás, a teletankolás ára és az országok |
| a felvett autók, a saját nevükön | a teletankolás ára (Ft), attribútumban az `uzemanyag`, a `tank` és a `literar` |
| NAV-ár 95-ös benzin, gázolaj, LPG | az e havi elszámolási ár, attribútumban a jövő havi (`kovetkezo`) és a változás |

## Miért tér el a két ár?

- Az **átlagár** az, amit a kutaknál átlagosan fizetni kellett. Az Európai Bizottság hetente közli, a hétfői árakkal, **pár nap késéssel**. Az euróban megadott árat az Európai Központi Bank aznapi árfolyamával számolja át forintra.
- A **NAV-ár** a gépjárművek üzemanyag-elszámolásához használható ár. Egy korábbi napi listaárból készül, ezért havonta egyszer változik, és a kúton látottnál jóval magasabb vagy alacsonyabb is lehet. A következő hónap ára a hónap vége felé jelenik meg.
- Amikor a NAV védett és piaci árat is közöl, az integráció a **piaci** árat mutatja.
- A heti változás a telepítés utáni első új közleménytől látszik.

## Adatforrások

- [Weekly Oil Bulletin](https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en), © Európai Unió, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Az árak forintra átszámítva és kerekítve jelennek meg.
- Európai Központi Bank, euró referencia-árfolyamok
- [NAV, alkalmazható üzemanyagárak](https://nav.gov.hu/ugyfeliranytu/uzemanyag)

Nem hivatalos integráció, egyik intézményhez sem kötődik. Az adatok tájékoztató jellegűek, elszámoláshoz mindig a NAV oldalán ellenőrizd az árat. Az integráció 6 óránként frissít, és semmit nem küld ki rólad.

## Licenc

A kód [MIT](LICENSE) licencű.
