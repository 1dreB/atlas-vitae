# strava_export/  (gitignored)

Slipp Strava-bulk-eksporten din her, så bygger `scripts/build_heatmap.py`
heatmap-laget av treningssporene.

## Slik henter du dataene

1. Logg inn på strava.com → **Settings → My Account**.
2. Under «Download your account» → **Get Started** → **Request download**.
3. Du får en e-post med en zip (kan ta noen timer).
4. Pakk ut og legg `activities/`-mappa (eller bare filene) her inne.

Filene er `.gpx`, `.tcx` eller `.fit(.gz)`. De fleste Strava-filer er `.fit.gz`
(binært) og krever `fitparse`. Bruk et venv (system-Python mangler ofte pip):

```bash
python3 -m venv .venv
.venv/bin/pip install fitparse
```

## Personvern

- Hele denne mappa er gitignored — rådataene (med hjemmeadressen din) havner
  aldri i git.
- Byggescriptet klipper automatisk bort alle punkter innenfor 400 m av
  bosted-koordinatene i `data/atlas.json`.
- Trenger du å skjule flere steder (f.eks. nåværende jobb), lag
  `scripts/heatmap_config.json` (også gitignored):

  ```json
  {
    "clip_zones": [
      { "lon": 10.7522, "lat": 59.9139, "radius_m": 500 }
    ]
  }
  ```

## Bygg

```bash
.venv/bin/python scripts/build_heatmap.py
```

Skriver `data/heatmap.json` (kompakt `[lon,lat,n]`-format) — det eneste som
committes og lastes av kartet. Første kjøring tar ~12 min (FIT-parsing) og
bygger en cache; senere kjøringer går på sekunder.
