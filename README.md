# Weerpaneel

Weerpaneel voor een liggende iPad. Leest alleen; schrijft niets naar InfluxDB of Home Assistant.

| Gegevens | Bron |
|---|---|
| Temperatuur en luchtvochtigheid woonkamer | HomeWizard Energy Display, via de HomeWizard-cloud en Home Assistant naar InfluxDB (reserve: Hue-sensor 1e verdieping, alleen temperatuur) |
| Buitentemperatuur, luchtvochtigheid, luchtdruk | InfluxDB, OpenWeatherMap Delfgauw (reserve: Open-Meteo) |
| Wind (Bft), regen afgelopen 24 uur | InfluxDB, Buienradar |
| Verwachting, UV, gevoelstemperatuur, zon op/onder | Open-Meteo (gratis, geen sleutel) |
| Lampen aan of uit (voor het zwarte scherm) | InfluxDB, Hue, elke minuut |
| Maanstand, klok | berekend op de iPad |

Kleuren: overdag licht, van zonsondergang tot zonsopkomst vanzelf donker.

Zwart scherm: tussen zonsondergang en zonsopkomst wordt het paneel zwart zodra alle lampen uit zijn, en weer zichtbaar
als er een lamp aangaat (vertraging: ruim een minuut). Aanraken toont het paneel twee minuten. Welke lampen niet meetellen
staat in `LAMPEN_NEGEREN` in `server.py`. Is de stand onbekend, dan blijft het paneel zichtbaar.

Pijlen: verandering in het afgelopen uur (luchtdruk: 3 uur).

## Op de Pi

Draait als container `weerpaneel` op http://192.168.68.131:8770. Na een wijziging: `./deploy.sh` (kopieert de
bestanden en herstart alleen deze container). Stoppen: `docker compose down` in `~/weerpaneel`.

iPad: open het adres in Safari, kies Deel > Zet op beginscherm, en zet Automatisch slot op Nooit.

## Starten op de Mac

    python3 weerpaneel/server.py      # http://localhost:8770

Het InfluxDB-token komt uit `../monitoring/.env` en blijft op de server; de iPad krijgt alleen meetwaarden.
Meldt de server `No route to host`, sta dan "Lokaal netwerk" toe voor Python (Systeeminstellingen > Privacy en beveiliging).
