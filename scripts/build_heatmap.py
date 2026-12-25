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
innenfor sonene i scripts/heatmap_config.json (gitignored). Sonenes sentrum er
forskjøvet fra stedene de skjermer, slik at hullet ikke peker på hvor du bor.

Output: GeoJSON FeatureCollection av Point, hvert med property "n" = antall
ganger du har vært i den rutenett-cellen (vekt for heatmap-tettheten).

Kjør fra hvor som helst:  python3 atlas-vitae/scripts/build_heatmap.py
"""

import gzip
import json
import re
import math
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUT_DIR = HERE / "../strava_export"
ATLAS_PATH = HERE / "../data/atlas.json"
CONFIG_PATH = HERE / "heatmap_config.json"        # valgfri, gitignored
CACHE_PATH = INPUT_DIR / ".tracks_cache.json.gz"  # parse-cache (gitignored)
OUT_PATH = HERE / "../data/heatmap.json"

# ── Parametre ───────────────────────────────────────────────────────────────
# 60 m hele verden: ~126k punkter, ~2,4 MB. FIT-parsing er treg (~12 min for
# ~1000 aktiviteter), så vi cacher de parsede sporene i .tracks_cache.json.gz —
# endrer du GRID_M/soner senere, bygges output på sekunder fra cachen.
CLIP_RADIUS_M = 900      # standardradius for klippesoner (meter)
MIN_MARGIN_M = 400       # skjermet punkt skal ligge minst så langt inne i sonen
MIN_OFFSET_M = 200       # ... og minst så langt fra sonens sentrum
GRID_M = 60              # rutenett-cellestørrelse (meter) — bestemmer oppløsning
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


# ── Modus: grupper råsport → visningskategori ────────────────────────────────
MODI = ["løping", "landevei", "terrengsykling", "ski", "annet"]

def til_modus(sport, sub=None):
    s = str(sport or "").lower()
    u = str(sub or "").lower()
    if "run" in s or s == "9":
        return "løping"
    if "cycl" in s or "bik" in s or "ride" in s or s == "1":
        return "terrengsykling" if ("mountain" in u or "mtb" in u or "mountain" in s) else "landevei"
    if "ski" in s or "snowboard" in s:
        return "ski"
    return "annet"


def sport_fra_tekst(raw):
    """GPX: <type>…</type> i trk; TCX: Sport="…"-attributt."""
    if isinstance(raw, bytes):
        raw = raw[:4000].decode("utf-8", "replace")
    else:
        raw = raw[:4000]
    m = re.search(r"<type>([^<]+)</type>", raw) or re.search(r'Sport="([^"]+)"', raw)
    return m.group(1).strip() if m else None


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
    sport = sub = None
    for ses in fit.get_messages("session"):
        sport = ses.get_value("sport") or sport
        sub = ses.get_value("sub_sport") or sub
    parse_fit.siste_sport = (sport, sub)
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
                raw = read_bytes_maybe_gz(p)
                modus = til_modus(sport_fra_tekst(raw))
                tracks += [{"m": modus, "pts": t} for t in parse_gpx(raw)]
                counts["gpx"] += 1
            elif name.endswith(".tcx") or name.endswith(".tcx.gz"):
                raw = read_bytes_maybe_gz(p)
                modus = til_modus(sport_fra_tekst(raw))
                tracks += [{"m": modus, "pts": t} for t in parse_tcx(raw)]
                counts["tcx"] += 1
            elif name.endswith(".fit") or name.endswith(".fit.gz"):
                res = parse_fit(p)
                if res is None:
                    fit_missing = True
                    counts["fit_skipped"] += 1
                else:
                    modus = til_modus(*getattr(parse_fit, "siste_sport", (None, None)))
                    tracks += [{"m": modus, "pts": t} for t in res]
                    counts["fit"] += 1
        except Exception as e:
            print(f"  ⚠ klarte ikke lese {p.name}: {e}", file=sys.stderr)
            counts["errors"] += 1

    return tracks, counts, fit_missing


# ── Personvern: hent klippesoner ─────────────────────────────────────────────
def load_clip_zones():
    """Klippesoner fra den lokale configen. Stopper hvis noe er udekket.

    Bostedet i data/atlas.json er bevisst omtrentlig og brukes IKKE her. Sonens
    sentrum skal være forskjøvet fra det skjermede punktet: er hullet i kartet
    sentrert på huset, viser hullet hvor huset ligger.
    """
    if not CONFIG_PATH.exists():
        sys.exit(f"STOPP: {CONFIG_PATH.name} mangler — uten den vises spor helt hjem.")
    cfg = json.loads(CONFIG_PATH.read_text())
    zones = [(z["lon"], z["lat"], z.get("radius_m", CLIP_RADIUS_M))
             for z in cfg.get("clip_zones", [])]
    punkt = cfg.get("skjermede_punkt", [])
    if not punkt:
        sys.exit("STOPP: ingen skjermede_punkt i configen.")
    for i, p in enumerate(punkt, 1):
        avst = [(meters_between(p["lon"], p["lat"], lo, la), r) for lo, la, r in zones]
        if not any(d <= r - MIN_MARGIN_M for d, r in avst):
            sys.exit(f"STOPP: skjermet punkt {i} ligger ikke minst {MIN_MARGIN_M} m inne i en sone.")
        if any(d < MIN_OFFSET_M for d, r in avst):
            sys.exit(f"STOPP: sone sentrert på skjermet punkt {i} — hullet avslører stedet.")
    return zones


def in_clip_zone(lon, lat, zones):
    for zlon, zlat, r in zones:
        if meters_between(lon, lat, zlon, zlat) <= r:
            return True
    return False


# ── Rutenett-binning med interpolering langs sporet ──────────────────────────
def bin_tracks(tracks, zones):
    grid = defaultdict(int)   # nøkkel: (modus, rad, kol)
    clipped = 0
    for spor in tracks:
        modus, pts = spor["m"], spor["pts"]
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
                        grid[(modus,) + _cell_key(ilon, ilat)] += 1
            else:
                if in_clip_zone(lon, lat, zones):
                    clipped += 1
                else:
                    grid[(modus,) + _cell_key(lon, lat)] += 1
            prev = (lon, lat)
    return grid, clipped


# Rutenett: snapp breddegrad FØRST, beregn så dlon fra den snappede raden, så
# alle punkter i samme rad deler samme lengdegrad-rutenett (ellers forskyves
# kolonnegrensene per punkt og samme celle splittes i mange nøkler). Nøkkel =
# heltalls (rad, kolonne) — ingen flyttalls-avrundingsfeil.
def _cell_key(lon, lat):
    dlat = GRID_M / M_PER_DEG_LAT
    row = round(lat / dlat)
    dlon = GRID_M / m_per_deg_lon(row * dlat)
    col = round(lon / dlon)
    return (row, col)


def _cell_center(row, col):
    dlat = GRID_M / M_PER_DEG_LAT
    clat = row * dlat
    dlon = GRID_M / m_per_deg_lon(clat)
    return col * dlon, clat


# ── Parse-cache: FIT-parsing er treg, så vi mellomlagrer de parsede sporene ───
def cache_is_fresh():
    """Cachen er gyldig hvis den finnes og er nyere enn alle aktivitetsfiler."""
    if not CACHE_PATH.exists():
        return False
    cache_mtime = CACHE_PATH.stat().st_mtime
    for p in INPUT_DIR.rglob("*"):
        if p.is_file() and p != CACHE_PATH and p.stat().st_mtime > cache_mtime:
            return False
    return True


def load_or_parse_tracks():
    if cache_is_fresh():
        print(f"Laster parse-cache {CACHE_PATH.name} (slipper FIT-parsing) …")
        with gzip.open(CACHE_PATH, "rt") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data.get("v") == 2:
            tracks = data["tracks"]
            print(f"  {len(tracks)} spor fra cache (v2, med modus)")
            return tracks
        print("  cache er v1 (uten modus) — re-parser alle filer …")

    print(f"Leser spor fra {INPUT_DIR.resolve()} (bygger cache) …")
    tracks, counts, fit_missing = load_tracks(INPUT_DIR)
    n_pts = sum(len(t["pts"]) for t in tracks)
    print(f"  {len(tracks)} spor, {n_pts} rå GPS-punkter ({dict(counts)})")
    if fit_missing:
        print("  ⚠ Noen .fit-filer ble hoppet over (pip install fitparse "
              "for å ta dem med).")
    # Skriv cache (koordinater rundet til 5 desimaler ≈ 1 m for å spare plass).
    rounded = [{"m": t["m"], "pts": [[round(lo, 5), round(la, 5)] for lo, la in t["pts"]]}
               for t in tracks]
    with gzip.open(CACHE_PATH, "wt") as fh:
        json.dump({"v": 2, "tracks": rounded}, fh, separators=(",", ":"))
    print(f"  cache skrevet: {CACHE_PATH.name} "
          f"({CACHE_PATH.stat().st_size / 1048576:.0f} MB)")
    return tracks


def build():
    if not INPUT_DIR.exists() or not any(INPUT_DIR.rglob("*")):
        print(f"Ingen filer i {INPUT_DIR.resolve()}")
        print("→ Last ned Strava-arkivet ditt og pakk activities/ inn hit.")
        sys.exit(1)

    tracks = load_or_parse_tracks()

    zones = load_clip_zones()
    print(f"  {len(zones)} personvernsone(r) fra heatmap_config.json")

    grid, clipped = bin_tracks(tracks, zones)
    print(f"  klippet bort {clipped} punkter nær bosted/soner")
    print(f"  {len(grid)} rutenett-celler (cellestørrelse {GRID_M} m)")

    # Kompakt format: [lon, lat, n] med 4 desimaler. Kartet bygger GeoJSON i
    # nettleseren — ~4× mindre fil enn fulle Feature-objekter.
    points = []
    for (modus, row, col), n in grid.items():
        clon, clat = _cell_center(row, col)
        points.append([round(clon, 4), round(clat, 4), n, MODI.index(modus)])
    max_n = max((p[2] for p in points), default=0)
    fordeling = {m: sum(1 for p in points if p[3] == i) for i, m in enumerate(MODI)}
    print(f"  modusfordeling (celler): {fordeling}")
    out = {"grid_m": GRID_M, "max_n": max_n, "modes": MODI, "points": points}

    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")))
    kb = OUT_PATH.stat().st_size / 1024
    print(f"✓ Skrev {OUT_PATH.resolve()} "
          f"({kb / 1024:.1f} MB, {len(points)} punkter, max_n={max_n})")


if __name__ == "__main__":
    build()
