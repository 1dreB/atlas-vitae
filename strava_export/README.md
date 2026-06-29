# strava_export/  (gitignored)

Slipp Strava-bulk-eksporten din her, så bygger `scripts/build_heatmap.py`
heatmap-laget av treningssporene.

## Slik henter du dataene

1. Logg inn på strava.com → **Settings → My Account**.
2. Under «Download your account» → **Get Started** → **Request download**.
3. Du får en e-post med en zip (kan ta noen timer).
4. Pakk ut og legg `activities/`-mappa (eller bare filene) her inne.

Filene er `.gpx`, `.tcx` eller `.fit(.gz)`. GPX/TCX leses rett ut; FIT krever
`pip install fitparse`.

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
python3 scripts/build_heatmap.py
```

Skriver `data/heatmap.json` — det eneste som committes og lastes av kartet.
