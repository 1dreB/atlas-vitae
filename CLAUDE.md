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

## Datamodell og pipeline (per 2026-07-05)
Kartet rendrer `data/atlas.json` (generert — ALDRI håndrediger):

```
Karriere/lag_geojson.py  ──►  Karriere/karriere_lokasjoner.geojson  ─┐
   (P01–P18, A, U — håndskrevne felt + fasit-koordinater)            ├─► scripts/build_atlas.py ─► data/atlas.json
data/locations_fasit.geojson  (ENB-QA-et geometrifasit, 81 features) ┘
   (omriss-polygoner/-linjer, AFB-/FF-prosjekter genereres herfra)
```

- **Feltendringer** (navn, rolle, periode, beskrivelse): `Karriere/lag_geojson.py`.
- **Geometri/koordinater**: `data/locations_fasit.geojson` er fasit (fra ENBs
  geojson.io-QA 2026-07-05). `build_atlas.py` henter delgeometrier (omriss)
  og de syntetiserte prosjektene (AFB01–…, FF01/FF02, FP01 Båstad) derfra. P-numrene eies av `Karriere/lag_geojson.py`;
  prosjekter som bare finnes i fasiten får eget prefiks (AFB/FF/FP).
- **Lenker/logoer/sektor/kontekst**: tabellene i `scripts/build_atlas.py`.
- Kjør begge script etter endring; commit genererte filer.

## Visninger og symboler
To-lags modell (ENB-beslutning 2026-07-13): et **fast basislag** (`view-base`,
alltid synlig — fødested stjerne, utdanning gradhatt, bosted hus, arbeidsplass
kontor, akademisk scroll [feltarbeid + P15], betongfag betongbil [AFB]) +
**visninger som KUN endrer geoteknikk-prosjektene** (VIEWS i index.html):
**Sektor** (default), **Oppdragstype** (livsløpsrekkefølge grunnus→FoU),
**Arbeidsgiver** (Multiconsult/Cowi). GEO-/BASE-skillet defineres av
`ER_GEO`-uttrykket (prosjekt ∧ ikke betongfag ∧ ikke rolle Student).
Omriss-lag (fill+line) viser prosjektpolygoner/-linjer under symbolene.
Alpint-laget bruker portsymboler per disiplin (ENB-spec, godkjent 2026-07-05):
SL blå staur m/trekantflagg, GS rød port, SG blå port, utfor rød port m/langt
flagg, kombi utforport + blå skråstilt staur.

## Ikoner
Geometriske symboler er inline SVG-path-funksjoner (`SHAPES`); UXWing-ikonene
(betongbil/gradhatt/scroll) er innebygd som `RAW_ICONS` (enkelt-path, farges
via fill). Kildene/mockups ligger i `../skills/map-icons/`.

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
- **Personvern:** repoet er offentlig. Bostedet vises som «Gjettum, Bærum» med
  omtrentlig koordinat og forsvinner fra zoom 11; skriv aldri adresse eller
  nøyaktig koordinat i noen fil her. Treningssporene klippes av soner i
  `scripts/heatmap_config.json` (gitignored), der sentrum er forskjøvet fra
  huset — et hull sentrert på huset avslører det. Scriptet stopper hvis
  configen mangler eller ikke dekker. Merk:
  Strava-bulk-eksport gir originalsporene UTEN privacy-zone-filteret — vi må
  klippe selv.
- Kartet laster `data/heatmap.json` valgfritt; mangler den, skjules knappen.

## Pipeline (fremtidig)
Ski-data kan genereres fra everymap-pipeline og injectes i ATLAS_DATA.
