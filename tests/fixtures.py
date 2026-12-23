"""Files in the format of the sources, with made-up prices."""
import io
import zipfile

HEAD = ["in EUR", "Euro-super 95  (I)", "Gas oil automobile Automotive gas oil Dieselkraftstoff (I)", " Gas oil de chauffage Heating gas oil Heizöl (II)",
        " Fuel oil - Schweres Heizöl (III)", " Fuel oil &gt; 1%", "GPL pour moteur LPG motor fuel"]


def bulletin(day="2027-01-11", hungary=(1500, 1600, None, None, None, 1000), as_number=None):
    rows = [HEAD, [as_number or day] + ["1000 l"] * 6, ["Austria", 1600, 1650, 1500, None, None, None], ["Belgium", 1700, 1800],
            ["Croatia", 1450, 1500, None, None, None, 900], ["Hungary", *hungary], ["Romania", 1400, 1580, None, None, None, 800],
            ["Slovakia", 1510, 1490, None, None, None, 850], ["Slovenia", 1480, 1470], ["Sweden", 1600, 1900], ["CE/EC/EG EUR27_2020 (IV)", 1700, 1800]]
    strings, xml = [], ""
    for r, row in enumerate(rows, 1):
        xml += f'<row r="{r}" spans="1:7">'
        for c, value in zip("ABCDEFG", row):
            if isinstance(value, str):
                strings.append(value)
                xml += f'<c r="{c}{r}" s="1" t="s"><v>{len(strings) - 1}</v></c>'
            elif value is None:
                xml += f'<c r="{c}{r}" s="3"/>'
            else:
                xml += f'<c r="{c}{r}" s="3"><v>{value}</v></c>'
        xml += "</row>"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr("xl/worksheets/sheet1.xml", f"<worksheet><sheetData>{xml}</sheetData></worksheet>")
        book.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t xml:space='preserve'>{s}</t></si>" for s in strings) + "</sst>")
    return out.getvalue()


RATES = """<gesmes:Envelope><Cube><Cube time="2027-01-12"><Cube currency="USD" rate="1.1"/><Cube currency="HUF" rate="410"/></Cube>
<Cube time="2027-01-08"><Cube currency="HUF" rate="400"/></Cube></Cube></gesmes:Envelope>"""

NAV_INDEX = """<a href="/ugyfeliranytu/uzemanyag/2026-ban-alkalmazhato-uzemanyagarak">2026</a>
<a href="/ugyfeliranytu/uzemanyag/2027-ben-alkalmazhato-uzemanyagarak">2027</a><a href="/ugyfeliranytu/uzemanyag/gjnorma">x</a>"""


def _table(head, rows):
    cell = lambda v: f'<td style="x"> <p><strong>{v}</strong></p> </td>'
    return "<html><table class='a'>" + "".join("<tr>" + "".join(map(cell, r)) + "</tr>" for r in [head, *rows]) + "</table></html>"


NAV_2026 = _table(
    ["2026.év", "Ólmozatlan<br>motorbenzin<br>ESZ-95<br>(védett ár)", "Ólmozatlan motorbenzin ESZ-95&nbsp;(piaci árszabás)", "Gázolaj<br>(védett ár)", "Gázolaj (piaci árszabás)", "Keverék", "LPG autógáz", "CNGautógáz"],
    [["december", "-", 610, "-", 640, 700, 380, 890], ["július", 595, 660, 615, 670, 700, 370, 860]],
)


def nav_2027(*months):
    head = ["2027.év", "Ólmozatlan motorbenzin ESZ-95", "Gázolaj", "Keverék", "LPG autógáz", "CNG"]
    return _table(head, [*months, ["december (2026)", 610, 640, 700, 380, 890]])


JANUARY = ["január", 600, 650, 700, 390, 890]
FEBRUARY = ["február", 612, 645, 700, 390, 890]
