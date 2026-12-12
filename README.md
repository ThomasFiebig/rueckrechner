# Goldrechner – Was wäre mein Gold und Silber heute wert?

Öffentliche Version unter https://rechner.fiebig-edelmetallfachberater.com

`index.html` wird aus dem Projektordner mit `online_bauen.py` erzeugt. `kurse.json` aktualisiert die GitHub Action zweimal täglich (goldprice.dev).

## Ratgeber- und Mail-Zahlen

`ratgeber_zahlen.py` läuft im Workflow nach `kurse_holen.py` und schreibt `ratgeber/zahlen.json` und `ratgeber/chart-10000.png` (10.000 € vor 20 Jahren in Gold/Silber, Sparplan 50 €/Monat, Sparbuch). Quelle der historischen Werte ist `historie.json` (Kopie der Tabellen aus `index.html`; bei Änderungen dort mitpflegen). Das Website-Repo baut daraus täglich den Ratgeber (PDF) und die Brevo-Mails.
