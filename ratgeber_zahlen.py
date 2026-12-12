# Rechnet die Zahlen für Ratgeber (PDF) und Mails aus den echten Kursen und schreibt
#   ratgeber/zahlen.json      (für das VERA-Cockpit, das die Brevo-Mails aktualisiert, und den Ratgeber-Build)
#   ratgeber/chart-10000.png  (Kurve „10.000 € vor 20 Jahren“ für die Mail)
# Läuft im Workflow direkt nach kurse_holen.py. Zeitraum rollt mit: immer die letzten 20 Jahre.
#
# Rechenweg (bewusst gleich wie im Rechner/Quiz):
# - Kaufkurs „Anfang Jahr X“ = Jahresschlusskurs X-1 in Euro je Unze.
# - Einmalanlage: 10.000 € Anfang Startjahr, bewertet zum heutigen Kurs.
# - Sparplan: 600 € (12 × 50 €) Anfang jedes Jahres vom Startjahr bis zum Vorjahr (20 Käufe = 12.000 €).
# - Sparbuch: gleiche Einzahlungen mit Sparzins (Bundesbank) verzinst, laufendes Jahr anteilig.
# - Kaufkraft: Sparbuch nominal ÷ aufgelaufene Inflation (VPI) der vollen Jahre.
import datetime, json, os, shutil, subprocess, tempfile
from pathlib import Path

HIER = Path(__file__).parent
AUS = HIER / "ratgeber"
AUS.mkdir(exist_ok=True)

hist = json.load(open(HIER / "historie.json"))
kurse = json.load(open(HIER / "kurse.json"))
try:
    jw = json.load(open(HIER / "jahreswerte.json"))
except Exception:
    jw = {}

stand = datetime.datetime.fromisoformat(kurse["stand"].replace("Z", "+00:00")) if kurse.get("stand") else datetime.datetime.now(datetime.timezone.utc)
HEUTE_JAHR = stand.year
START = HEUTE_JAHR - 20
GOLD_HEUTE, SILBER_HEUTE = kurse["gold"], kurse["silber"]


def gold(j):
    s = str(j)
    if s in hist["gold_eur"]:
        return hist["gold_eur"][s]
    return jw["gold"][s]


def silber(j):
    s = str(j)
    if s in hist["gold_eur"]:
        return hist["gold_eur"][s] * hist["silber_usd"][s] / hist["gold_usd"][s]
    return jw["silber"][s]


def zins(j):
    s = str(j)
    if s in hist["zins"]:
        return hist["zins"][s]
    return hist["zins"][max(hist["zins"], key=int)]


def inflation(j):
    s = str(j)
    if s in hist["inflation"]:
        return hist["inflation"][s]
    return jw.get("inflation", {}).get(s, 2.0)


def einmal(preis, heute):
    return 10000 * heute / preis(START - 1)


def sparplan(preis, heute):
    unzen = sum(600 / preis(j - 1) for j in range(START, HEUTE_JAHR))
    return unzen * heute


def sparbuch():
    stand_ = 0.0
    for j in range(START, HEUTE_JAHR):
        stand_ = (stand_ + 600) * (1 + zins(j) / 100)
    anteil = (stand.timetuple().tm_yday - 1) / 365
    stand_ *= (1 + zins(HEUTE_JAHR) / 100) ** anteil
    teuerung = 1.0
    for j in range(START, HEUTE_JAHR):
        teuerung *= 1 + inflation(j) / 100
    return stand_, stand_ / teuerung, (teuerung - 1) * 100


def runden(x, auf):
    return int(round(x / auf) * auf)


def euro(x):
    return f"{x:,.0f} €".replace(",", ".")


MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
stand_lokal = stand.astimezone(datetime.timezone(datetime.timedelta(hours=1)))
stand_text = f"{stand_lokal.day}. {MONATE[stand_lokal.month - 1]} {stand_lokal.year}"

g1, s1 = einmal(gold, GOLD_HEUTE), einmal(silber, SILBER_HEUTE)
g20, s20 = sparplan(gold, GOLD_HEUTE), sparplan(silber, SILBER_HEUTE)
sb_nom, sb_real, teuerung = sparbuch()

kurve = {"jahre": [START - 1], "gold": [10000.0], "silber": [10000.0]}
for j in range(START, HEUTE_JAHR):
    kurve["jahre"].append(j)
    kurve["gold"].append(10000 * gold(j) / gold(START - 1))
    kurve["silber"].append(10000 * silber(j) / silber(START - 1))
kurve["jahre"].append(HEUTE_JAHR + (stand.timetuple().tm_yday - 1) / 365)
kurve["gold"].append(g1)
kurve["silber"].append(s1)

zahlen = {
    "hinweis": "Automatisch von ratgeber_zahlen.py. Nicht von Hand ändern.",
    "stand": stand.isoformat(),
    "stand_text": stand_text,
    "start_jahr": START,
    "heute_jahr": HEUTE_JAHR,
    "kurs": {
        "gold_anfang": round(gold(START - 1), 2), "gold_heute": GOLD_HEUTE,
        "silber_anfang": round(silber(START - 1), 2), "silber_heute": SILBER_HEUTE,
    },
    "einmal": {
        "gold": runden(g1, 1000), "silber": runden(s1, 1000),
        "gold_prozent": runden((g1 / 10000 - 1) * 100, 10), "silber_prozent": runden((s1 / 10000 - 1) * 100, 10),
        "gold_text": euro(runden(g1, 1000)), "silber_text": euro(runden(s1, 1000)),
    },
    "sparplan": {
        "eingezahlt": 600 * (HEUTE_JAHR - START), "eingezahlt_text": euro(600 * (HEUTE_JAHR - START)),
        "gold": runden(g20, 100), "silber": runden(s20, 100),
        "sparbuch": runden(sb_nom, 1), "sparbuch_real": runden(sb_real, 1),
        "gold_text": euro(runden(g20, 100)), "silber_text": euro(runden(s20, 100)),
        "sparbuch_text": euro(runden(sb_nom, 1)), "sparbuch_real_text": euro(runden(sb_real, 1)),
        "teuerung_prozent": round(teuerung, 1),
    },
    "kurve": {k: [round(v, 3) for v in vs] for k, vs in kurve.items()},
}
json.dump(zahlen, open(AUS / "zahlen.json", "w"), indent=1, ensure_ascii=False)
print("Ratgeber-Zahlen", zahlen["einmal"], zahlen["sparplan"])


# ---------- Kurve als PNG (hell, für die Mail) ----------
def svg_kurve():
    B, H = 1080, 520
    L, R, O, U = 30, 250, 40, 60
    xs = kurve["jahre"]
    ymax = max(max(kurve["gold"]), max(kurve["silber"])) * 1.08
    def X(j): return L + (j - xs[0]) / (xs[-1] - xs[0]) * (B - L - R)
    def Y(v): return O + (1 - v / ymax) * (H - O - U)
    def pfad(werte): return " ".join(f"{'M' if i == 0 else 'L'}{X(j):.1f},{Y(v):.1f}" for i, (j, v) in enumerate(zip(xs, werte)))
    gold_pfad, silber_pfad = pfad(kurve["gold"]), pfad(kurve["silber"])
    flaeche = gold_pfad + f" L{X(xs[-1]):.1f},{Y(0):.1f} L{X(xs[0]):.1f},{Y(0):.1f} Z"
    teile = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{B}" height="{H}" viewBox="0 0 {B} {H}">',
             '<defs><linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#C29D54" stop-opacity=".28"/><stop offset="1" stop-color="#C29D54" stop-opacity="0"/></linearGradient>'
             '<linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#B8913F"/><stop offset=".6" stop-color="#D9B86A"/><stop offset="1" stop-color="#A9843E"/></linearGradient></defs>',
             f'<rect width="{B}" height="{H}" fill="#FBF6EC"/>']
    for v in range(0, int(ymax), 20000):
        teile.append(f'<line x1="{L}" x2="{B - R + 10}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="rgba(138,106,44,.12)" stroke-width="1.5"/>')
    teile += [f'<path d="{flaeche}" fill="url(#f)"/>',
              f'<path d="{silber_pfad}" fill="none" stroke="#9C9A95" stroke-width="4" stroke-linejoin="round"/>',
              f'<path d="{gold_pfad}" fill="none" stroke="url(#g)" stroke-width="6" stroke-linejoin="round"/>']
    for werte, farbe in [(kurve["gold"], "#A9843E"), (kurve["silber"], "#8A8780")]:
        teile.append(f'<circle cx="{X(xs[-1]):.1f}" cy="{Y(werte[-1]):.1f}" r="8" fill="{farbe}" stroke="#FBF6EC" stroke-width="3"/>')
    yg, ys = Y(kurve["gold"][-1]), Y(kurve["silber"][-1])
    if abs(yg - ys) < 70:
        mitte = (yg + ys) / 2
        yg, ys = (mitte - 35, mitte + 35) if kurve["gold"][-1] >= kurve["silber"][-1] else (mitte + 35, mitte - 35)
    tx = X(xs[-1]) + 22
    teile += [f'<text x="{tx}" y="{yg - 6:.1f}" class="k">GOLD HEUTE</text><text x="{tx}" y="{yg + 26:.1f}" class="w g">≈ {zahlen["einmal"]["gold_text"]}</text>',
              f'<text x="{tx}" y="{ys - 6:.1f}" class="k">SILBER HEUTE</text><text x="{tx}" y="{ys + 26:.1f}" class="w s">≈ {zahlen["einmal"]["silber_text"]}</text>',
              f'<circle cx="{X(xs[0]):.1f}" cy="{Y(10000):.1f}" r="7" fill="#191816"/>',
              f'<text x="{L}" y="{H - 22}" class="a">Anfang {START}: 10.000 €</text>',
              f'<text x="{B - R + 10}" y="{H - 22}" class="a" text-anchor="end">Stand {stand_text}</text>',
              '</svg>']
    return "".join(teile)


def png_rendern(svg, ziel):
    chrome = os.environ.get("CHROME") or next((c for c in [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"), shutil.which("chromium")] if c and Path(c).exists()), None)
    if not chrome:
        print("Kein Chrome gefunden, Kurve nicht erneuert.")
        return
    schrift = (HIER / "assets" / "WorkSans.ttf").resolve().as_uri()
    html = f"""<!DOCTYPE html><html><head><style>@font-face{{font-family:W;src:url('{schrift}')}}
html,body{{margin:0;background:#FBF6EC}}text{{font-family:W,sans-serif}}
.k{{font-size:17px;letter-spacing:2.5px;fill:#8A6A2C;font-weight:500}}.w{{font-size:30px;fill:#191816}}.g{{font-weight:600}}.s{{fill:#5d5a54}}
.a{{font-size:18px;fill:rgba(25,24,22,.55)}}</style></head><body>{svg}</body></html>"""
    with tempfile.TemporaryDirectory() as t:
        seite = Path(t) / "kurve.html"
        seite.write_text(html, encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        "--force-device-scale-factor=2", "--window-size=1080,520", "--virtual-time-budget=3000",
                        f"--screenshot={ziel.resolve()}", seite.as_uri()], check=True, capture_output=True)
    print("Kurve geschrieben:", ziel)


try:
    png_rendern(svg_kurve(), AUS / "chart-10000.png")
except Exception as e:
    print("Kurve nicht erneuert:", e)
