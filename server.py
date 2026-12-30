"""Weerpaneel voor de iPad: geeft de pagina, de weerdata (/api/weer) en of er een lamp brandt (/api/lampen).
Leest alleen, schrijft niets.

Gemeten waarden komen uit InfluxDB op de Pi, de verwachting van Open-Meteo (gratis, zonder sleutel).
Alleen standaard-Python. Omgevingsvariabelen (anders uit ENV_FILE, standaard ../monitoring/.env):
    INFLUXDB_URL, INFLUXDB_TOKEN, INFLUXDB_ORG, INFLUXDB_BUCKET, BIND, PORT
"""

import csv
import io
import json
import logging
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAT, LON = 52.0067, 4.3556      # Delft, zoals in monitoring/config.cfg
MAX_AGE = 15 * 60               # een oudere meting tonen we niet als actueel
MAX_AGE_HA = 2 * 3600           # Home Assistant schrijft alleen bij een verandering
# Lampen die niet meetellen voor het zwarte scherm: buiten, op een bewegingssensor (trapkast),
# of (tijdelijk) zonder stroom, dan klopt de stand niet
LAMPEN_NEGEREN = {'Buitenlamp voordeur', 'Lamp Trapkast', 'Lamp Piano', 'Lamp Achterdeur'}
log = logging.getLogger('weerpaneel')


def load_env_file():
    path = Path(os.environ.get('ENV_FILE', HERE.parent / 'monitoring' / '.env'))
    if not path.exists():
        return {}
    pairs = (line.strip().split('=', 1) for line in path.read_text().splitlines()
             if '=' in line and not line.lstrip().startswith('#'))
    return {k.strip(): v.strip().strip('"\'') for k, v in pairs}


ENV_FILE = load_env_file()


def env(*names, default=None):
    for name in names:
        value = os.environ.get(name) or ENV_FILE.get(name)
        if value:
            return value
    if default is None:
        raise RuntimeError(f"Variabele ontbreekt: {' of '.join(names)}")
    return default


def influx_rows(flux):
    request = urllib.request.Request(
        f"{env('INFLUXDB_URL', default='http://192.168.68.131:8086')}/api/v2/query"
        f"?org={env('INFLUXDB_ORG', 'DOCKER_INFLUXDB_INIT_ORG')}",
        data=flux.encode(),
        headers={'Authorization': f"Token {env('INFLUXDB_TOKEN', 'DOCKER_INFLUXDB_INIT_ADMIN_TOKEN')}",
                 'Content-Type': 'application/vnd.flux', 'Accept': 'application/csv'})
    with urllib.request.urlopen(request, timeout=15) as response:
        text = response.read().decode().replace('\r\n', '\n')
    # elke tabelgroep heeft een eigen kopregel, gescheiden door een lege regel
    return [row for block in text.split('\n\n') if block.strip()
            for row in csv.DictReader(io.StringIO(block.strip('\n')))]


def measurements():
    """Laatste waarde per meting, met de verandering over het afgelopen uur (luchtdruk: 3 uur)."""
    bucket = env('INFLUXDB_BUCKET', 'DOCKER_INFLUXDB_INIT_BUCKET')

    def query(start, condition):
        return f'''data = from(bucket: "{bucket}") |> range(start: {start}) |> filter(fn: (r) => {condition})
data |> first() |> yield(name: "first")
data |> last() |> yield(name: "last")'''

    rows = influx_rows(query('-1h', '''
        ((r._measurement == "temperature" or r._measurement == "humidity") and r.location == "Delfgauw")
        or (r._measurement == "buienradar" and r.location == "Delft")
        or (r._measurement == "hue_temperature" and r._field == "temperature")'''))
    rows += influx_rows(query('-3h', 'r._measurement == "pressure" and r.location == "Delfgauw"'))

    first, result = {}, {}
    for row in rows:
        kind = row['_measurement']
        key = {'buienradar': row['_field'], 'hue_temperature': row.get('sensor')}.get(kind, '')
        key = f'{kind}.{key}' if key else kind
        try:
            value = float(row['_value'])
        except ValueError:
            value = row['_value']
        if row['result'] == 'first':
            first[key] = value
            continue
        when = datetime.fromisoformat(row['_time'][:19]).replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - when).total_seconds() <= MAX_AGE:
            result[key] = {'value': value}
    for key, item in result.items():
        if isinstance(item['value'], float) and isinstance(first.get(key), float):
            item['change'] = round(item['value'] - first[key], 2)
    return {**result, **living_room(bucket)}


def living_room(bucket):
    """Woonkamer: HomeWizard Energy Display, via Home Assistant naar InfluxDB (alleen bij verandering)."""
    rows = influx_rows(f'''from(bucket: "{bucket}") |> range(start: -4h)
        |> filter(fn: (r) => (r._measurement == "°C" or r._measurement == "%") and r._field == "value"
            and (r.entity_id == "woonkamer_temperatuur" or r.entity_id == "woonkamer_luchtvochtigheid"))''')
    now, series = datetime.now(timezone.utc), {}
    for row in rows:
        when = datetime.fromisoformat(row['_time'][:19]).replace(tzinfo=timezone.utc)
        series.setdefault(row['entity_id'], []).append(((now - when).total_seconds(), float(row['_value'])))
    result = {}
    for entity, points in series.items():
        points.sort(reverse=True)       # oudste eerst
        age, value = points[-1]
        if age <= MAX_AGE_HA:
            before = [v for a, v in points if a >= 3600]
            result[entity] = {'value': value, 'change': round(value - (before[-1] if before else points[0][1]), 2)}
    return result


def lamps():
    """Brandt er binnen een lamp? None als er geen recente stand is (de monitoring schrijft elke minuut)."""
    bucket = env('INFLUXDB_BUCKET', 'DOCKER_INFLUXDB_INIT_BUCKET')
    rows = influx_rows(f'''from(bucket: "{bucket}") |> range(start: -5m)
        |> filter(fn: (r) => r._measurement == "hue_lights" and r._field == "on") |> last()''')
    states = [float(row['_value']) > 0 for row in rows if row['light'].strip() not in LAMPEN_NEGEREN]
    return any(states) if states else None


def forecast():
    url = (f'https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}'
           '&timezone=Europe%2FAmsterdam&forecast_days=6'
           '&current=temperature_2m,relative_humidity_2m,apparent_temperature,pressure_msl'
           '&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,'
           'precipitation_sum')
    with urllib.request.urlopen(url, timeout=15) as response:
        data = json.load(response)
    daily = data['daily']
    days = [dict(zip(daily, values)) for values in zip(*daily.values())]
    return {'current': data['current'], 'days': days}


class Cached:
    """Bewaart het resultaat; bij een storing blijft de vorige waarde tot max_age staan."""

    def __init__(self, fetch, ttl, max_age):
        self.fetch, self.ttl, self.max_age = fetch, ttl, max_age
        self.value, self.fetched, self.tried = None, 0, 0
        self.lock = threading.Lock()

    def get(self):
        with self.lock:
            now = time.time()
            if now - self.fetched >= self.ttl and now - self.tried >= min(self.ttl, 60):
                self.tried = now
                try:
                    self.value, self.fetched = self.fetch(), now
                except Exception as error:
                    log.warning('%s mislukt: %s', self.fetch.__name__, error)
            return self.value if now - self.fetched <= self.max_age else None


MEASURED = Cached(measurements, ttl=60, max_age=MAX_AGE)
LAMPS = Cached(lamps, ttl=10, max_age=5 * 60)
FORECAST = Cached(forecast, ttl=15 * 60, max_age=6 * 3600)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/':
            self.reply('text/html; charset=utf-8', (HERE / 'index.html').read_bytes())
        elif path == '/api/weer':
            data = {'measured': MEASURED.get(), 'forecast': FORECAST.get()}
            self.reply('application/json', json.dumps(data).encode())
        elif path == '/api/lampen':
            self.reply('application/json', json.dumps({'aan': LAMPS.get()}).encode())
        else:
            self.send_error(404)

    def reply(self, content_type, body):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    address = env('BIND', default='127.0.0.1'), int(env('PORT', default='8770'))
    log.info('Weerpaneel op http://%s:%s', *address)
    ThreadingHTTPServer(address, Handler).serve_forever()
