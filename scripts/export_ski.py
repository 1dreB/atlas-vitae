"""
Export Endre Bjertness's alpine racing career from everymap.db to ski.json
for the Atlas Vitae map.

One GeoJSON point per geocoded venue, with aggregated race metadata.

Usage:
  python3 scripts/export_ski.py
"""

import json
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "../../everymap/db/everymap.db")
OUT_PATH = os.path.join(os.path.dirname(__file__), "../data/ski.json")
ATLAS_URL = "https://1dreb.github.io/atlas-vitae/"

ATHLETE_NAME = "Endre BJERTNESS"

DISC_LABELS = {
    "Slalom": "Slalåm",
    "Giant Slalom": "Storslalåm",
    "Downhill": "Utfor",
    "Super G": "Super-G",
    "Super Combined": "Superkombinasjon",
    "Combined": "Kombinasjon",
    "City Event": "City event",
    "Team Event": "Lagkonkurranse",
}

def best_result_label(rank):
    if rank is None:
        return None
    if rank == 1:
        return "1. plass 🥇"
    if rank == 2:
        return "2. plass 🥈"
    if rank == 3:
        return "3. plass 🥉"
    if rank <= 10:
        return f"Topp 10 ({rank}.)"
    if rank <= 30:
        return f"Topp 30 ({rank}.)"
    return f"{rank}. plass"


def export():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT athlete_id FROM athletes WHERE name = ?", (ATHLETE_NAME,))
    row = c.fetchone()
    if not row:
        print(f"ERROR: athlete '{ATHLETE_NAME}' not found in DB")
        conn.close()
        return
    athlete_id = row[0]

    c.execute("""
        SELECT
            v.venue_id,
            v.name,
            v.country,
            v.lat,
            v.lng,
            COUNT(rr.result_id)          AS race_count,
            MIN(rr.date)                  AS first_date,
            MAX(rr.date)                  AS last_date,
            MIN(rr.rank)                  AS best_rank,
            GROUP_CONCAT(DISTINCT rr.discipline ORDER BY rr.discipline) AS disciplines,
            GROUP_CONCAT(DISTINCT rr.category  ORDER BY rr.category)   AS categories,
            SUM(rr.dnf)                   AS dnf_count
        FROM raw_results rr
        JOIN venues v ON rr.venue_id = v.venue_id
        WHERE rr.athlete_id = ?
          AND rr.source = 'FIS'
          AND v.lat IS NOT NULL
          AND v.lng IS NOT NULL
        GROUP BY v.venue_id
        ORDER BY first_date
    """, (athlete_id,))

    rows = c.fetchall()
    print(f"Venues with geocoded coordinates: {len(rows)}")

    features = []
    for (vid, name, country, lat, lng, race_count, first_date, last_date,
         best_rank, disciplines_raw, categories_raw, dnf_count) in rows:

        disciplines = [d.strip() for d in (disciplines_raw or "").split(",") if d.strip()]
        categories  = [c.strip() for c in (categories_raw  or "").split(",") if c.strip()]

        disc_labels = [DISC_LABELS.get(d, d) for d in disciplines]

        # Season labels from dates
        first_year = first_date[:4] if first_date else "?"
        last_year  = last_date[:4]  if last_date  else "?"
        period_label = first_year if first_year == last_year else f"{first_year}–{last_year}"

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [round(lng, 5), round(lat, 5)]
            },
            "properties": {
                "id":           f"ski-venue-{vid}",
                "type":         "ski",
                "name":         name,
                "place":        country,
                "period_label": period_label,
                "race_count":   race_count,
                "best_rank":    best_rank,
                "best_result":  best_result_label(best_rank),
                "disciplines":  ", ".join(disc_labels) if disc_labels else None,
                "categories":   ", ".join(categories) if categories else None,
                "description":  (
                    f"{race_count} renn ({', '.join(disc_labels)})."
                    + (f" Beste resultat: {best_result_label(best_rank)}." if best_rank else "")
                ),
                "tags":         ["alpint", "fis"] + [d.lower() for d in disciplines],
                "urls":         [],
            }
        }
        features.append(feature)

    geojson = {"type": "FeatureCollection", "features": features}
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(features)} ski venue points to {OUT_PATH}")
    conn.close()


if __name__ == "__main__":
    export()
