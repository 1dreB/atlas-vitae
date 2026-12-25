"""Bygg atlas_bundle.html — selvstendig én-fils-versjon av kartet.

Baker atlas.json, ski.json, heatmap.json og kartstil.json inn i HTML-en slik at fila kan
åpnes rett fra disk (ingen lokal server). Kart-fliser og MapLibre hentes
fortsatt fra nett (CDN/OpenFreeMap), så internett kreves.

Kjør:  python3 scripts/build_bundle.py   →  data-ut: atlas_bundle.html (gitignorert-vennlig)
"""
import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROT = HERE.parent
UT = ROT / "atlas_bundle.html"


def logos_datauri():
    """assets/logos/*.png → {slug: data-URI} så popup-logoer virker fra fil."""
    ut = {}
    for p in sorted((ROT / "assets/logos").glob("*.png")):
        ut[p.stem] = "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    return ut

def inline_json(sti):
    p = ROT / "data" / sti
    if not p.exists():
        return "null"
    # `</` må escapes så JSON-innhold ikke kan avslutte <script>-blokken.
    return p.read_text(encoding="utf-8").replace("</", "<\\/")

html = (ROT / "index.html").read_text(encoding="utf-8")

datablokk = (
    "<script>\n"
    f"  const __ATLAS = {inline_json('atlas.json')};\n"
    f"  const __SKI = {inline_json('ski.json')};\n"
    f"  const __HEATMAP = {inline_json('heatmap.json')};\n"
    f"  window.__LOGOS = {json.dumps(logos_datauri())};\n"
    f"  window.__KARTSTIL = {inline_json('kartstil.json')};\n"
    "</script>\n  <script>"
)

# Bytt fetch-kjedene mot de innbakte dataene.
ERSTATT = [
    ("fetch('./data/ski.json').then(r => r.ok ? r.json() : null).catch(() => null)",
     "Promise.resolve(__SKI)"),
    ("fetch('./data/heatmap.json').then(r => r.ok ? r.json() : null).catch(() => null)",
     "Promise.resolve(__HEATMAP)"),
    ("fetch('./data/atlas.json')\n    .then(r => { if (!r.ok) throw new Error(r.statusText); return r.json(); })",
     "Promise.resolve(__ATLAS)"),
]
for gammel, ny in ERSTATT:
    assert gammel in html, f"fant ikke: {gammel[:60]}…"
    html = html.replace(gammel, ny)

html = html.replace("<script>", datablokk, 1)
html = html.replace("<title>Atlas Vitae — Endre Bjertness</title>",
                    "<title>Atlas Vitae — Endre Bjertness (bundle)</title>")

UT.write_text(html, encoding="utf-8")
print(f"skrev {UT.name}: {UT.stat().st_size/1e6:.1f} MB")
