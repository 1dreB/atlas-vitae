# atlas-vitae

Interactive resume map — livshistorie som kart. Lenkes fra LinkedIn-profil.

## Arbeidsflyt (ENB)
- **Modell:** ENB foretrekker **Fable**-modellen for arbeid i dette repoet
  (2026-07-02). Minn ENB på det ved oppstart av arbeid her — bytt med `/model`.

## Tech stack
- MapLibre GL JS (CDN) — WebGL vector map
- Bakgrunn: `data/kartstil.json` = OpenFreeMap «positron», dempet, med terrengskygge.
  Generert av `scripts/build_kartstil.py` — ingen API-nøkkel
- `index.html` henter `data/*.json`; `scripts/build_bundle.py` gir én fil som virker offline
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
- **Lenker/logoer/sektor/kontekst/kortnavn/fagområde**: tabellene i `scripts/build_atlas.py`.
  Nye P-oppdrag må ha kortnavn (skriptet stopper ellers). `fagomrade` (f.eks. Kystgeoteknikk)
  er eget felt fordi det verken er sektor eller oppdragstype.
- Kjør begge script etter endring; commit genererte filer.

## Visninger og symboler
To-lags modell (ENB-beslutning 2026-07-13): et **fast basislag** (`view-base`,
alltid synlig — fødested stjerne, utdanning gradhatt, bosted hus, arbeidsplass
kontor, akademisk scroll [feltarbeid + P15], betongfag betongbil [AFB]) +
**visninger som KUN endrer fargen på geoteknikk-prosjektene** (VIEWS i index.html):
**Sektor** (default), **Oppdragstype** (livsløpsrekkefølge grunnus→FoU),
**Arbeidsgiver** (Multiconsult/Cowi). I tillegg **Oppdragsgiver** (forslag
27.12.2026, venter på ENB): merker i stedet for farger, se «Logoer». GEO-/BASE-skillet defineres av
`ER_GEO`-uttrykket (prosjekt ∧ ikke betongfag ∧ ikke rolle Student).
Omriss-lag (fill+line) viser prosjektpolygoner/-linjer under symbolene.

**Redesign vedtatt av ENB 25.12.2026** (K-numrene brukes i koden): K1 dempet
bakgrunn, K2 sirkler for prosjektene (foreløpig, «litt kjedelig»), K3 nye
sektorfarger (kontrollert for fargesvaksyn, alle par), K4 betong som prikker, og
biler fra zoom 10 der det er plass, K6 prosjektliste i sidepanelet med kort for
valgt sted. **Ikke vedtatt, står som før:** K5 livsløpsymboler i samme stil,
K7 stiplet omriss.

Alpint-laget bruker portsymboler per disiplin (ENB-spec, godkjent 2026-07-05):
SL blå staur m/trekantflagg, GS rød port, SG blå port, utfor rød port m/langt
flagg, kombi utforport + blå skråstilt staur.

## Ikoner
Geometriske symboler er inline SVG-path-funksjoner (`SHAPES`); UXWing-ikonene
(betongbil/gradhatt/scroll) er innebygd som `RAW_ICONS` (enkelt-path, farges
via fill). Kildene/mockups ligger i `../skills/map-icons/`.

## Logoer (visningen Oppdragsgiver og kortene)
- Virksomheter: logoen gjengis uendret fra virksomhetens egen nettside, bare for å
  vise hvem oppdragsgiveren var (varemerkeloven § 5 c).
- **Kommunevåpen og statlige merker vises ikke uten samtykke** (straffeloven § 165 b);
  de står med initialer. Hvem det gjelder og hva reglene deres sier, står ved
  `INITIALER_PR_OPPDRAGSGIVER` i `scripts/build_atlas.py`. Får ENB samtykke: legg
  offisiell fil i `assets/logos/` og flytt oppdragsgiveren til `LOGO_PR_OPPDRAGSGIVER`.

## GitHub Pages
Repo: `github.com/1dreB/atlas-vitae` (public — kreves for Pages på gratis plan)
Aktiver under: Settings → Pages → Deploy from branch → main → / (root)
URL: `https://1dreB.github.io/atlas-vitae/`

## Heatmap (treningsspor)
Eget på/av-lag («Strava» under Sport og fritid) ved siden av Alpint. Vektet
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
- Kartet henter `data/heatmap.json` først når noen trykker «Strava» (1,7 MB);
  mangler fila, forsvinner knappen.

## Pipeline (fremtidig)
Ski-data kan genereres fra everymap-pipeline og injectes i ATLAS_DATA.
