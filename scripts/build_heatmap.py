"""
Bygg atlas-vitae/data/heatmap.json — et vektet punkt-heatmap av treningsspor.

KILDE: din egen Strava-bulk-eksport (Settings → My Account → Download your
account). Dette er dataportabilitet av DINE EGNE data — ikke Strava-API-et.
API-avtalen (gjeldende 11. nov. 2024) forbyr å vise en brukers aktivitetsdata
til andre (f.eks. i et offentlig heatmap), så API-veien er stengt for et
LinkedIn-lenket CV-kart. Bulk-eksport er ikke omfattet av den avtalen.

Slipp eksportfilene i  atlas-vitae/strava_export/  (gitignored). Arkivet har en
activities/-mappe med .gpx / .tcx / .fit(.gz)-filer — vi finner dem rekursivt.
  - GPX og TCX leses med stdlib (ingen avhengigheter).
  - FIT leses hvis pakken `fitparse` er installert; ellers hoppes de over med
    en advarsel (pip install fitparse).

PERSONVERN (kritisk): alle turer starter hjemmefra. Vi klipper bort alle punkter
innenfor CLIP_RADIUS_M av hver bosted-koordinat i data/atlas.json, samt evt.
ekstra soner i scripts/heatmap_config.json (gitignored). Slik peker ikke kartet
på hvor du bor.

Output: GeoJSON FeatureCollection av Point, hvert med property "n" = antall
ganger du har vært i den rutenett-cellen (vekt for heatmap-tettheten).

Kjør fra hvor som helst:  python3 atlas-vitae/scripts/build_heatmap.py
"""

import gzip
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUT_DIR = HERE / "../strava_export"
ATLAS_PATH = HERE / "../data/atlas.json"
CONFIG_PATH = HERE / "heatmap_config.json"        # valgfri, gitignored
OUT_PATH = HERE / "../data/heatmap.json"

# ── Parametre ───────────────────────────────────────────────────────────────
CLIP_RADIUS_M = 400      # personvern-radius rundt bosted/ekstra soner (meter)
GRID_M = 15              # rutenett-cellestørrelse (meter) — bestemmer oppløsning
STEP_M = GRID_M          # interpoleringssteg langs sporet (meter)
COORD_DECIMALS = 5       # ~1 m presisjon; holder filstørrelsen nede
MAX_SEGMENT_M = 500      # hopp over interpolering over urealistiske GPS-hopp

M_PER_DEG_LAT = 111_320.0   # meter per breddegrad (konstant nok)


def m_per_deg_lon(lat):
    return M_PER_DEG_LAT * math.cos(math.radians(lat))


def meters_between(lon1, lat1, lon2, lat2):
    """Rask ekvirektangulær avstand i meter (godt nok på lokal skala)."""
    latm = (lat2 - lat1) * M_PER_DEG_LAT
    lonm = (lon2 - lon1) * m_per_deg_lon((lat1 + lat2) / 2)
    return math.hypot(lonm, latm)


# ── Parsere: returnerer liste av spor, hvert spor = liste av (lon, lat) ──────
def _strip_ns(tag):
    return tag.rsplit("}", 1)[-1]


def parse_gpx(data):
    tracks = []
    root = ET.fromstring(data)
    pts = []
    for el in root.iter():
        tag = _strip_ns(el.tag)
        if tag == "trkseg":
            if pts:
                tracks.append(pts)
            pts = []
        elif tag == "trkpt":
            lat = el.get("lat")
            lon = el.get("lon")
            if lat and lon:
                pts.append((float(lon), float(lat)))
    if pts:
        tracks.append(pts)
    return tracks


def parse_tcx(data):
    tracks = []
    root = ET.fromstring(data)
    pts = []
    for el in root.iter():
        tag = _strip_ns(el.tag)
        if tag == "Track":
            if pts:
                tracks.append(pts)
            pts = []
        elif tag == "Position":
            lat = lon = None
            for child in el:
                ct = _strip_ns(child.tag)
                if ct == "LatitudeDegrees":
                    lat = child.text
                elif ct == "LongitudeDegrees":
                    lon = child.text
            if lat and lon:
                pts.append((float(lon), float(lat)))
    if pts:
        tracks.append(pts)
    return tracks


def parse_fit(path):
    try:
        from fitparse import FitFile
    except ImportError:
        return None  # signal: FIT-støtte mangler
    pts = []
    raw = path.read_bytes()
    if path.suffix == ".gz" or path.name.endswith(".fit.gz"):
        raw = gzip.decompress(raw)
    fit = FitFile(raw)
    for rec in fit.get_messages("record"):
        lat = rec.get_value("position_lat")
        lon = rec.get_value("position_long")
        if lat is None or lon is None:
            continue
        # FIT lagrer som semicircles: grader = semicircles * (180 / 2^31)
        scale = 180.0 / 2**31
        pts.append((lon * scale, lat * scale))
    return [pts] if pts else []


def read_bytes_maybe_gz(path):
    raw = path.read_bytes()
    if path.name.endswith(".gz"):
        raw = gzip.decompress(raw)
    return raw


def load_tracks(input_dir):
    """Returner (tracks, stats) der tracks = liste av (lon,lat)-lister."""
    tracks = []
    counts = defaultdict(int)
    fit_missing = False

    files = sorted(p for p in input_dir.rglob("*") if p.is_file())
    for p in files:
        name = p.name.lower()
        try:
            if name.endswith(".gpx") or name.endswith(".gpx.gz"):
                tracks += parse_gpx(read_bytes_maybe_gz(p))
                counts["gpx"] += 1
            elif name.endswith(".tcx") or name.endswith(".tcx.gz"):
                tracks += parse_tcx(read_bytes_maybe_gz(p))
                counts["tcx"] += 1
            elif name.endswith(".fit") or name.endswith(".fit.gz"):
                res = parse_fit(p)
                if res is None:
                    fit_missing = True
                    counts["fit_skipped"] += 1
                else:
                    tracks += res
                    counts["fit"] += 1
        except Exception as e:
            print(f"  ⚠ klarte ikke lese {p.name}: {e}", file=sys.stderr)
            counts["errors"] += 1

    return tracks, counts, fit_missing


# ── Personvern: hent klippesoner ─────────────────────────────────────────────
def load_clip_zones():
    zones = []  # (lon, lat, radius_m)
    if ATLAS_PATH.exists():
        atlas = json.loads(ATLAS_PATH.read_text())
        for f in atlas.get("features", []):
            pr = f.get("properties", {})
            if pr.get("kategori") == "bosted" or pr.get("type") == "residence":
                lon, lat = f["geometry"]["coordinates"][:2]
                zones.append((lon, lat, CLIP_RADIUS_M))
    if CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text())
        for z in cfg.get("clip_zones", []):
            zones.append((z["lon"], z["lat"], z.get("radius_m", CLIP_RADIUS_M)))
    return zones


def in_clip_zone(lon, lat, zones):
    for zlon, zlat, r in zones:
        if meters_between(lon, lat, zlon, zlat) <= r:
            return True
    return False


# ── Rutenett-binning med interpolering langs sporet ──────────────────────────
def bin_tracks(tracks, zones):
    grid = defaultdict(int)
    clipped = 0
    for pts in tracks:
        prev = None
        for lon, lat in pts:
            if prev is not None:
                d = meters_between(prev[0], prev[1], lon, lat)
                if 0 < d <= MAX_SEGMENT_M:
                    steps = max(1, int(d / STEP_M))
                    for i in range(1, steps + 1):
                        t = i / steps
                        ilon = prev[0] + (lon - prev[0]) * t
                        ilat = prev[1] + (lat - prev[1]) * t
                        if in_clip_zone(ilon, ilat, zones):
                            clipped += 1
                            continue
                        _add_cell(grid, ilon, ilat)
            else:
                if in_clip_zone(lon, lat, zones):
                    clipped += 1
                else:
                    _add_cell(grid, lon, lat)
            prev = (lon, lat)
    return grid, clipped


def _add_cell(grid, lon, lat):
    # rutenett-celle: meter-rutenett projisert tilbake til grader
    dlat = GRID_M / M_PER_DEG_LAT
    dlon = GRID_M / m_per_deg_lon(lat)
    clat = round(lat / dlat) * dlat
    clon = round(lon / dlon) * dlon
    grid[(round(clon, COORD_DECIMALS), round(clat, COORD_DECIMALS))] += 1


def build():
    if not INPUT_DIR.exists() or not any(INPUT_DIR.rglob("*")):
        print(f"Ingen filer i {INPUT_DIR.resolve()}")
        print("→ Last ned Strava-arkivet ditt og pakk activities/ inn hit.")
        sys.exit(1)

    print(f"Leser spor fra {INPUT_DIR.resolve()} …")
    tracks, counts, fit_missing = load_tracks(INPUT_DIR)
    n_pts = sum(len(t) for t in tracks)
    print(f"  {len(tracks)} spor, {n_pts} rå GPS-punkter "
          f"({dict(counts)})")

    if fit_missing:
        print("  ⚠ Noen .fit-filer ble hoppet over (pip install fitparse "
              "for å ta dem med).")

    zones = load_clip_zones()
    print(f"  {len(zones)} personvernsone(r) (radius {CLIP_RADIUS_M} m) "
          f"fra bosted + heatmap_config.json")

    grid, clipped = bin_tracks(tracks, zones)
    print(f"  klippet bort {clipped} punkter nær bosted/soner")
    print(f"  {len(grid)} rutenett-celler (cellestørrelse {GRID_M} m)")

    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"n": n},
        }
        for (lon, lat), n in grid.items()
    ]
    fc = {"type": "FeatureCollection", "features": features}

    OUT_PATH.write_text(json.dumps(fc, separators=(",", ":")))
    kb = OUT_PATH.stat().st_size / 1024
    print(f"✓ Skrev {OUT_PATH.resolve()} ({kb:.0f} kB, {len(features)} punkter)")


if __name__ == "__main__":
    build()
