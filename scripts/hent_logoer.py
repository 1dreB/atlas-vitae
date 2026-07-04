"""Hent logoer for arbeidsgivere/oppdragsgivere til assets/logos/<slug>.png.

Kilder i prioritert rekkefølge pr. domene:
  1. <link rel="apple-touch-icon"> fra forsiden (typisk 152-180 px)
  2. unavatar.io (aggregator)
  3. DuckDuckGo favicon-tjeneste (.ico -> PNG via Pillow)
Clearbit Logo API er nedlagt (HubSpot) — ikke prøv den.

Favicon-nivå er greit for kart-chips; bytt manuelt til presselogo (SVG/PNG
fra org-enes pressesider) der bedre kvalitet trengs. Kjør på nytt ved behov:
hopper over slugs som allerede har fil.
"""
import io, re, sys, time, urllib.request
from pathlib import Path
from PIL import Image

UT = Path(__file__).resolve().parent.parent / "assets/logos"
UA = {"User-Agent": "Mozilla/5.0 (atlas-vitae logo-fetch; endre.bjertness@gmail.com)"}

ORGS = {  # slug -> domene. Slugs = LOGO_PR_OPPDRAGSGIVER i build_atlas.py + arbeidsgivere.
    "sykehusbygg": "sykehusbygg.no",
    "statnett": "statnett.no",
    "veidekke": "veidekke.no",
    "nye-veier": "nyeveier.no",
    "banenor": "banenor.no",
    "oslobygg": "oslobygg.no",
    "baerum-kommune": "baerum.kommune.no",
    "nordre-follo": "nordrefollo.kommune.no",
    "krodsherad": "krodsherad.kommune.no",
    "movar": "movar.no",
    "selvaag": "selvaagbolig.no",
    "udot": "udot.utah.gov",
    "multiconsult": "multiconsult.no",
    "cowi": "cowi.com",
    "heming": "heming.no",
    "arnesen-frohaug": "arnesenfrohaug.no",
    "ous": "oslo-universitetssykehus.no",
    "ntnu": "ntnu.no",
    "utah": "utah.edu",
    "utahutes": "utahutes.com",
    "donski": "donski.vgs.no",
}

def hent(url, binær=True):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read()
    return data if binær else data.decode("utf-8", "replace")

def lagre_png(data, sti):
    img = Image.open(io.BytesIO(data))
    if img.format == "ICO":  # velg største ramme
        img = max((img,), key=lambda i: i.size[0])
    img = img.convert("RGBA")
    if img.size[0] < 32:
        return None  # for smått til å være brukbart
    img.save(sti, "PNG")
    return img.size

def apple_touch(dom):
    html = hent(f"https://{dom}/", binær=False)[:200_000]
    kandidater = re.findall(
        r'<link[^>]+rel=["\'](?:apple-touch-icon[^"\']*|icon)["\'][^>]*>', html, re.I)
    beste, beste_str = None, 0
    for tag in kandidater:
        href = re.search(r'href=["\']([^"\']+)["\']', tag)
        if not href: continue
        størrelse = re.search(r'sizes=["\'](\d+)x', tag)
        s = int(størrelse.group(1)) if størrelse else (152 if "apple" in tag.lower() else 32)
        if s > beste_str:
            beste, beste_str = href.group(1), s
    if not beste: return None
    if beste.startswith("//"): beste = "https:" + beste
    elif beste.startswith("/"): beste = f"https://{dom}{beste}"
    elif not beste.startswith("http"): beste = f"https://{dom}/{beste}"
    return hent(beste)

def main():
    UT.mkdir(parents=True, exist_ok=True)
    for slug, dom in ORGS.items():
        sti = UT / f"{slug}.png"
        if sti.exists():
            print(f"skip {slug} (finnes)"); continue
        kilder = [("apple-touch", lambda d=dom: apple_touch(d)),
                  ("unavatar", lambda d=dom: hent(f"https://unavatar.io/{d}?fallback=false")),
                  ("ddg-favicon", lambda d=dom: hent(f"https://icons.duckduckgo.com/ip3/{d}.ico"))]
        ok = False
        for navn, fn in kilder:
            try:
                data = fn()
                if data and (dim := lagre_png(data, sti)):
                    print(f"OK   {slug:16} {dim[0]}x{dim[1]} via {navn}")
                    ok = True; break
            except Exception:
                pass
            time.sleep(0.3)
        if not ok: print(f"MISS {slug:16} ({dom}) — hent manuelt (presseside)")
        time.sleep(0.5)

if __name__ == "__main__":
    main()
