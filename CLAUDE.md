# atlas-vitae

Interactive resume map — livshistorie som kart. Lenkes fra LinkedIn-profil.

## Arbeidsflyt (ENB)
- **Modell:** ENB foretrekker **Fable**-modellen for arbeid i dette repoet
  (2026-07-02). Minn ENB på det ved oppstart av arbeid her — bytt med `/model`.

## Tech stack
- MapLibre GL JS (CDN) — WebGL vector map
- OpenFreeMap tiles (`tiles.openfreemap.org/styles/liberty`) — ingen API-nøkkel
- Single-file `index.html` — all data embedded as JS, no server needed
- Hosted on GitHub Pages: `https://1dreB.github.io/atlas-vitae/`

## Lag (layers)
| Type | Farge | Symbol |
|---|---|---|
| `residence` | oransje | Hus |
| `education` | blå | Åpen bok |
| `work` | grønn | Kontorbygg |
| `ski` | rød | Fjelltopp (≠ everymap's resultat-ikoner) |

## Dataredigering
All livsdata ligger direkte i `index.html` under `const ATLAS_DATA`.
Legg til et nytt punkt ved å kopiere et eksisterende `Feature`-objekt og endre:
- `coordinates: [longitude, latitude]`
- `type`: residence | education | work | ski
- `name`, `period`, `description`, `current` (valgfri bool)

## Ikoner
Hentet fra `../skills/map-icons/icons.js` (ATLAS-gruppen + eget ski-fjelltopp-symbol).
Ski-symbolet her er bevisst ulikt everymap-symbolene (der vises resultatklasser).

## GitHub Pages
Repo: `github.com/1dreB/atlas-vitae` (public — kreves for Pages på gratis plan)
Aktiver under: Settings → Pages → Deploy from branch → main → / (root)
URL: `https://1dreB.github.io/atlas-vitae/`

## Heatmap (treningsspor)
Eget på/av-lag (`🔥 Treningsspor`, oransje) ved siden av ski-toggle. Vektet
punkt-heatmap (MapLibre `type: 'heatmap'`) bygget av egen Strava-bulk-eksport.

- **Kilde:** Strava bulk-eksport (Settings → My Account → Download). IKKE API-et:
  Strava-API-avtalen (11. nov. 2024) forbyr å vise en brukers data til andre i et
  offentlig heatmap. Bulk-eksport av egne data er ikke omfattet.
- **Bygg:** `.venv/bin/python scripts/build_heatmap.py` leser `strava_export/`
  (gitignored) → `data/heatmap.json`. GPX/TCX via stdlib; FIT (de fleste Strava-
  filer) krever `fitparse` → eget venv: `python3 -m venv .venv && .venv/bin/pip
  install fitparse`.
- **Parse-cache:** FIT-parsing tar ~12 min for ~1000 aktiviteter. Scriptet cacher
  parsede spor i `strava_export/.tracks_cache.json.gz` (gitignored) — endrer du
  `GRID_M` eller soner, bygges output på sekunder. Cachen forkastes automatisk når
  nye aktivitetsfiler legges til.
- **Format:** kompakt `{grid_m, max_n, points:[[lon,lat,n],…]}` (~4× mindre enn
  GeoJSON); kartet bygger FeatureCollection i nettleseren. 60 m rutenett, hele
  verden ≈ 126k punkter / 2,4 MB (~0,6 MB gzip over nett).
- **Personvern:** scriptet klipper bort alle punkter innenfor 400 m av bosted i
  `atlas.json` + soner i `scripts/heatmap_config.json` (gitignored). Merk:
  Strava-bulk-eksport gir originalsporene UTEN privacy-zone-filteret — vi må
  klippe selv.
- Kartet laster `data/heatmap.json` valgfritt; mangler den, skjules knappen.

## Pipeline (fremtidig)
Ski-data kan genereres fra everymap-pipeline og injectes i ATLAS_DATA.
