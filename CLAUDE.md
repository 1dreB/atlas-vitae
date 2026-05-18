# atlas-vitae

Interactive resume map — livshistorie som kart. Lenkes fra LinkedIn-profil.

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

## Pipeline (fremtidig)
Ski-data kan genereres fra everymap-pipeline og injectes i ATLAS_DATA.
