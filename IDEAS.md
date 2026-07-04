# atlas-vitae — ideer og todo

## Innboks
- **ENB: gjennomgå alle features i atlaset — noen feil/mangler** (2026-07-04,
  ENB selv). Kjente punkter:
  - P16 Eiker–Langerud–Hasle lagt til med `needs_review: true` — rolle,
    arbeidsgiver og periode er UBEKREFTET (antatt Multiconsult/Geotekniker/
    2026–). Bekreft eller korriger i `Karriere/lag_geojson.py` (kilden).
  - P02 Øvre Vinstra: fikk lenke til Statnett-nyhet (Innlandet-oppgradering);
    NVE-konsesjonssaken bør søkes opp manuelt i NVE-databasen (🖥️ PC) og
    erstatte/supplere lenken.
  - Ellers: ukjente feil/mangler ENB har observert — gå gjennom punkt for
    punkt (koordinater, perioder, roller, beskrivelser).

### Koordinat-QA 2026-07-04 (systematisk sweep, INGENTING flyttet ennå)
Metode: alle 28 punkter reverse-geokodet (Nominatim) + målrettede
fasit-oppslag med avstandsmåling. Kilde å rette i: `Karriere/lag_geojson.py`
(P/A/U-punkter) og `scripts/build_atlas.py` (F01/B01/A07).

| Id | Funn | Avvik |
|---|---|---|
| **P06 Tangenvika jernbanebru** | Punktet ligger i Ringsaker (feil side av Mjøsa); Tangenvika er ved Espa, Stange (11.2648, 60.5844) | **34 km** |
| **P11 Krødsherad samfunnshus** | Punktet ligger i Modum kommune; Krøderen (9.6397, 60.2543) / Noresund (9.6241, 60.1799) | **19–21 km** |
| **P03 Nore trafostasjon** | Plassert på tettstedet Nore; stasjonen ligger ved Rødberg (8.9475, 60.2672) — bekreftet av ENB | **12 km** |
| **B01 Bosted** | Skal være Leirfivelveien 23 (10.5279, 59.9083, Blommenholm); punktet ligger ved Vøyenenga. NB: heatmap-klippesonen (400 m) følger dette punktet | **2,2 km** |
| P07 Refstad flerbrukshall | Punktet lander på Grünerløkka; Refstad er (10.8017, 59.9385) | 1,0 km |
| F01 Lommedalen skisenter | Reverse sier Bærums Verk; Lommedalen sentrum 1,6 km unna. Avklar hva punktet skal peke på | 1,6 km |
| P02 Øvre Vinstra trafo | 9 km nord for Vinstra sentrum, 3,7 km fra Kvam — stasjonen ligger trolig ved Kvam, så punktet KAN være riktig, men `sted: "Vinstra"` er misvisende. Verifiser mot konsesjonskart 🖥️ | verifiser |
| U03 Dønski vgs | Reverse sier Sandvika — sjekk mot faktisk skoleadresse | ~1 km? |

**Systematisk mønster (samme feilklasse som everymap-venues):**
1. *Navne-geokoding:* punkt satt på stedsNAVNET, ikke anlegget (P03 «Nore»,
   P11 «Krødsherad», trolig P06).
2. *Håndplasserte runde koordinater* (2–3 desimaler: P06 11.08/60.88,
   P11 9.95/60.15, B01, A05) korrelerer med feilene — lav presisjon =
   høy mistanke.
3. *Kommune-mismatch* fanger de groveste: reverse-kommune ≠ sted-kommune
   (P06→Ringsaker, P11→Modum). Kandidat for automatisk `qa_atlas.py` etter
   mønster fra `qa_venues.py` (fasit + regresjonstest).

### Årsak funnet (2026-07-04): ENBs geojson.io-originaler ble ALDRI brukt
`data/locations.geojson` (77 features: 49 punkter, 24 polygoner, 4 linjer,
64 av dem uten navn/properties) er ENBs håndplasserte geojson.io-data — og
de er RIKTIGE: Tangenvika-linja 0,4 km fra brustedet, Refstad-polygon
0,2 km, Rødberg-punkt 0,7 km, Noresund-polygon treffer. Men Karriere-commit
`5b34e14` (14. mai) heter «Lag GeoJSON fra CV» — koordinatene i
`lag_geojson.py` ble avledet fra STEDSNAVN i CV-dokumentet, ikke hentet fra
locations.geojson. Alt er WGS84 — ingen CRS-feil; originalfilen er urørt.

**Riktig fiks:** ikke flikk på enkeltpunkter — koble `locations.geojson`
inn som koordinat-fasit: ENB navngir features (eller matcher dem mot
P/A/U-id-er), så overstyrer originalkoordinatene navne-genererte punkter i
`lag_geojson.py`. (Samme MANUAL-fasit-mønster som everymap fix_geocoding.)
- NB: original-polygon nær Perslåa/Skåbu (idx 27, centroid 9.312, 61.483)
  kan være ENBs egentlige Øvre Vinstra-område → P02 kan være ~28 km feil,
  ikke riktig-ved-Kvam som antatt. ENB avklarer.
- 13 navngitte punkter i locations.geojson er adresse-søk (Jar/Stabekk/
  Oslo/Asker) — trolig boligjakt, ikke karrieredata; holdes utenfor.
- Push til GitHub Pages HOLDES til ENB har gjennomgått features (P16
  needs_review + generell QA). Lokale commits er trygge.

## Backlog
- Ski-data fra everymap-pipeline injectes i ATLAS_DATA (fra CLAUDE.md).
