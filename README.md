<p align="center">
  <img src="docs/logo.png" alt="CKW Dynamic Pricing" width="300">
</p>

# CKW Dynamic Pricing for Home Assistant

Integration für dynamische Strompreise von CKW zur ISG Wärmepumpen-Steuerung.

## Installation mit HACS

1. HACS öffnen → Integrationen
2. 3 Punkte → Custom repositories
3. URL eingeben: `https://github.com/trolli-ch/hass-ckw-dynamic-pricing`
4. Kategorie: Integration
5. "Erstellen"
6. Nach "CKW Dynamic Pricing" suchen und installieren
7. Home Assistant neu starten

Nach Installation:
- Einstellungen → Geräte und Dienste
- "+ Neue Integration erstellen"
- "CKW Dynamic Pricing" suchen
- Bestätigen, eine weitere Konfiguration ist nicht nötig

## Entitäten

Alle Entitäten gehören zum Gerät «CKW». Preise in CHF/kWh, Zustände werden jede Viertelstunde neu berechnet (CKW ändert die Preise zurzeit nur stündlich, die Viertelstundenwerte der API werden zu Stunden-Slots zusammengefasst).

**Preise**
- `sensor.ckw_current_price` – aktueller Preis
- `sensor.ckw_next_price` – Preis des nächsten Slots (Attribut `starts_at`)
- `sensor.ckw_price_in_one_hour` – Preis in einer Stunde
- `sensor.ckw_price_rank_today` – Rang des aktuellen Slots heute in % (0 = günstigster, 100 = teuerster)

**Tagesstatistik**
- `sensor.ckw_min_price`, `sensor.ckw_max_price`, `sensor.ckw_avg_price` – heute
- `sensor.ckw_min_price_tomorrow`, `sensor.ckw_max_price_tomorrow`, `sensor.ckw_avg_price_tomorrow` – morgen, sobald CKW die Preise veröffentlicht hat (sonst unbekannt; ab 12 Uhr wird alle 15 Minuten nachgefragt)

**Fenster** (pro Tag über alle Slots des Tages; das Fenster von heute bleibt fest, auch während es läuft)
- `sensor.ckw_cheapest_2h_window`, `sensor.ckw_cheapest_4h_window`, `sensor.ckw_most_expensive_2h_window` – Startzeit des Fensters von heute, Attribute `end` und `avg_price`
- `sensor.ckw_cheapest_2h_window_tomorrow`, `sensor.ckw_cheapest_4h_window_tomorrow`, `sensor.ckw_most_expensive_2h_window_tomorrow` – dasselbe für morgen (unbekannt, bis die Preise von morgen da sind)
- `binary_sensor.ckw_in_cheapest_2h_window`, `..._in_cheapest_4h_window`, `..._in_most_expensive_2h_window` – an, solange die aktuelle Zeit im Fenster von heute liegt

**Einspeisung** (dynamische Abnahmevergütung, ab 1.1.2027)
- `sensor.ckw_feed_in_price` – aktueller Einspeisepreis
- `sensor.ckw_feed_in_min_price`, `sensor.ckw_feed_in_max_price`, `sensor.ckw_feed_in_avg_price` – heute
- `sensor.ckw_feed_in_min_price_tomorrow`, `..._max_price_tomorrow`, `..._avg_price_tomorrow` – morgen (laut CKW ab 17.15 Uhr, fehlen sie danach, wird alle 15 Minuten nachgefragt)
- `sensor.ckw_feed_in_all_prices` – Anzahl Preisslots, alle Slots als Attribut `prices`

Die API liefert CHF/MWh, die Integration rechnet in CHF/kWh um. Der Wert ist der von CKW veröffentlichte Energiepreis, nicht zwingend der Endbetrag der Abrechnung: Herkunftsnachweis (HKN) und nachträgliche Minimalvergütung weist die API nicht separat aus. Fehlt ein Preis, ist der Sensor unbekannt und nicht 0. Ein Ausfall der Einspeise-API beeinflusst die Bezugspreise nicht.

**Sonstiges**
- `sensor.ckw_all_prices` – Anzahl Preisslots, alle Slots als Attribut `prices`

Die Sensoren bleiben verfügbar, solange zwischengespeicherte Preise vorhanden sind, auch wenn ein API-Abruf fehlschlägt. Gibt es für die aktuelle Zeit keinen Preis, ist `sensor.ckw_current_price` unbekannt.

Schwellen und Schaltlogik definierst du in deinen Automationen. Seit 2.0.0b4 gibt es keinen Schwellenwert und keinen Binary Sensor `below_threshold` mehr.
