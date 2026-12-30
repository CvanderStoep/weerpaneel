#!/bin/zsh
# Zet het weerpaneel op de Pi en (her)start alleen die container.
# De .env op de Pi krijgt alleen de InfluxDB-gegevens uit ../monitoring/.env.
set -euo pipefail
PI=pi@192.168.68.131
cd "${0:A:h}"

ssh "$PI" 'mkdir -p ~/weerpaneel'
COPYFILE_DISABLE=1 tar -cf - server.py index.html Dockerfile .dockerignore docker-compose.yml | ssh "$PI" 'tar -xf - -C ~/weerpaneel'
python3 -c '
import server
for new, old in (("TOKEN", "ADMIN_TOKEN"), ("ORG", "ORG"), ("BUCKET", "BUCKET")):
    print(f"INFLUXDB_{new}=" + server.env(f"DOCKER_INFLUXDB_INIT_{old}"))
' | ssh "$PI" 'umask 077; cat > ~/weerpaneel/.env.nieuw && mv ~/weerpaneel/.env.nieuw ~/weerpaneel/.env'
ssh "$PI" 'cd ~/weerpaneel && docker compose up --build -d'
