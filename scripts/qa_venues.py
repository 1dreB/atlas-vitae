"""
QA av venue-koordinater i everymap.db (kilden til atlas-vitae/data/ski.json).

Bakgrunn: venuene ble auto-geokodet fra tvetydige navn ("La Molina" → Lima i
Peru i stedet for Spania). Feltet `venues.country` er tomt og `geocoded=1` betyr
bare "forsøkt", ikke "verifisert". Dette skriptet er den re-kjørbare
kvalitetssikringen: det revers-geokoder hver venues lat/lng OFFLINE til et land
og flagger to ting:

  1. IMPLAUSIBELT LAND  — koordinatet lander utenfor de landene der alpint-renn
     realistisk foregår (fanger kryss-kontinent-bommene).
  2. AVVIK MOT FASIT     — hvis venue_id finnes i EXPECTED (kuratert fasit under),
     og revers-geokodet landkode ikke stemmer. Etter at feil er rettet i DB skal
     en re-kjøring gi 0 avvik → regresjonssjekk.

Bruk:  .venv/bin/python scripts/qa_venues.py
Krever: reverse_geocoder  (.venv/bin/pip install reverse_geocoder)
"""

import json
import os
import sqlite3

import reverse_geocoder as rg

DB_PATH = os.path.join(os.path.dirname(__file__), "../../everymap/db/everymap.db")
SKI_JSON = os.path.join(os.path.dirname(__file__), "../data/ski.json")

# Land der vintersport-/alpint-renn realistisk arrangeres (ISO-3166 alpha-2).
# Vidt satt med vilje: everymap.db inneholder ogå langrenn/OL-arenaer (Sochi RU,
# Beijing CN, PyeongChang KR, Otepää EE, Bansko BG …) som er KORREKT plassert.
PLAUSIBLE = {
    "NO", "SE", "FI", "AT", "IT", "CH", "FR", "DE", "SI", "AD", "AND",
    "ES", "PL", "CZ", "SK", "US", "CA", "RU", "CN", "KR", "JP",
    "EE", "LV", "LT", "BG", "RO", "GE", "KZ", "TR", "IS", "GB",
}

# Fasit for venuer vi har verifisert (venue_id → forventet landkode).
# Alle 16 rettet 2026-07-02 (auto-geokodings-kollisjoner). Gir en eksakt
# regresjonssjekk: en re-kjøring skal gi 0 avvik.
EXPECTED = {
    198: "ES",  # La Molina — Spania (ikke Peru)
    204: "IT",  # Mt. Pora / Monte Pora — Italia (ikke Brasil)
    148: "CA",  # Panorama Mtn Resort — BC, Canada (ikke Brasil)
    160: "CA",  # Panorama, BC — interiør-BC (ikke kyst-BC)
    229: "SE",  # Malung — Sverige (ikke Minnesota)
    236: "NO",  # Aal → Ål, Hallingdal (ikke Aalborg)
    76:  "SE",  # Are → Åre (ikke Baltikum)
    212: "FI",  # Levi — Finland (ikke Latvia)
    180: "NO",  # Kvitfjell, Ringebu (feil punkt i Sør-Norge)
    188: "CH",  # Wengen — Sveits/Lauberhorn (Utfor → ikke Alta Badia)
    200: "CA",  # Mont-Sainte-Anne, Québec (JWSC 2013)
    199: "CA",  # Quebec → Mont-Sainte-Anne (samme mesterskap, ENB-bekreftet)
    223: "AT",  # St. Anton am Arlberg (Super-G)
    225: "AT",  # Westendorf, Tirol
    205: "AT",  # Kirchberg in Tirol
    239: "AT",  # Annaberg-Lungötz, Salzburg (ENB-bekreftet)
}


def ski_json_ids():
    """venue_id-ene som faktisk brukes i atlas-vitae (ENBs alpint-karriere)."""
    try:
        d = json.load(open(SKI_JSON))
        return {int(f["properties"]["id"].split("-")[-1]) for f in d["features"]}
    except Exception:
        return set()


def main():
    in_scope = ski_json_ids()

    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT venue_id, name, lat, lng FROM venues "
        "WHERE lat IS NOT NULL AND lng IS NOT NULL ORDER BY venue_id"
    ).fetchall()
    conn.close()

    coords = [(lat, lng) for (_, _, lat, lng) in rows]
    hits = rg.search(coords)  # offline batch reverse-geocode

    implausible, mismatch = [], []
    for (vid, name, lat, lng), h in zip(rows, hits):
        cc = h["cc"]
        place = f"{h['name']}, {h['admin1']}"
        scope = "★" if vid in in_scope else " "  # ★ = i ski.json → teller for atlas
        if cc not in PLAUSIBLE:
            implausible.append((scope, vid, name, lat, lng, cc, place))
        if vid in EXPECTED and cc != EXPECTED[vid]:
            mismatch.append((vid, name, lat, lng, cc, EXPECTED[vid], place))

    print(f"Sjekket {len(rows)} venuer ({len(in_scope)} i ski.json, merket ★).\n")

    print(f"── IMPLAUSIBELT LAND ({len(implausible)}) "
          "— koordinat utenfor vintersport-land ──")
    for scope, vid, name, lat, lng, cc, place in implausible:
        print(f"  {scope}[{vid:>3}] {name:<24} → {cc}  ({place})  [{lat:.4f}, {lng:.4f}]")

    print(f"\n── AVVIK MOT FASIT ({len(mismatch)}) "
          "— revers-geokodet land ≠ EXPECTED ──")
    for vid, name, lat, lng, cc, exp, place in mismatch:
        print(f"  [{vid:>3}] {name:<24} → {cc} (forventet {exp})  ({place})")
    if not mismatch:
        print("  (ingen — alle fasit-venuer stemmer ✓)")


if __name__ == "__main__":
    main()
