"""
Bygg atlas-vitae/data/atlas.json — den kanoniske datakilden kartet rendrer.

Spine: Karriere/karriere_lokasjoner.geojson (committet, 24 features, rikt norsk
skjema med alle 15 oppdragene). Vi LESER den committede filen — ingen Python-import
på tvers av repoer.

På toppen av spinen:
  - PORTRETT-EKSTRAER  : fødested, bosted og gartnervikar-jobben (finnes kun i den
                         opprinnelige prototypen data/atlas.json, ikke i Karriere).
  - ENRICH             : rikere beskrivelser + urls portet fra prototypen for de
                         overlappende oppføringene (NCAA-honnør, lærlingansvar osv.).
  - Beregnede felt     : sektor, normalisert oppdragstype, logo-slug.

Dublett-/kollisjonsregel (KRITISK): aldri dedupe på koordinat. Gartnervikar
Rikshospitalet (2010–2011) og oppdraget «Nye Rikshospitalet» (2023–) ligger nær
hverandre — begge skal overleve som egne punkter.

Kjør fra hvor som helst:  python3 atlas-vitae/scripts/build_atlas.py
"""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
KARRIERE_SRC = HERE / "../../Karriere/karriere_lokasjoner.geojson"
FASIT_SRC = HERE / "../data/locations_fasit.geojson"   # ENB-QA-et geometri-fasit
OUT_PATH = HERE / "../data/atlas.json"
LOGO_DIR = HERE / "../assets/logos"

# ---------------------------------------------------------------------------
# Sektor pr. oppdrag (B4 — bekreftes av ENB).
#   Domene = hva som bygges/undersøkes, ikke fagdisiplin.
# ---------------------------------------------------------------------------
SEKTOR_PR_ID = {
    "P01": "bygg",        # Nye Rikshospitalet (sykehus)
    "P02": "energi",      # Øvre Vinstra transformatorstasjon
    "P03": "energi",      # Nore transformatorstasjon
    "P04": "bygg",        # Skårerbyen BT 7/8 – rig (boligbygg)
    "P05": "samferdsel",  # E6 Moelv–Roterud
    "P06": "samferdsel",  # Tangenvika jernbanebru
    "P07": "bygg",        # Refstad flerbrukshall
    "P08": "VA",          # Vannledning Sandvika–Fornebu
    "P09": "samferdsel",  # Tussebekken bru
    "P10": "samferdsel",  # Kirkebyveien bru
    "P11": "bygg",        # Grunnundersøkelser Krødsherad samfunnshus
    "P12": "VA",          # Grunnundersøkelser MOVAR vannledning
    "P13": "geofare",     # Kvikkleireskred Kråkneset
    "P14": "bygg",        # Høn Landås – infrastruktur boligutbygging  (UAVKLART, jf. B4)
    "P15": "samferdsel",  # Little Cottonwood Canyon mobilitetsstudie
    "P16": "energi",      # Eiker–Langerud–Hasle / Tegneby transformatorstasjon
    "P17": "samferdsel",  # E18 Vollevannet–Oddemarka sykkelstamvei
    "P18": "samferdsel",  # Utdypning i Narvik Havn (Kystverket)
}

# Fagområde som skal frem i prosjektlista og på kortet. Eget felt fordi det verken
# er sektor (hva som bygges) eller oppdragstype (fase/leveranse). ENB 25.12.2026.
FAGOMRADE_PR_ID = {
    "P18": "Kystgeoteknikk",
}

# Korte navn til kartet; i lista og på kortet brukes fullt navn.
KORTNAVN_PR_ID = {
    "P01": "Nye Rikshospitalet",
    "P02": "Øvre Vinstra",
    "P03": "Nore",
    "P04": "Skårerbyen",
    "P05": "E6 Moelv–Roterud",
    "P06": "Tangenvika bru",
    "P07": "Refstad",
    "P08": "Sandvika–Fornebu",
    "P09": "Tussebekken bru",
    "P10": "Kirkebyveien bru",
    "P11": "Krødsherad",
    "P12": "MOVAR",
    "P13": "Kråkneset",
    "P14": "Høn Landås",
    "P16": "Tegneby",
    "P17": "E18 Kristiansand",
    "P18": "Narvik Havn",
    "FP01": "Båstad",
}

# Features der innholdet (rolle/arbeidsgiver/omfang) ikke er bekreftet av ENB.
NEEDS_REVIEW_IDS = set()  # P16 bekreftet av ENB 2026-07-05

# ---------------------------------------------------------------------------
# Normaliser fritekst-type_oppdrag → 5 bøtter for oppdragstype-visningen.
# ---------------------------------------------------------------------------
OPPDRAGSTYPE_NORM = {
    "Detaljprosjektering": "Detaljprosjektering",
    "Forprosjekt og detaljprosjektering": "Detaljprosjektering",
    "Forprosjekt": "Forprosjekt",
    "Forprosjekt / mulighetsstudie": "Forprosjekt",
    "Detaljreguleringsplan med KU": "Reguleringsplan",
    "Grunnundersøkelser": "Grunnundersøkelser",
    "Forskning og utvikling": "FoU",
    "Totalentreprise – detaljprosjektering": "Detaljprosjektering",
}

# Oppdrag uten type i kilden — vises som «Øvrig» til ENB har valgt type.
UTEN_OPPDRAGSTYPE = {"P18"}

# ---------------------------------------------------------------------------
# Logo-slug pr. oppdragsgiver (assets/logos/<slug>.png).
#   Varemerkeloven § 5 c: et merke kan brukes for å vise til innehaveren, i
#   samsvar med god forretningsskikk. Logoene gjengis uendret.
# ---------------------------------------------------------------------------
LOGO_PR_OPPDRAGSGIVER = {
    "Sykehusbygg HF": "sykehusbygg",
    "Statnett SF": "statnett",
    "Veidekke Bygg AS": "veidekke",
    "Nye Veier AS": "nye-veier",
    "Bane NOR SF": "banenor",
    "MOVAR IKS": "movar",
    "Risa AS": "risa",
    "Selvaag Bolig Landås AS": "selvaag",
    "Utah Department of Transportation (UDOT)": "udot",
}

# Initialer der logoen ikke brukes. Kommunevåpen og statlige merker er vernet av
# straffeloven § 165 b og krever hjemmel eller samtykke (kontrollert 28.12.2026):
#   Nordre Follo  profilhåndboken 1.9: bare kommunal virksomhet, formannskapet kan dispensere
#   Oslo          designmanualen: Oslologoen ikke uten samtykke; byvåpenet minst 12 mm
#   Vegvesenet    logosiden viser til § 165; Kystverket: minst 100 px bred på skjerm
#   Bærum         profilhåndboken 2021: våpenet «skal KUN brukes» av kommunen, alltid frittstående
#   Krødsherad    profilmanualen 2023 sier ikke noe om andres bruk; spør kommunikasjonsteamet
# Når samtykket er på plass: flytt oppdragsgiveren opp i LOGO_PR_OPPDRAGSGIVER.
INITIALER_PR_OPPDRAGSGIVER = {
    "Oslobygg KF": "OB",
    "Bærum kommune": "BK",
    "Nordre Follo kommune": "NF",
    "Krødsherad kommune": "KK",
    "Statens vegvesen": "SVV",
    "Kystverket": "KYV",
    "Faggruppe Kvikkleireskredet på Kråkneset": "FG",
}

# ---------------------------------------------------------------------------
# Enrichment portet fra prototypen data/atlas.json, nøklet på Karriere-id.
#   beskrivelse (valgfri) overstyrer; urls legges til.
# ---------------------------------------------------------------------------
ENRICH = {
    "U01": {  # NTNU
        "urls": ["https://www.ntnu.no/studier/mtbygg"],
    },
    "U02": {  # University of Utah — port NCAA-innholdet
        "beskrivelse": (
            "B.Sc. Civil and Environmental Engineering, vekt på konstruksjon. "
            "Konkurrerte på Utah Ski Team (NCAA Division I / RMISA) i alpine grener "
            "t.o.m. 2017. NCAA-mester storslalåm 2016; NCAA-lagmester med Utah "
            "Ski Team 2017. National Collegiate All-Academic Ski Team."
        ),
        "urls": ["https://www.utah.edu", "https://utahutes.com/sports/alpine-skiing"],
    },
    "U03": {  # Dønski VGS
        "urls": ["https://www.donski.vgs.no"],
    },
    "A01": {"urls": ["https://www.multiconsult.no"]},  # Multiconsult fast
    "A02": {"urls": ["https://www.cowi.com/no"]},      # Cowi
    "A03": {  # Heming Alpin — port U14-detalj
        "beskrivelse": "Alpintrener for juniorgruppe U14 ved siden av studier.",
        "urls": ["https://www.heming.no"],
    },
    "A04": {"urls": ["https://www.multiconsult.no"]},  # Multiconsult sommervikar
    "A05": {  # Arnesen Frøhaug — port lærling-/forskalingsdetalj
        "beskrivelse": (
            "Betongarbeider med forskaling, armering og støp. Sommerjobb 2017, "
            "deretter fast ansatt 2018–2019. Ansvar for to lærlinger."
        ),
        "urls": ["https://www.arnesenfrohaug.no"],
    },
    "A06": {"urls": ["https://utahutes.com/sports/alpine-skiing"]},  # Utah Ski Team

    # Prosjekter — autoritative offentlige prosjektsider (verifisert live 2026-07).
    # Lar prosjekter uten en ren offentlig side stå uten lenke (P02, P07–P12, P14).
    "P01": {  # Nye Rikshospitalet — Sykehusbygg HF
        "urls": ["https://www.sykehusbygg.no/byggeprosjekt/prosjekter-i-helse-sor-ost-rhf/nye-rikshospitalet/"],
    },
    "P03": {  # Nore transformatorstasjon — Statnett
        "urls": ["https://www.statnett.no/vare-prosjekter/region-ost/nore-transformatorstasjon/"],
    },
    "P04": {  # Skårerbyen BT7/8 — Selvaag Bolig (utbygger)
        "urls": ["https://www.selvaagbolig.no/akershus/skarerbyen/"],
    },
    "P05": {  # E6 Moelv–Roterud — Nye Veier + medvirkningsportal
        "urls": [
            "https://www.nyeveier.no/strekninger/innlandet/e6-moelv-roterud/",
            "https://e6mr.no/",
        ],
    },
    "P06": {  # Tangenvika jernbanebru / dobbeltspor Stange — Bane NOR
        "urls": ["https://www.banenor.no/prosjekter/alle-prosjekter/dobbeltspor-gjennom-stange-kommune/"],
    },
    "P13": {  # Kvikkleireskredet på Kråknes, Alta — NVE ekstern granskingsrapport
        "urls": ["https://publikasjoner.nve.no/eksternrapport/2021/eksternrapport2021_04.pdf"],
    },
    "P15": {  # Little Cottonwood Canyon — UDOT offisiell EIS-side
        "urls": ["https://littlecottonwoodeis.udot.utah.gov/"],
    },
    "P16": {  # Eiker–Langerud–Hasle — Statnett prosjektside (verifisert 2026-07-04)
        "urls": ["https://www.statnett.no/vare-prosjekter/region-ost/eiker-langerud-hasle/"],
    },
    # P02 Øvre Vinstra: ingen egen prosjektside funnet; Statnett-nyhet om
    # Innlandet-oppgraderingen omtaler stasjonen. NVE-konsesjonssak søkes opp
    # manuelt i NVE-databasen (jf. CV-sporsmal_Statnett.md).
    "P02": {
        "urls": [
            "https://www.statnett.no/om-statnett/nyheter-og-pressemeldinger/nyhetsarkiv-2025/okt-behov-for-a-fornye-og-oppgradere-stromnettet-i-innlandet/",
            "https://www.statnett.no/globalassets/for-aktorer-i-kraftsystemet/planer-og-analyser/omradeplaner/innlandet/omradeplan-innlandet-2025.pdf",
        ],
    },
}

# ---------------------------------------------------------------------------
# Portrett-ekstraer — finnes kun i prototypen, ikke i Karriere-kilden.
#   Kanonisk norsk skjema. Lon/lat fra prototypen data/atlas.json.
# ---------------------------------------------------------------------------
PORTRETT_EKSTRAER = [
    {
        "id": "F01",
        "kategori": "fødested",
        "navn": "Lommedalen, Bærum",
        "sted": "Lommedalen, Bærum",
        "land": "Norge",
        "lon": 10.479088,
        "lat": 59.954823,
        "start": None,          # fødselsår ikke i datakilden; håndteres som opprinnelse
        "slutt": None,
        "oppdragsgiver": None,
        "arbeidsgiver": None,
        "rolle": None,
        "type_oppdrag": None,
        "beskrivelse": "Født og oppvokst i Lommedalen i Bærum. Alpint i Lommedalens IL, med Lommedalen skisenter som hjemmebakke.",
        "urls": [],
    },
    {
        "id": "B01",
        "kategori": "bosted",
        "navn": "Gjettum, Bærum",
        "sted": "Gjettum, Bærum",
        "land": "Norge",
        # Bevisst omtrentlig (2 desimaler) — repoet er offentlig. Aldri nøyaktig.
        "lon": 10.53,
        "lat": 59.91,
        "start": 2022,
        "slutt": None,
        "oppdragsgiver": None,
        "arbeidsgiver": None,
        "rolle": None,
        "type_oppdrag": None,
        "beskrivelse": "Nåværende bosted.",
        "urls": [],
    },
    {
        # Ungdomsjobb — bevisst navngitt for å skille den fra oppdraget «Nye Rikshospitalet».
        "id": "A07",
        "kategori": "arbeidsplass",
        "navn": "Rikshospitalet (gartnervikar)",
        "sted": "Oslo",
        "land": "Norge",
        "lon": 10.714769,
        "lat": 59.951044,
        "start": 2010,
        "slutt": 2011,
        "oppdragsgiver": None,
        "arbeidsgiver": "Oslo universitetssykehus",
        "rolle": "Gartnervikar",
        "type_oppdrag": None,
        "beskrivelse": "Deltidsarbeid som gartnervikar ved Rikshospitalet i 2010 og 2011.",
        "urls": ["https://www.oslo-universitetssykehus.no"],
    },
]


def kanonisk_properties(p: dict) -> dict:
    """Bygg kanonisk properties-objekt fra et Karriere-properties-dict."""
    fid = p["id"]
    kategori = p["kategori"]
    er_prosjekt = kategori == "prosjekt"

    enrich = ENRICH.get(fid, {})
    beskrivelse = enrich.get("beskrivelse", p.get("beskrivelse"))
    urls = list(enrich.get("urls", []))

    oppdragstype = None
    if er_prosjekt:
        raw = p.get("type_oppdrag")
        oppdragstype = OPPDRAGSTYPE_NORM.get(raw, raw)

    return {
        "id":            fid,
        "kategori":      kategori,
        "navn":          p["navn"],
        "sted":          p.get("sted"),
        "land":          p.get("land"),
        "start":         p.get("start"),
        "slutt":         p.get("slutt"),
        "sektor":        SEKTOR_PR_ID.get(fid) if er_prosjekt else None,
        "oppdragstype":  oppdragstype,
        "fagomrade":     FAGOMRADE_PR_ID.get(fid),
        "oppdragsgiver": p.get("oppdragsgiver"),
        "arbeidsgiver":  p.get("arbeidsgiver"),
        "rolle":         p.get("rolle"),
        "beskrivelse":   beskrivelse,
        "urls":          urls,
        "logo":          LOGO_PR_OPPDRAGSGIVER.get(p.get("oppdragsgiver")) if er_prosjekt else None,
        "needs_review":  fid in NEEDS_REVIEW_IDS,
    }


def ekstra_properties(loc: dict) -> dict:
    """Bygg kanonisk properties fra en PORTRETT_EKSTRAER-record."""
    return {
        "id":            loc["id"],
        "kategori":      loc["kategori"],
        "navn":          loc["navn"],
        "sted":          loc["sted"],
        "land":          loc["land"],
        "start":         loc["start"],
        "slutt":         loc["slutt"],
        "sektor":        None,
        "oppdragstype":  None,
        "oppdragsgiver": loc["oppdragsgiver"],
        "arbeidsgiver":  loc["arbeidsgiver"],
        "rolle":         loc["rolle"],
        "beskrivelse":   loc["beskrivelse"],
        "urls":          list(loc["urls"]),
        "logo":          None,
        "needs_review":  False,
    }


# ---------------------------------------------------------------------------
# Kontekst pr. prosjekt: profesjonell (default) | akademisk | håndverk.
#   Styrer kontekst-visningen i kartet (scroll-/betongbil-symboler).
# ---------------------------------------------------------------------------
KONTEKST_OVERSTYR = {
    "P13": "akademisk",   # Kråkneset — prosjektoppgave
    "P15": "akademisk",   # Little Cottonwood Canyon — bacheloroppgave-relatert
}

AFB_NAVN = "Arnesen Frøhaug Betongentreprenør"


def _flatten(c):
    if isinstance(c[0], (int, float)):
        return [c[:2]]
    ut = []
    for x in c:
        ut.extend(_flatten(x))
    return ut


def _centroid(geom):
    fl = _flatten(geom["coordinates"])
    n = len(fl)
    return [round(sum(p[0] for p in fl) / n, 6), round(sum(p[1] for p in fl) / n, 6)]


def _chaikin(ring, iterasjoner=2):
    """Rund av polygon-hjørner (Chaikin) — geometriene er cirka-angivelser."""
    for _ in range(iterasjoner):
        ny = []
        lukket = ring[0] == ring[-1]
        pts = ring[:-1] if lukket else ring
        n = len(pts)
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            ny.append([0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]])
            ny.append([0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]])
        ny.append(ny[0])
        ring = ny
    return [[round(x, 6), round(y, 6)] for x, y in ring]


def _myk_geometri(geom):
    """Chaikin-avrunding for polygoner; linjer beholdes som tegnet."""
    if geom["type"] == "Polygon":
        return {"type": "Polygon",
                "coordinates": [_chaikin(r) for r in geom["coordinates"]]}
    return geom


def _tomt_prosjekt(fid, navn, kontekst):
    return {
        "id": fid, "kategori": "prosjekt", "navn": navn, "sted": None,
        "land": "Norge", "start": None, "slutt": None, "sektor": None,
        "oppdragstype": None, "oppdragsgiver": None, "arbeidsgiver": None,
        "rolle": None, "beskrivelse": None, "urls": [], "logo": None,
        "needs_review": False, "kontekst": kontekst,
    }


def fasit_features(spine_props_by_id):
    """Les locations_fasit.geojson → (nye punkt-features, omriss-features).

    - Delgeometrier (match_id + status 'fasit (delgeometri)') → omriss knyttet
      til eksisterende id (farges av forelderens sektor).
    - Hovedgeometrier som ikke er punkter (polygon/linje for P-id) → omriss.
    - AFB-/Båstad-/Oreveien-/forsøksfelt-features → nye punkt-features
      (sentroide) + omriss for ikke-punkt-geometri.
    """
    fasit = json.loads(FASIT_SRC.read_text(encoding="utf-8"))["features"]
    nye, omriss = [], []
    afb_nr = 0
    ff_nr = 0

    def legg_omriss(f, parent_id, delnavn, sektor, kontekst):
        g = f["geometry"]
        if g["type"] == "Point":
            return
        # Degenererte polygoner (f.eks. idx 30 Tangenvika: kollapset til ett
        # vertex allerede i geojson.io-originalen) hoppes over med varsel.
        if g["type"] == "Polygon" and (
                not isinstance(g["coordinates"][0][0], list)
                or len(g["coordinates"][0]) < 4):
            print(f"  ⚠ hopper over degenerert polygon: {delnavn}")
            return
        omriss.append({
            "type": "Feature",
            "geometry": _myk_geometri(f["geometry"]),
            "properties": {
                "kategori": "omriss", "parent": parent_id, "navn": delnavn,
                "sektor": sektor, "kontekst": kontekst,
            },
        })

    for f in sorted(fasit, key=lambda x: x["properties"].get("original_idx", 999)):
        p = f["properties"]
        navn, status = p.get("name", ""), p.get("status", "")
        if "utelates" in status or f.get("geometry") is None:
            continue

        mid = p.get("match_id")
        if mid:  # knyttet til eksisterende id
            forelder = spine_props_by_id.get(mid, {})
            sektor = forelder.get("sektor")
            kontekst = forelder.get("kontekst")
            delnavn = navn if "delgeometri" in status else forelder.get("navn", navn)
            legg_omriss(f, mid, delnavn, sektor, kontekst)
            continue

        # ── Nye features uten atlas-id ──────────────────────────────────
        er_afb = "AFB" in navn or p.get("arbeidsgiver") == AFB_NAVN
        if er_afb:
            afb_nr += 1
            fid = f"AFB{afb_nr:02d}"
            label = (p.get("label") or "").strip()
            adresse = label.split(" - ")[0].strip() if label and label != "AFB prosjekt" else ""
            rent = re.sub(r"UKJENT idx \d+\s*-?\s*", "", navn)
            rent = re.sub(r"AFB[ -]?[Pp]rosjekt|AFB-?", "", rent).strip(" -–()")
            if rent.lower() in ("", "navngi meg"):
                rent = ""
            vis = f"Betongarbeid – {adresse or rent}" if (adresse or rent) else "Betongarbeid"
            pr = _tomt_prosjekt(fid, vis, "håndverk")
            pr.update({
                # Egen dempet «sektor» — AFB skal ikke blande seg med
                # fag-sektorene (ENB 2026-07-05): grå sirkel i sektor-visningen.
                "sektor": "betongfag", "oppdragstype": "Utførelse (betong)",
                "arbeidsgiver": AFB_NAVN, "rolle": "Betongarbeider",
                "start": 2017, "slutt": 2019, "logo": "arnesen-frohaug",
                "beskrivelse": "Forskaling, armering og støp.",
            })
        elif navn.startswith("Feltarbeid forsøksfelt"):
            ff_nr += 1
            fid = f"FF{ff_nr:02d}"
            pr = _tomt_prosjekt(fid, navn, "akademisk")
            pr.update({
                "kategori": "feltarbeid", "start": 2021, "slutt": 2021,
                # NGI/SVV-forsøksfelt 1963-64 → masteroppgave 2021 →
                # Engineering Geology-artikkel 2023 (Bjertness medforfatter).
                "beskrivelse": (
                    "NGI/SVV-forsøksfelt (1963–64) for setninger på torv med "
                    "sagmugglag. Feltarbeid 2021 i forbindelse med masteroppgaven; "
                    "resultatene publisert i Long, Paniagua, Grimstad, Sponås, "
                    "Bjertness & Ritter (2023), Engineering Geology 323."
                ),
                "urls": ["https://doi.org/10.1016/j.enggeo.2023.107226"],
            })
        elif navn.startswith("Båstad"):
            fid = "FP01"   # eget prefiks: P-numrene eies av Karriere-kilden
            pr = _tomt_prosjekt(fid, "Grunnundersøkelser Båstad – ny overvannsløsning", "profesjonell")
            pr.update({
                "sted": "Båstad, Indre Østfold", "sektor": "VA",
                "oppdragstype": "Grunnundersøkelser",
                "oppdragsgiver": "Statens vegvesen", "arbeidsgiver": "Cowi Norge AS",
                "start": 2023, "slutt": 2023,
            })
        else:
            continue  # B01/A05-fasit o.l. er allerede i spinen

        nye.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": _centroid(f["geometry"])},
            "properties": pr,
        })
        legg_omriss(f, fid, pr["navn"], pr["sektor"], pr["kontekst"])

    return nye, omriss


def bygg() -> dict:
    spine = json.loads(KARRIERE_SRC.read_text(encoding="utf-8"))
    features = []

    # 1) Spine fra Karriere (beholder geometri, kanoniserer properties).
    for f in spine["features"]:
        props = kanonisk_properties(f["properties"])
        props["kontekst"] = KONTEKST_OVERSTYR.get(
            props["id"], "profesjonell" if props["kategori"] == "prosjekt" else None)
        features.append({
            "type": "Feature",
            "geometry": f["geometry"],
            "properties": props,
        })

    # 2) Portrett-ekstraer.
    for loc in PORTRETT_EKSTRAER:
        props = ekstra_properties(loc)
        props["kontekst"] = None
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [loc["lon"], loc["lat"]]},
            "properties": props,
        })

    # 3) Fasit-geometrier: nye prosjekter (AFB/FF/FP) + omriss (polygon/linje).
    spine_by_id = {f["properties"]["id"]: f["properties"] for f in features}
    nye, omriss = fasit_features(spine_by_id)
    features.extend(nye)
    for f in features:
        kort = KORTNAVN_PR_ID.get(f["properties"]["id"])
        if kort:
            f["properties"]["kortnavn"] = kort
        initialer = INITIALER_PR_OPPDRAGSGIVER.get(f["properties"].get("oppdragsgiver"))
        if initialer:
            f["properties"]["initialer"] = initialer
    features.extend(omriss)

    return {
        "type": "FeatureCollection",
        "name": "Endre Bjertness – Atlas Vitae",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
    }


def main():
    geojson = bygg()
    feats = geojson["features"]

    # ── Oppsummering + verifisering ─────────────────────────────────────────
    from collections import Counter
    kat = Counter(f["properties"]["kategori"] for f in feats)
    sek = Counter(f["properties"]["sektor"] for f in feats if f["properties"]["sektor"])

    print("  Kategori:", dict(kat))
    print("  Sektor:  ", dict(sek))

    punkter = [f for f in feats if f["properties"]["kategori"] != "omriss"]

    # Verifiser kollisjonsregelen: begge Rikshospitalet-punktene finnes.
    riks = [f["properties"]["navn"] for f in punkter if "Rikshospitalet" in f["properties"]["navn"]]
    print("  Rikshospitalet-punkter:", riks)
    assert len(riks) == 2, "FEIL: forventet både gartnervikar og oppdrag-Rikshospitalet"

    # Verifiser at alle oppdrag har sektor + oppdragstype.
    mangler = [f["properties"]["id"] for f in punkter
               if f["properties"]["kategori"] == "prosjekt"
               and (not f["properties"]["sektor"]
                    or (not f["properties"]["oppdragstype"]
                        and f["properties"]["id"] not in UTEN_OPPDRAGSTYPE))]
    assert not mangler, f"FEIL: oppdrag uten sektor/oppdragstype: {mangler}"
    print("  Alle oppdrag har sektor + oppdragstype ✓")

    # Oppdragene i prosjektlista (samme utvalg som ER_GEO i index.html) har
    # kortnavn, og enten logo eller initialer for oppdragsgiveren.
    oppdrag = [f["properties"] for f in punkter
               if f["properties"]["kategori"] == "prosjekt"
               and f["properties"]["sektor"] != "betongfag"
               and f["properties"]["rolle"] != "Student"]
    uten_kortnavn = [p["id"] for p in oppdrag if not p.get("kortnavn")]
    assert not uten_kortnavn, f"FEIL: oppdrag uten kortnavn: {uten_kortnavn}"
    feil_merke = [p["id"] for p in oppdrag if bool(p["logo"]) == bool(p.get("initialer"))]
    assert not feil_merke, f"FEIL: oppdrag skal ha enten logo eller initialer: {feil_merke}"
    uten_fil = sorted({p["logo"] for p in oppdrag if p["logo"]
                       and not (LOGO_DIR / f"{p['logo']}.png").exists()})
    assert not uten_fil, f"FEIL: logofil mangler: {uten_fil}"

    # Alle omriss peker på en eksisterende forelder.
    ids = {f["properties"].get("id") for f in punkter}
    doble = [i for i, n in Counter(f["properties"]["id"] for f in punkter).items() if n > 1]
    assert not doble, f"FEIL: samme id brukt på flere steder: {doble}"
    foreldreløse = [f["properties"]["navn"] for f in feats
                    if f["properties"]["kategori"] == "omriss"
                    and f["properties"]["parent"] not in ids]
    assert not foreldreløse, f"FEIL: omriss uten forelder: {foreldreløse}"
    n_omriss = sum(1 for f in feats if f["properties"]["kategori"] == "omriss")
    print(f"  {n_omriss} omriss-geometrier, alle med gyldig forelder ✓")

    # Skriv først når alle kontrollene har passert.
    OUT_PATH.write_text(json.dumps(geojson, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Skrev {len(feats)} features til {OUT_PATH.name}")


if __name__ == "__main__":
    main()
