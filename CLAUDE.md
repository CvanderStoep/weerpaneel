# CLAUDE.md — weerpaneel

Communiceer in het Nederlands. Zie `README.md` voor bronnen, starten en deploy, en `../CLAUDE.md` voor de hele setup.

- Leest alleen; schrijft nooit naar InfluxDB of Home Assistant. Alleen korte queries (Pi).
- Het InfluxDB-token blijft op de server en komt nooit in `index.html` of `/api/weer`.
- Eenvoudig JavaScript houden, zodat ook een oudere iPad het aankan.
- Deploy naar de Pi alleen met akkoord, met `./deploy.sh` (de Pi heeft geen git-clone).
- De repo is openbaar (GitHub `CvanderStoep/weerpaneel`): nooit secrets of persoonlijke gegevens committen.
