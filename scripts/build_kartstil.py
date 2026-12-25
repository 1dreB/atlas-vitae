"""Bygg data/kartstil.json — den dempede bakgrunnen kartet bruker (K1, ENB 25.12.2026).

Henter OpenFreeMaps «positron» og gjør faste endringer: roligere farger, norske
stedsnavn, terrengskygge, og uten veiskilt og flyplass-symboler. Fila sjekkes inn,
så kartet ikke endrer utseende om OpenFreeMap endrer sin stil.

Kjør:  python3 scripts/build_kartstil.py [lokal_positron.json]
"""
import json
import sys
import urllib.request
from pathlib import Path

UT = Path(__file__).resolve().parent.parent / "data/kartstil.json"
KILDE = "https://tiles.openfreemap.org/styles/positron"

FARGER = {  # lag-id → (egenskap, verdi)
    "background": ("background-color", "#f4f4f1"),
    "water": ("fill-color", "#cddae1"),
    "park": ("fill-color", "#e9ede6"),
    "landcover_wood": ("fill-color", "#e4e9e1"),
    "boundary_2": ("line-color", "#a9b1b6"),
}
UTELAT = ("highway-shield", "road_shield", "boundary_3", "airport")
TERRENG = {
    "id": "terreng", "type": "hillshade", "source": "dem",
    "paint": {"hillshade-exaggeration": 0.32, "hillshade-shadow-color": "#8d999f",
              "hillshade-highlight-color": "#ffffff", "hillshade-accent-color": "#a9b3b7"},
}
DEM = {
    "type": "raster-dem", "encoding": "terrarium", "tileSize": 256, "maxzoom": 12,
    "tiles": ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"],
    "attribution": "Terreng: Mapzen/AWS Terrain Tiles",
}


def hent():
    if len(sys.argv) > 1:
        return json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    foresporsel = urllib.request.Request(KILDE, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(foresporsel, timeout=30) as svar:
        return json.load(svar)


def bygg(stil):
    lag_ut = []
    ider = {lag["id"] for lag in stil["layers"]}
    mangler = set(FARGER) - ider
    assert not mangler, f"positron har endret seg, mangler lag: {mangler}"
    for lag in stil["layers"]:
        fid = lag["id"]
        if fid.startswith(UTELAT):
            continue
        if fid in FARGER:
            egenskap, verdi = FARGER[fid]
            lag["paint"][egenskap] = verdi
        tekst = lag.get("layout", {}).get("text-field")
        if tekst and "name:latin" in json.dumps(tekst):
            lag["layout"]["text-field"] = [
                "coalesce", ["get", "name:no"], ["get", "name:latin"], ["get", "name"]]
        if fid.startswith("label_"):
            lag["paint"]["text-color"] = "#5d6a73"
        if fid.startswith(("water_name", "waterway_line")):
            lag["paint"]["text-color"] = "#7f98a6"
        if fid == "water":          # terrengskyggen ligger under vannet
            lag_ut.append(TERRENG)
        lag_ut.append(lag)
    stil["layers"] = lag_ut
    stil["sources"]["dem"] = DEM
    return stil


if __name__ == "__main__":
    UT.write_text(json.dumps(bygg(hent()), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"skrev {UT.name}: {UT.stat().st_size / 1e3:.0f} kB")
