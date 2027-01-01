# Weerpaneel

Weerpaneel voor een liggende iPad. Leest alleen; schrijft niets naar InfluxDB of Home Assistant.

| Gegevens | Bron |
|---|---|
| Temperatuur en luchtvochtigheid woonkamer | HomeWizard Energy Display, via de HomeWizard-cloud en Home Assistant naar InfluxDB (reserve: Hue-sensor 1e verdieping, alleen temperatuur) |
| Buitentemperatuur, luchtvochtigheid, luchtdruk | InfluxDB, OpenWeatherMap Delfgauw (reserve: Open-Meteo) |
| Wind (Bft), regen afgelopen 24 uur | InfluxDB, Buienradar |
| Verwachting, UV, gevoelstemperatuur, zon op/onder | Open-Meteo (gratis, geen sleutel) |
| Maanstand, klok | berekend op de iPad |

Kleuren: overdag licht, van zonsondergang tot zonsopkomst vanzelf donker.

Pijlen: verandering in het afgelopen uur (luchtdruk: 3 uur).

## Hoe het technisch werkt

Twee programma's werken samen: `server.py` draait op de Pi en verzamelt de gegevens, `index.html` draait in Safari op de
iPad en tekent het scherm.

```
Display, Hue, weerdiensten
        │  (Home Assistant en realtimemonitoring schrijven)
        ▼
    InfluxDB (Pi) ────┐
                      ├──► server.py (Pi, poort 8770) ◄──► index.html (iPad)
    Open-Meteo ───────┘        verzamelt                     tekent
    (verwachting)
```

### server.py

Een klein Python-programma dat wacht op vragen van de iPad. Het kent twee adressen:

| Adres | Antwoord |
|---|---|
| `/` | de pagina zelf (`index.html`) |
| `/api/weer` | alle meetwaarden en de verwachting, als JSON |

- **Alleen gegevens:** `/api/weer` geeft geen opmaak, maar kale tekst, bijvoorbeeld
  `{"temperature": {"value": 6.4, "change": -0.1}}`. `change` bepaalt de richting van het pijltje.
- **Geheugen:** antwoorden worden even onthouden, zodat de Pi weinig werk heeft: metingen 1 minuut, de verwachting 15 minuten.
- **Te oud is weg:** metingen ouder dan 15 minuten worden weggelaten, die van het display in de woonkamer na 2 uur
  (Home Assistant schrijft alleen bij een verandering).

### index.html

```
<html>
  <head>     info over de pagina, niet zichtbaar
    <meta>, <title>    titel, schermvullend op de iPad
    <style>            CSS: kleuren en letters
  <body>     wat je ziet
    <svg>              het tekenvel
    <script>           JavaScript: het programma
```

- **CSS:** de kleuren, met een dagversie (`html`) en een nachtversie (`html.nacht`), en de wolkkleuren per weertype.
- **SVG:** een tekenvel van 1180 × 820 met de vaste vlakken en lijnen; het schaalt mee met elk schermformaat. De twee lege
  vakken `klok` en `weer` worden door het JavaScript gevuld.
- **JavaScript:** tekent alles zelf, ook de cijfers, weericonen en maan; er zijn geen plaatjes.

| Functie | Wat die doet |
|---|---|
| `seg`, `temp`, `pijl` | cijfers, temperaturen en pijltjes tekenen |
| `icoon`, `maan`, `zonTijd` | weericonen, maan en zonsopkomst/-ondergang tekenen |
| `isNacht` | kiezen tussen dag- en nachtkleuren |
| `tekenKlok` | het vak `klok` vullen, elke seconde |
| `haalOp` | nieuwe gegevens vragen aan `server.py`, elke minuut |
| `tekenWeer` | het vak `weer` vullen, na elke `haalOp`; hier staan alle teksten en posities |

Een tekst wijzigen of verplaatsen doe je dus meestal in `tekenWeer`. In `text(40, 234, 'BINNEN')` zijn de getallen de plek op
het tekenvel: 40 van links, 234 van boven.

### Voorbeeld: de binnentemperatuur

Display → HomeWizard-cloud → Home Assistant → InfluxDB → `server.py` → iPad. Valt één schakel weg (bijvoorbeeld het display
zonder stroom), dan verdwijnt alleen deze waarde en draait de rest door. Na herstel kan het een half uur duren voor de
waarde terug is, want de koppeling in Home Assistant maakt elk half uur opnieuw verbinding.

### Overige bestanden

- `Dockerfile` en `docker-compose.yml`: laten de server op de Pi in een container draaien die vanzelf opstart.
- `deploy.sh`: kopieert een nieuwe versie van de Mac naar de Pi.

Na een wijziging in `index.html` moet je de iPad een keer herladen; na een wijziging in alleen `server.py` niet.

## Op de Pi

Draait als container `weerpaneel` op http://192.168.68.131:8770. Na een wijziging: `./deploy.sh` (kopieert de
bestanden en herstart alleen deze container). Stoppen: `docker compose down` in `~/weerpaneel`.

iPad: open het adres in Safari, kies Deel > Zet op beginscherm, en zet Automatisch slot op Nooit.

## Starten op de Mac

Server starten (stoppen met Ctrl+C):

```bash
cd "/Users/carlo/Developer/Home Automation/weerpaneel"
python3 server.py      # http://localhost:8770
```

De JSON bekijken, in een tweede terminal:

```bash
# alles, netjes ingesprongen
curl -s http://127.0.0.1:8770/api/weer | python3 -m json.tool --no-ensure-ascii

# alleen de eerste dag van de verwachting
curl -s http://127.0.0.1:8770/api/weer | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin)['forecast']['days'][0], indent=2))"
```

`measured` zijn de metingen, `forecast` is de verwachting; `null` betekent dat het ophalen mislukte (zie de eerste terminal).
Zonder lokale server kan het ook via de Pi: http://192.168.68.131:8770/api/weer.

Het InfluxDB-token komt uit `../monitoring/.env` en blijft op de server; de iPad krijgt alleen meetwaarden.
Meldt de server `No route to host`, sta dan "Lokaal netwerk" toe voor Python (Systeeminstellingen > Privacy en beveiliging).
