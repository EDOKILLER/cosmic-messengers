#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motore_messaggeri.py – calcoli di «Messaggeri dal cosmo» 1.0 (senza finestra)
© 2026 Edoardo Battistel · licenza BSD-3

Dati aperti (citare come chiedono le collaborazioni):
  * Pierre Auger Observatory Open Data, release 3 (2024), DOI 10.5281/zenodo.4487612
    (10 % degli eventi; esposizione; catalogo dei 100 eventi piu' energetici, ApJS 264, 50, 2023)
  * IceCube 10-year point-source data, DOI 10.7910/DVN/VKL316 (PRL 124, 051103, 2020; arXiv:2101.09836)
  * IceCat-1, DOI 10.7910/DVN/SCRUCD (ApJS 269, 25, 2023)

Funzioni principali:
  carica_tutto(cartella, avvisa)       -> Dati
  dipolo_auger(dati, soglia_EeV)       -> massima verosimiglianza con l'esposizione + Rayleigh in RA
  spettro_auger(dati)                  -> spettro E^3 J con l'esposizione del 10 %, adattamento con caviglia
  cen_a(dati)                          -> eventi del catalogo entro 27 gradi da Centaurus A contro l'isotropia
  sorgenti_icecube(dati)               -> verosimiglianza spaziale ns/TS alle sorgenti note
  esporta_pagina(dati, ris, cartella)  -> dati_pioggia.js per la pagina «La pioggia dal cosmo»
  salva_scheda(dati, ris, cartella)    -> scheda PDF/PNG e CSV (in inglese)
"""
import csv
import io
import json
import math
import os
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

import motore_neutrini as mn

VERSIONE = "1.1"
FIRMA = "© 2026 Edoardo Battistel"
DATI = Path.home() / "Scrivania" / "Astronomia" / "Messaggeri"
RISULTATI = Path.home() / "Scrivania" / "Astronomia" / "Messaggeri" / "Risultati"
UA = "Astropy-Messaggeri/1.0 (programma personale)"

LAT_AUGER = -35.206          # gradi (Malargue)
GPS_UNIX = 315964800 - 18    # secondi GPS -> UNIX (18 secondi intercalari dal 2017; < 1 s di errore prima: irrilevante)
MJD_UNIX = 40587.0

# Risultati pubblicati per il confronto
AUGER_2017 = dict(d=0.065, d_su=0.013, d_giu=0.009, ra=100.0, dec=-24.0, r_ra=0.047, fase=100.0,
                  rif="Pierre Auger Collab., Science 357, 1266 (2017): E >= 8 EeV")
AUGER_SPETTRO_2020 = dict(caviglia=5.0, gamma1=3.29, gamma2=2.51, E12=13.0, gamma3=3.05, Es=46.0, gamma4=5.1,
                          rif="Pierre Auger Collab., PRD 102, 062005 (2020)")
# con la forma «caviglia + taglio» usata qui il parametro del taglio e' l'energia di dimezzamento E1/2
AUGER_E_MEZZO = dict(E=22.7, rif="Pierre Auger Collab., ICRC 2017 (combined spectrum): E1/2 = 22.7 EeV")
AUGER_CENA_2022 = dict(E=38.0, raggio=27.0, oss=215, att=152.0, sigma_post=4.0,
                       rif="Pierre Auger Collab., ApJ 935, 170 (2022): E >= 38 EeV, 27 gradi, 4,0 sigma post-trial")

# ---------------------------------------------------------------- sorgenti e galassie (J2000, distanze in Mpc)
GALASSIE = [
    # nome, RA, Dec, distanza Mpc, tipo, testo breve
    ("Cen A", 201.3651, -43.0191, 3.8, "AGN", "radiogalassia piu' vicina"),
    ("M 87", 187.7059, 12.3911, 16.5, "AGN", "galassia gigante della Vergine, getto"),
    ("NGC 253", 11.8880, -25.2884, 3.5, "starburst", "galassia dello Scultore, formazione stellare"),
    ("M 82", 148.9685, 69.6797, 3.6, "starburst", "galassia Sigaro"),
    ("NGC 1068", 40.6696, -0.0133, 14.4, "Seyfert", "neutrini: eccesso di IceCube"),
    ("TXS 0506+056", 77.3582, 5.6932, 1165.0, "blazar", "neutrino IceCube-170922A"),
    ("NGC 4945", 196.3645, -49.4682, 3.7, "starburst", "vicino a Cen A nel cielo"),
    ("M 83", 204.2538, -29.8658, 4.7, "starburst", "galassia Girandola del Sud"),
    ("Fornax A", 50.6738, -37.2083, 20.0, "AGN", "radiogalassia"),
    ("PKS 1424+240", 216.7516, 23.8000, 2400.0, "blazar", "eccesso IceCube 10 anni"),
    ("GB6 J1542+6129", 235.7372, 61.4987, 500.0, "blazar", "eccesso IceCube 10 anni"),
    ("NGC 4151", 182.6357, 39.4057, 15.8, "Seyfert", "Seyfert vicina"),
]
# Universo vicino per «Il viaggio verso le sorgenti» (RA, Dec J2000; distanze in Mpc, valori arrotondati della letteratura)
UNIVERSO = [
    ("Grande Nube di Magellano", 80.894, -69.756, 0.050, "nana", "galassia satellite della Via Lattea"),
    ("Piccola Nube di Magellano", 13.187, -72.829, 0.062, "nana", "galassia satellite della Via Lattea"),
    ("Andromeda (M 31)", 10.685, 41.269, 0.78, "spirale", "la grande spirale più vicina"),
    ("M 33", 23.462, 30.660, 0.86, "spirale", "galassia del Triangolo"),
    ("IC 342", 56.702, 68.096, 3.3, "spirale", "nascosta dietro la Via Lattea"),
    ("NGC 253", 11.888, -25.288, 3.5, "starburst", "galassia dello Scultore: stelle nuove a ritmo furioso"),
    ("M 81", 148.888, 69.065, 3.6, "spirale", "galassia di Bode"),
    ("M 82", 148.969, 69.680, 3.6, "starburst", "galassia Sigaro: vento di supernove"),
    ("NGC 4945", 196.365, -49.468, 3.7, "starburst", "starburst con nucleo attivo"),
    ("Cen A", 201.365, -43.019, 3.8, "AGN", "radiogalassia più vicina: getti lunghi un milione di anni luce"),
    ("Circinus", 213.291, -65.339, 4.2, "Seyfert", "galassia attiva vicina, dietro la Via Lattea"),
    ("M 83", 204.254, -29.866, 4.7, "starburst", "galassia Girandola del Sud"),
    ("M 101", 210.802, 54.349, 6.9, "spirale", "galassia Girandola"),
    ("NGC 6946", 308.718, 60.154, 7.7, "starburst", "galassia Fuochi d'artificio"),
    ("M 51", 202.470, 47.195, 8.6, "spirale", "galassia Vortice"),
    ("M 104", 189.998, -11.623, 9.6, "spirale", "galassia Sombrero"),
    ("NGC 1068", 40.670, -0.013, 14.4, "Seyfert", "neutrini: l'eccesso più forte di IceCube"),
    ("NGC 4151", 182.636, 39.406, 15.8, "Seyfert", "galassia attiva, indizio di neutrini"),
    ("M 87", 187.706, 12.391, 16.5, "AGN", "centro dell'ammasso della Vergine; il suo buco nero è stato fotografato"),
    ("Ammasso della Fornace", 54.621, -35.450, 19.0, "ammasso", "centinaia di galassie"),
    ("Fornax A", 50.674, -37.208, 20.0, "AGN", "radiogalassia"),
    ("Ammasso del Centauro", 192.205, -41.311, 45.0, "ammasso", "verso il Grande Attrattore"),
    ("Ammasso dell'Idra", 159.180, -27.530, 50.0, "ammasso", ""),
    ("Ammasso della Norma", 243.600, -60.900, 68.0, "ammasso", "cuore del Grande Attrattore"),
    ("Ammasso di Perseo", 49.951, 41.512, 75.0, "ammasso", "NGC 1275 al centro"),
    ("Arp 220", 233.738, 23.503, 77.0, "starburst", "due galassie che si fondono"),
    ("Ammasso della Chioma", 194.899, 27.959, 100.0, "ammasso", "migliaia di galassie"),
    ("Mrk 421", 166.114, 38.209, 134.0, "blazar", "blazar visto in raggi gamma TeV"),
    ("Mrk 501", 253.468, 39.760, 150.0, "blazar", "blazar visto in raggi gamma TeV"),
    ("TXS 0506+056", 77.358, 5.693, 1165.0, "blazar", "il blazar del neutrino IceCube-170922A"),   # distanza percorsa dalla luce (z = 0,3365)
]

SORGENTI_NU = ["NGC 1068", "TXS 0506+056", "PKS 1424+240", "GB6 J1542+6129", "NGC 4151", "M 87", "Cen A", "NGC 253"]
# IceCube PRL 124, 051103 (2020), tabella delle sorgenti (ns adattato, p locale)
ICECUBE_2020 = {"NGC 1068": (50.4, "2.9 sigma post-trial (4.2 locale)"), "TXS 0506+056": (12.3, "3.6 locale"),
                "PKS 1424+240": (41.5, "3.7 locale"), "GB6 J1542+6129": (29.7, "3.2 locale")}

FONTI = [
    "Pierre Auger Observatory Open Data, release 3 (2024), DOI 10.5281/zenodo.4487612 (10 % of the events)",
    "Auger catalog of the highest-energy events: ApJS 264, 50 (2023)",
    "IceCube 10-year point-source data 2008-2018: DOI 10.7910/DVN/VKL316, PRL 124, 051103 (2020), arXiv:2101.09836",
    "IceCat-1 alert catalog: DOI 10.7910/DVN/SCRUCD, ApJS 269, 25 (2023)",
]


# ================================================================ geometria
def vettore(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], axis=-1)


def distanza(ra1, dec1, ra2, dec2):
    """Distanza angolare in gradi (anche con array)."""
    ra1, dec1, ra2, dec2 = map(np.radians, (ra1, dec1, ra2, dec2))
    s = np.sin((dec2 - dec1) / 2) ** 2 + np.cos(dec1) * np.cos(dec2) * np.sin((ra2 - ra1) / 2) ** 2
    return np.degrees(2 * np.arcsin(np.sqrt(np.clip(s, 0, 1))))


def eq_gal(ra, dec):
    """Equatoriali J2000 -> galattiche (gradi)."""
    R = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],
                  [0.4941094279, -0.4448296300, 0.7469822445],
                  [-0.8676661490, -0.1980763734, 0.4559837762]])
    v = vettore(np.asarray(ra, float), np.asarray(dec, float)) @ R.T
    l = np.degrees(np.arctan2(v[..., 1], v[..., 0])) % 360
    b = np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1)))
    return l, b


def esposizione_sommers(dec, theta_max, lat=LAT_AUGER, theta_min=0.0):
    """Esposizione relativa (media in RA) di un rivelatore sempre acceso a latitudine lat che accetta
    theta_min <= theta <= theta_max (Sommers, Astropart. Phys. 14, 271, 2001)."""
    dec = np.radians(np.asarray(dec, float))
    l = math.radians(lat)

    def w(tm):
        xi = (math.cos(math.radians(tm)) - math.sin(l) * np.sin(dec)) / (math.cos(l) * np.cos(dec) + 1e-15)
        am = np.where(xi > 1, 0.0, np.where(xi < -1, math.pi, np.arccos(np.clip(xi, -1, 1))))
        return math.cos(l) * np.cos(dec) * np.sin(am) + am * math.sin(l) * np.sin(dec)
    out = w(theta_max) - (w(theta_min) if theta_min > 0 else 0.0)
    return np.clip(out, 0, None)


# ================================================================ lettura dei dati
class Dati:
    """Tutti i dati in array numpy. Tempi in secondi UNIX."""

    def __init__(self):
        self.auger = {}          # "SD1500", "Inclined", "SD750" -> dict di array
        self.esposizione = {}    # nome -> esposizione totale (10 %) e tutti i dati, km^2 sr yr
        self.catalogo = None     # dict di array (eventi piu' energetici)
        self.ibridi = None
        self.icecube = None      # dict di array (stagioni insieme)
        self.icecat = None
        self.fonti_mancanti = []
        self.cartella = None
        self.risposta = None     # aree efficaci e matrici di energia di IceCube (motore_neutrini)
        self.fondo = None

    def riassunto(self):
        r = []
        for k, a in self.auger.items():
            r.append(f"Auger {k}: {len(a['E'])} eventi")
        if self.catalogo is not None:
            r.append(f"catalogo Auger: {len(self.catalogo['E'])} eventi")
        if self.icecube is not None:
            r.append(f"IceCube 10 anni: {len(self.icecube['ra'])} tracce")
        if self.icecat is not None:
            r.append(f"IceCat-1: {len(self.icecat['ra'])} allarmi")
        return "; ".join(r)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def _leggi_csv_testo(testo):
    righe = [r for r in testo.splitlines() if r.strip() and not r.startswith("#")]
    return list(csv.DictReader(righe))


URL = {
    "summary": "https://zenodo.org/records/10488964/files/summary.zip?download=1",
    "sd1500exposure.csv": "https://opendata.auger.org/releases/3/auxiliary/sd1500exposure.csv",
    "sd1500exposureInclined.csv": "https://opendata.auger.org/releases/3/auxiliary/sd1500exposureInclined.csv",
    "sd750exposure.csv": "https://opendata.auger.org/releases/3/auxiliary/sd750exposure.csv",
    "auger_catalogSD.csv": "https://opendata.auger.org/catalog/list/auger_catalogSD.csv",
    "auger_catalogHybrid.csv": "https://opendata.auger.org/catalog/list/auger_catalogHybrid.csv",
    "icecat": "https://dataverse.harvard.edu/api/access/datafile/:persistentId?persistentId=doi:10.7910/DVN/SCRUCD",
}


def _scarica(url, dest, avvisa, timeout=120):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    avvisa(f"scarico {dest.name}…")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dati = r.read()
    tmp = dest.with_name(dest.name + ".parziale")
    tmp.write_bytes(dati)
    tmp.replace(dest)
    return dest


def carica_tutto(cartella=None, avvisa=print, rete=True):
    """Legge i dati dalla cartella della prova di rete (~/Scrivania/Astronomia/Messaggeri).
    I file piccoli di Auger mancanti si scaricano; IceCube va scaricato con la prova di rete."""
    c = Path(cartella or DATI)
    d = Dati()
    d.cartella = c
    # ---------- Auger: riassunto
    zp = c / "auger" / "release_10488964" / "summary.zip"
    if not zp.exists() and rete:
        _scarica(URL["summary"], zp, avvisa)
    if zp.exists():
        with zipfile.ZipFile(zp) as z:
            for n in z.namelist():
                base = Path(n).name
                if n.startswith("__MACOSX") or base.startswith(".") or not base.endswith(".csv"):
                    continue
                righe = _leggi_csv_testo(z.read(n).decode("utf-8", "replace"))
                chiave = base.replace("dataSummary", "").replace(".csv", "")   # SD1500, Inclined, SD750
                a = {k: np.array([_num(r.get(k)) for r in righe]) for k in
                     ("gpstime", "sd_energy", "sd_ra", "sd_dec", "sd_theta", "sd_phi", "sd_l", "sd_b", "sd1500", "sd750")}
                buoni = np.isfinite(a["sd_energy"]) & np.isfinite(a["sd_ra"]) & np.isfinite(a["sd_dec"])
                if chiave == "SD1500":
                    buoni &= a["sd1500"] == 1
                d.auger[chiave] = dict(t=a["gpstime"][buoni] + GPS_UNIX, E=a["sd_energy"][buoni],
                                       ra=a["sd_ra"][buoni], dec=a["sd_dec"][buoni], theta=a["sd_theta"][buoni],
                                       phi=a["sd_phi"][buoni], l=a["sd_l"][buoni], b=a["sd_b"][buoni])
                avvisa(f"Auger {chiave}: {buoni.sum()} eventi")
    else:
        d.fonti_mancanti.append("Auger summary.zip")
    # ---------- esposizione (ultima riga = esposizione totale)
    for nome, chiave in (("sd1500exposure.csv", "SD1500"), ("sd1500exposureInclined.csv", "Inclined"),
                         ("sd750exposure.csv", "SD750")):
        p = c / "auger" / "ausiliari" / nome
        if not p.exists() and rete:
            try:
                _scarica(URL[nome], p, avvisa)
            except Exception as e:  # noqa: BLE001
                avvisa(f"esposizione {nome} non scaricata: {e}")
        if p.exists():
            righe = _leggi_csv_testo(p.read_text("utf-8", "replace"))
            if righe:
                d.esposizione[chiave] = (float(righe[-1]["sd_exposure"]), float(righe[-1]["sd_exposure_all"]))
    # ---------- catalogo degli eventi piu' energetici
    for nome in ("auger_catalogSD.csv", "auger_catalogHybrid.csv"):
        p = c / "auger" / "catalogo" / nome
        if not p.exists() and rete:
            try:
                _scarica(URL[nome], p, avvisa)
            except Exception as e:  # noqa: BLE001
                avvisa(f"{nome} non scaricato: {e}")
    p = c / "auger" / "catalogo" / "auger_catalogSD.csv"
    if p.exists():
        righe = _leggi_csv_testo(p.read_text("utf-8", "replace"))
        d.catalogo = dict(id=np.array([r["id"] for r in righe]),
                          **{k: np.array([_num(r[k]) for r in righe]) for k in
                             ("utctime", "energy", "theta", "phi", "ra", "dec", "multiplicity")})
        d.catalogo["t"] = d.catalogo.pop("utctime")
        d.catalogo["E"] = d.catalogo.pop("energy")
        avvisa(f"catalogo Auger: {len(righe)} eventi da {np.nanmin(d.catalogo['E']):.0f} a "
               f"{np.nanmax(d.catalogo['E']):.0f} EeV")
    p = c / "auger" / "catalogo" / "auger_catalogHybrid.csv"
    if p.exists():
        righe = _leggi_csv_testo(p.read_text("utf-8", "replace"))
        d.ibridi = {k: np.array([_num(r[k]) for r in righe]) for k in ("utctime", "energy", "xmax", "dxmax")}
        d.ibridi["id"] = np.array([r["id"] for r in righe])
    # ---------- IceCube 10 anni
    ev = sorted((c / "icecube_10anni" / "events").glob("*.csv"))
    if ev:
        blocchi, stagioni = [], []
        for i, f in enumerate(ev):
            a = np.loadtxt(f, comments="#", ndmin=2)
            blocchi.append(a)
            stagioni.append(np.full(len(a), i))
        a = np.vstack(blocchi)
        # un evento duplicato noto in IC86-2015 (readme): togliamo i doppioni esatti
        _, unici = np.unique(np.round(a[:, [0, 3, 4]], 6), axis=0, return_index=True)
        unici = np.sort(unici)
        st = np.concatenate(stagioni)[unici]
        a = a[unici]
        d.icecube = dict(t=(a[:, 0] - MJD_UNIX) * 86400, logE=a[:, 1], err=a[:, 2], ra=a[:, 3], dec=a[:, 4],
                         stagione=st, nomi_stagioni=[f.stem.replace("_exp", "") for f in ev])
        avvisa(f"IceCube: {len(a)} tracce in {len(ev)} stagioni (doppioni tolti: {sum(len(b) for b in blocchi) - len(a)})")
    else:
        d.fonti_mancanti.append("IceCube 10 anni (lancia la prova di rete)")
    # ---------- IceCat-1
    p = c / "icecat1" / "IceCube_Gold_Bronze_Tracks.csv"
    if p.exists():
        righe = _leggi_csv_testo(p.read_text("utf-8", "replace"))
        d.icecat = dict(nome=np.array([r["NAME"] for r in righe]), tipo=np.array([r["I3TYPE"] for r in righe]),
                        **{k.lower(): np.array([_num(r[k]) for r in righe]) for k in
                           ("EVENTMJD", "RA", "DEC", "RA_ERR_PLUS", "RA_ERR_MINUS", "DEC_ERR_PLUS", "DEC_ERR_MINUS",
                            "ENERGY", "SIGNAL", "FAR")})
        d.icecat["t"] = (d.icecat["eventmjd"] - MJD_UNIX) * 86400
        d.icecat["veto"] = np.array([r.get("CR_VETO", "").upper() == "TRUE" for r in righe])
        avvisa(f"IceCat-1: {len(righe)} allarmi")
    else:
        d.fonti_mancanti.append("IceCat-1")
    return d


# ================================================================ Auger: dipolo
def eventi_dipolo(d, soglia=8.0):
    """Verticali (theta <= 60) + inclinati (60-80), sopra la soglia (EeV)."""
    parti = []
    for k, tmin, tmax in (("SD1500", 0, 60), ("Inclined", 60, 80)):
        a = d.auger.get(k)
        if a is None:
            continue
        s = a["E"] >= soglia
        parti.append((k, a["ra"][s], a["dec"][s], a["phi"][s], a["theta"][s], tmin, tmax))
    return parti


def esposizione_combinata(parti, dec):
    """Forma dell'esposizione dei due insiemi, pesata con il numero di eventi di ciascuno."""
    griglia = np.linspace(-90, 90, 3601)
    w = np.zeros_like(np.asarray(dec, float))
    for k, ra, de, ph, th, tmin, tmax in parti:
        if len(ra) == 0:
            continue
        g = esposizione_sommers(griglia, tmax, theta_min=tmin)
        norma = np.trapezoid(g * np.cos(np.radians(griglia)), griglia) if hasattr(np, "trapezoid") else \
            np.trapz(g * np.cos(np.radians(griglia)), griglia)
        w = w + len(ra) * esposizione_sommers(dec, tmax, theta_min=tmin) / norma
    return w


def rayleigh(ra, pesi=None):
    ra = np.radians(np.asarray(ra, float))
    w = np.ones_like(ra) if pesi is None else np.asarray(pesi, float)
    n = w.sum()
    a = 2 / n * np.sum(w * np.cos(ra))
    b = 2 / n * np.sum(w * np.sin(ra))
    r = math.hypot(a, b)
    N = len(ra)
    return dict(n=N, r=r, errore=math.sqrt(2 / N), fase=math.degrees(math.atan2(b, a)) % 360,
                p=math.exp(-N * r * r / 4))


def dipolo_auger(d, soglia=8.0):
    """Dipolo 3D a massima verosimiglianza: densita' ~ omega(dec) (1 + d.u).
    L(d) = sum log(1 + d.u_i) - N log(1 + d_z <sin dec>_omega)  (le componenti x, y si mediano a zero in RA)."""
    parti = eventi_dipolo(d, soglia)
    if not parti:
        return None
    ra = np.concatenate([p[1] for p in parti])
    dec = np.concatenate([p[2] for p in parti])
    N = len(ra)
    if N < 20:
        return None
    u = vettore(ra, dec)
    griglia = np.linspace(-90, 90, 3601)
    om = esposizione_combinata(parti, griglia) * np.cos(np.radians(griglia))
    m = float(np.sum(om * np.sin(np.radians(griglia))) / np.sum(om))
    ez = np.array([0, 0, 1.0])

    def logL(dv):
        x = 1 + u @ dv
        if np.any(x <= 0) or 1 + dv[2] * m <= 0:
            return -np.inf
        return np.sum(np.log(x)) - N * math.log(1 + dv[2] * m)
    dv = np.zeros(3)
    for _ in range(50):
        x = 1 + u @ dv
        g = (u / x[:, None]).sum(0) - N * m * ez / (1 + dv[2] * m)
        H = -(u[:, :, None] * u[:, None, :] / (x ** 2)[:, None, None]).sum(0) + N * m * m * np.outer(ez, ez) / (1 + dv[2] * m) ** 2
        passo = np.linalg.solve(H, -g)
        t = 1.0
        while logL(dv + t * passo) < logL(dv) - 1e-9 and t > 1e-4:
            t /= 2
        dv = dv + t * passo
        if np.linalg.norm(t * passo) < 1e-8:
            break
    x = 1 + u @ dv
    H = -(u[:, :, None] * u[:, None, :] / (x ** 2)[:, None, None]).sum(0) + N * m * m * np.outer(ez, ez) / (1 + dv[2] * m) ** 2
    cov = np.linalg.inv(-H)
    amp = float(np.linalg.norm(dv))
    dir_ = dv / amp if amp > 0 else np.array([1.0, 0, 0])
    err_amp = float(math.sqrt(max(0.0, dir_ @ cov @ dir_)))
    ra_d = math.degrees(math.atan2(dv[1], dv[0])) % 360
    dec_d = math.degrees(math.asin(max(-1, min(1, dir_[2]))))
    TS = 2 * (logL(dv) - logL(np.zeros(3)))
    p = _chi2_coda(TS, 3)
    # incertezza sulla direzione: proiezione della covarianza sul piano perpendicolare
    perp = np.linalg.svd(np.eye(3) - np.outer(dir_, dir_))[0][:, :2]
    err_dir = math.degrees(math.sqrt(max(0.0, np.trace(perp.T @ cov @ perp) / 2)) / max(amp, 1e-9))
    l, b = eq_gal(ra_d, dec_d)
    ray = rayleigh(ra)
    # componenti separate per il grafico in RA
    return dict(soglia=soglia, N=N, n_vert=len(parti[0][1]), n_incl=len(parti[1][1]) if len(parti) > 1 else 0,
                d=amp, err_d=err_amp, ra=ra_d, dec=dec_d, err_dir=min(err_dir, 180.0), l=float(l), b=float(b),
                vettore=dv.tolist(), cov=cov.tolist(), TS=TS, p=p, sigma=_sigma_da_p(p), rayleigh=ray,
                sin_medio=m)


def _chi2_coda(x, k):
    """P(chi2_k > x) per k = 1, 2, 3 (forma chiusa)."""
    if x <= 0:
        return 1.0
    if k == 1:
        return math.erfc(math.sqrt(x / 2))
    if k == 2:
        return math.exp(-x / 2)
    if k == 3:
        return math.erfc(math.sqrt(x / 2)) + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)
    raise ValueError(k)


def _sigma_da_p(p):
    """Significativita' gaussiana a una coda equivalente."""
    p = min(max(p, 1e-300), 0.5)
    lo, hi = 0.0, 40.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if 0.5 * math.erfc(mid / math.sqrt(2)) > p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def dipolo_per_soglie(d, soglie=(4.0, 8.0, 16.0, 32.0)):
    return [x for x in (dipolo_auger(d, s) for s in soglie) if x]


def mappa_eccesso(d, soglia=8.0, raggio=45.0, passo=2.0):
    """Mappa lisciata (cerchio di raggio dato) del rapporto osservati/attesi - 1 sulla griglia RA/Dec."""
    parti = eventi_dipolo(d, soglia)
    ra = np.concatenate([p[1] for p in parti])
    dec = np.concatenate([p[2] for p in parti])
    ras = np.arange(passo / 2, 360, passo)
    decs = np.arange(-90 + passo / 2, 90, passo)
    RA, DE = np.meshgrid(ras, decs)
    centri = vettore(RA.ravel(), DE.ravel())
    ev = vettore(ra, dec)
    cosr = math.cos(math.radians(raggio))
    oss = (centri @ ev.T >= cosr).sum(1).astype(float)
    # attesi: esposizione integrata nel cerchio (griglia fine in dec, RA uniforme)
    gd = np.linspace(-89.75, 89.75, 360)
    gra = np.arange(0.5, 360, 1.0)
    GR, GD = np.meshgrid(gra, gd)
    pesi = (esposizione_combinata(parti, GD) * np.cos(np.radians(GD))).ravel()
    pesi = pesi / pesi.sum() * len(ra)
    vg = vettore(GR.ravel(), GD.ravel())
    # l'esposizione non dipende dalla RA: gli attesi dipendono solo dalla declinazione del centro
    att_riga = np.array([((vg @ vettore(0.0, de)) >= cosr) @ pesi for de in decs])
    att = np.repeat(att_riga, len(ras))
    with np.errstate(divide="ignore", invalid="ignore"):
        rap = np.where(att > 25, oss / att - 1, np.nan)
    return dict(ra=ras, dec=decs, eccesso=rap.reshape(RA.shape), oss=oss.reshape(RA.shape),
                att=att.reshape(RA.shape), raggio=raggio, soglia=soglia)


# ================================================================ Auger: spettro
def spettro_auger(d):
    """E^3 J dall'esposizione del 10 % (SD750 sotto 3 EeV, SD1500 verticali sopra 3 EeV)."""
    out = {}
    bordi = 10 ** np.arange(17.0, 20.4, 0.1) / 1e18      # EeV
    for k, emin, emax in (("SD750", 0.1, 3.0), ("SD1500", 3.0, 300.0)):
        a = d.auger.get(k)
        esp = d.esposizione.get(k)
        if a is None or not esp:
            continue
        E = a["E"]
        b = bordi[(bordi >= emin * 0.999) & (bordi <= emax * 1.001)]
        n, _ = np.histogram(E, b)
        dE = np.diff(b) * 1e18                         # eV
        Ec = np.sqrt(b[1:] * b[:-1])                   # EeV
        A = esp[0]                                     # km^2 sr yr (10 %)
        J = n / (dE * A)
        E3J = J * (Ec * 1e18) ** 3
        err_su = np.where(n > 0, (np.sqrt(n + 0.75) + 1) / np.maximum(n, 1), 1.29) * E3J
        err_giu = np.where(n > 0, (n - (n - n ** 0.5 + 0.0)) / np.maximum(n, 1), 0) * E3J
        lim = np.where(n == 0, 1.29 / (dE * A) * (Ec * 1e18) ** 3, np.nan)   # limite 68 % con zero eventi
        out[k] = dict(E=Ec, n=n, J=J, E3J=E3J, err=np.sqrt(np.maximum(n, 1)) / np.maximum(n, 1) * E3J,
                      limite=lim, esposizione=A, bordi=b)
    # adattamento sopra 3 EeV: legge di potenza con caviglia e taglio (Poisson)
    a = d.auger.get("SD1500")
    esp = d.esposizione.get("SD1500")
    if a is not None and esp:
        out["fit"] = _fit_spettro(a["E"][a["E"] >= 3.0], esp[0])
    return out


def _fit_spettro(E, A):
    """J = J0 (E/Ea)^-g1 sotto la caviglia, (E/Ea)^-g2 [1+(Ea/Es)^dg]/[1+(E/Es)^dg] sopra (forma Auger 2020 semplificata)."""
    from scipy.optimize import minimize
    b = 10 ** np.arange(np.log10(3e18), 20.4, 0.05) / 1e18
    n, _ = np.histogram(E, b)

    def modello(p, x):
        lJ0, lEa, g1, g2, lEs, dg = p
        Ea, Es = 10 ** lEa, 10 ** lEs
        sotto = (x / Ea) ** -g1
        sopra = (x / Ea) ** -g2 * (1 + (Ea / Es) ** dg) / (1 + (x / Es) ** dg)
        return 10 ** lJ0 * np.where(x < Ea, sotto, sopra)
    xs = np.exp(np.linspace(0, 1, 9))

    def attesi(p):
        mu = []
        for lo, hi in zip(b[:-1], b[1:]):
            x = np.geomspace(lo, hi, 9)
            mu.append(np.trapezoid(modello(p, x), x * 1e18) if hasattr(np, "trapezoid") else np.trapz(modello(p, x), x * 1e18))
        return np.array(mu) * A

    def nll(p):
        if not (2.0 < p[2] < 4.5 and 1.5 < p[3] < 4.0 and 0.0 < p[1] < 1.6 and 1.0 < p[4] < 2.4 and 0.5 < p[5] < 8):
            return 1e30
        mu = attesi(p)
        mu = np.maximum(mu, 1e-30)
        return float(np.sum(mu - n * np.log(mu)))
    J5 = np.sum(E >= 3) / A / 3e18 / 2.3      # stima iniziale grossolana
    p0 = np.array([math.log10(J5 * (5 / 3) ** -3.3), math.log10(5.0), 3.3, 2.6, math.log10(40.0), 2.5])
    best = None
    for start in (p0, p0 + np.array([0, 0.1, 0, 0.1, 0.1, 0.5]), p0 + np.array([0, -0.1, 0, -0.1, -0.1, 1.0])):
        r = minimize(nll, start, method="Nelder-Mead", options=dict(maxiter=6000, xatol=1e-5, fatol=1e-6))
        if best is None or r.fun < best.fun:
            best = r
    p = best.x
    # errori dalla curvatura numerica
    err = np.full(6, np.nan)
    try:
        h = np.array([0.005, 0.005, 0.01, 0.01, 0.01, 0.05])
        H = np.zeros((6, 6))
        f0 = nll(p)
        for i in range(6):
            for j in range(i, 6):
                ei, ej = np.eye(6)[i] * h[i], np.eye(6)[j] * h[j]
                H[i, j] = H[j, i] = (nll(p + ei + ej) - nll(p + ei - ej) - nll(p - ei + ej) + nll(p - ei - ej)) / (4 * h[i] * h[j])
        cov = np.linalg.inv(H)
        err = np.sqrt(np.clip(np.diag(cov), 0, None))
    except Exception:  # noqa: BLE001
        pass
    Es = 10 ** p[4]
    # E_1/2: dove il taglio dimezza il flusso
    return dict(J0=10 ** p[0], caviglia=10 ** p[1], err_caviglia=10 ** p[1] * math.log(10) * err[1],
                gamma1=p[2], err_gamma1=err[2], gamma2=p[3], err_gamma2=err[3], Es=Es,
                err_Es=Es * math.log(10) * err[4], dgamma=p[5], err_dgamma=err[5],
                gamma_alta=p[3] + p[5], N=int(len(E)), modello=lambda x, p=p: modello(p, np.asarray(x, float)))


# ================================================================ Auger: Centaurus A
def cen_a(d, raggio=27.0, soglia=None, prove=20000, seme=1):
    """Eventi del catalogo (o del 10 % sopra soglia) entro raggio da Cen A, contro l'isotropia pesata con l'esposizione."""
    cat = d.catalogo
    if cat is None:
        return None
    E = cat["E"]
    s = np.isfinite(cat["ra"]) & (E >= (soglia or 0))
    ra, dec, th = cat["ra"][s], cat["dec"][s], cat["theta"][s]
    N = int(s.sum())
    cen = next(g for g in GALASSIE if g[0] == "Cen A")
    dist = distanza(ra, dec, cen[1], cen[2])
    oss = int((dist <= raggio).sum())
    # frazione attesa: esposizione theta <= 80 (il catalogo arriva a 80 gradi)
    gd = np.linspace(-89.9, 89.9, 1799)
    gra = np.arange(0.25, 360, 0.5)
    GR, GD = np.meshgrid(gra, gd)
    w = esposizione_sommers(GD, 80.0) * np.cos(np.radians(GD))
    dentro = distanza(GR, GD, cen[1], cen[2]) <= raggio
    f = float(w[dentro].sum() / w.sum())
    att = N * f
    # probabilita' binomiale di avere >= oss
    from math import comb
    p = sum(comb(N, k) * f ** k * (1 - f) ** (N - k) for k in range(oss, N + 1))
    # scansione dei raggi (per il grafico)
    raggi = np.arange(5, 61, 1.0)
    curva = []
    for rr in raggi:
        dd = distanza(GR, GD, cen[1], cen[2]) <= rr
        ff = float(w[dd].sum() / w.sum())
        oo = int((dist <= rr).sum())
        curva.append((rr, oo, N * ff))
    return dict(N=N, raggio=raggio, oss=oss, att=att, frazione=f, p=p, sigma=_sigma_da_p(p),
                curva=np.array(curva), Emin=float(np.nanmin(E[s])), ra=ra, dec=dec, E=E[s], dist=dist)


# ================================================================ IceCube: sorgenti
def _pdf_fondo(dec_ev):
    """Densita' di fondo per steradiante in funzione di sin(dec), dagli eventi stessi (uniforme in RA)."""
    sd = np.sin(np.radians(dec_ev))
    bordi = np.linspace(-1, 1, 201)
    h, _ = np.histogram(sd, bordi)
    h = h.astype(float)
    # liscio con media mobile di 5 bin
    k = np.ones(5) / 5
    h = np.convolve(np.pad(h, 2, mode="edge"), k, mode="valid")
    dens = h / (len(sd) * np.diff(bordi) * 2 * math.pi)          # per steradiante
    return bordi, dens


def sorgente_icecube(ic, ra0, dec0, bordi=None, dens=None, finestra=8.0, e_min=None, N_tot=None):
    """Verosimiglianza spaziale (senza termine di energia): L = prod[ns/N S_i + (1-ns/N) B_i].
    Restituisce ns, TS e una significativita' locale approssimata sqrt(TS)."""
    sel = np.ones(len(ic["ra"]), bool) if e_min is None else ic["logE"] >= e_min
    ra, dec, err = ic["ra"][sel], ic["dec"][sel], ic["err"][sel]
    N = N_tot or len(ra)
    if bordi is None:
        bordi, dens = _pdf_fondo(dec)
    idx = np.where(np.abs(dec - dec0) <= finestra)[0]
    dist = distanza(ra[idx], dec[idx], ra0, dec0)
    idx = idx[dist <= finestra]
    psi = np.radians(dist[dist <= finestra])
    sig = np.radians(np.maximum(err[idx], 0.2))
    S = np.exp(-psi ** 2 / (2 * sig ** 2)) / (2 * math.pi * sig ** 2)
    B = dens[np.clip(np.searchsorted(bordi, np.sin(np.radians(dec[idx]))) - 1, 0, len(dens) - 1)]
    Nfuori = N - len(idx)

    def lnL(ns):
        return float(np.sum(np.log(ns / N * S + (1 - ns / N) * B)) + Nfuori * math.log(1 - ns / N))
    # massimo in ns >= 0 (Newton con limite)
    ns = 0.0
    for _ in range(100):
        den = ns / N * S + (1 - ns / N) * B
        g = np.sum((S - B) / N / den) - Nfuori / (N - ns)
        h = -np.sum(((S - B) / N / den) ** 2) - Nfuori / (N - ns) ** 2
        nuovo = max(0.0, ns - g / h)
        if abs(nuovo - ns) < 1e-6:
            ns = nuovo
            break
        ns = nuovo
    TS = max(0.0, 2 * (lnL(ns) - lnL(0.0)))
    # conteggio semplice entro 1 grado
    entro1 = int((dist <= 1.0).sum())
    banda = np.abs(dec - dec0) <= 1.0          # (con N_tot il conteggio di banda resta giusto: la banda sta nel sottoinsieme)
    lo, hi = max(-90, dec0 - 1), min(90, dec0 + 1)
    att1 = banda.sum() * (2 * math.pi * (1 - math.cos(math.radians(1)))) / (
        2 * math.pi * (math.sin(math.radians(hi)) - math.sin(math.radians(lo))))
    p = 0.5 * _chi2_coda(TS, 1) if TS > 0 else 0.5
    return dict(ns=ns, TS=TS, sigma=math.sqrt(TS), p=p, entro1=entro1, atteso1=float(att1), N=N)


def sorgenti_icecube(d, nomi=SORGENTI_NU):
    ic = d.icecube
    if ic is None:
        return []
    bordi, dens = _pdf_fondo(ic["dec"])
    out = []
    for nome in nomi:
        g = next(x for x in GALASSIE if x[0] == nome)
        r = sorgente_icecube(ic, g[1], g[2], bordi, dens)
        r.update(nome=nome, ra=g[1], dec=g[2], tipo=g[4])
        pub = ICECUBE_2020.get(nome)
        r["pubblicato"] = pub
        out.append(r)
    return out


def mappa_neutrini(d, ra0, dec0, mezzo=6.0, passo=0.25):
    """TS su una griglia attorno a una sorgente (per il grafico «Neutrini»)."""
    ic = d.icecube
    bordi, dens = _pdf_fondo(ic["dec"])
    N = len(ic["ra"])
    s = np.abs(ic["dec"] - dec0) <= mezzo + 5
    sub = {k: ic[k][s] for k in ("ra", "dec", "err", "logE")}
    ras = np.arange(-mezzo, mezzo + 1e-9, passo)
    decs = np.arange(-mezzo, mezzo + 1e-9, passo)
    TS = np.zeros((len(decs), len(ras)))
    cd = math.cos(math.radians(dec0))
    for i, dd in enumerate(decs):
        for j, dr in enumerate(ras):
            TS[i, j] = sorgente_icecube(sub, (ra0 + dr / max(cd, 0.05)) % 360, dec0 + dd, bordi, dens, finestra=4.0,
                                        N_tot=N)["TS"]
    return dict(dra=ras, ddec=decs, TS=TS, ra0=ra0, dec0=dec0)


# ================================================================ tutto insieme
def calcola_tutto(d, avvisa=print, soglia=8.0, con_mappa_nu=True):
    ris = {}
    t0 = time.time()
    if d.auger:
        avvisa(f"dipolo di Auger sopra {soglia:g} EeV…")
        ris["dipolo"] = dipolo_auger(d, soglia)
        ris["dipoli"] = dipolo_per_soglie(d)
        avvisa("mappa dell'eccesso (cerchi di 45 gradi)…")
        ris["mappa"] = mappa_eccesso(d, soglia)
        avvisa("spettro di energia…")
        ris["spettro"] = spettro_auger(d)
    if d.catalogo is not None:
        avvisa("Centaurus A (catalogo degli eventi piu' energetici)…")
        ris["cena"] = cen_a(d)
    if d.icecube is not None:
        avvisa("neutrini: verosimiglianza alle sorgenti note…")
        ris["sorgenti"] = sorgenti_icecube(d)
        if con_mappa_nu:
            avvisa("neutrini: mappa attorno a NGC 1068…")
            g = next(x for x in GALASSIE if x[0] == "NGC 1068")
            ris["mappa_nu"] = mappa_neutrini(d, g[1], g[2])
        risposta_neutrini(d, avvisa)
        if d.risposta is not None:
            ris["nu_energia"] = mn.sorgenti_con_energia(d.risposta, d.fondo, d.icecube, GALASSIE, SORGENTI_NU, avvisa)
    avvisa(f"calcoli finiti in {time.time() - t0:.1f} s")
    return ris


def risposta_neutrini(d, avvisa=print):
    """Carica (una volta) aree efficaci e matrici di energia; senza le matrici resta la verosimiglianza delle sole direzioni."""
    if d.risposta is not None or d.icecube is None:
        return d.risposta
    c = Path(d.cartella) / "icecube_10anni"
    try:
        R = mn.carica_risposta(c, avvisa)
    except Exception as e:  # noqa: BLE001
        avvisa(f"risposta di IceCube non letta: {e}")
        return None
    ok, mancano = mn.risposta_completa(R, d.icecube["nomi_stagioni"])
    if not ok:
        avvisa("mancano le matrici di risoluzione IceCube (" + ", ".join(mancano) + "): lancia la prova di rete con --con-smearing")
        if "matrici di energia IceCube" not in d.fonti_mancanti:
            d.fonti_mancanti.append("matrici di energia IceCube")
        return None
    d.risposta, d.fondo = R, mn.Fondo(d.icecube)
    return R


def scansione_nord(d, avvisa=print, fermo=None):
    if risposta_neutrini(d, avvisa) is None:
        return None
    return mn.scansione_nord(d.risposta, d.fondo, d.icecube, avvisa, fermo=fermo)


def nome_vicino(ra, dec, raggio=3.0):
    return mn.nome_vicino(ra, dec, GALASSIE + [(u[0], u[1], u[2]) for u in UNIVERSO], raggio)


def testo_risultati(d, ris, lingua="it"):
    it = lingua == "it"
    r = []
    dp = ris.get("dipolo")
    if dp:
        if it:
            r.append(f"Dipolo di Auger sopra {dp['soglia']:g} EeV ({dp['N']} eventi del 10 %: {dp['n_vert']} verticali + "
                     f"{dp['n_incl']} inclinati): ampiezza {100 * dp['d']:.1f} ± {100 * dp['err_d']:.1f} %, verso "
                     f"RA {dp['ra']:.0f}°, Dec {dp['dec']:.0f}° (± {dp['err_dir']:.0f}°), "
                     + (f"{dp['sigma']:.1f} sigma. " if dp['sigma'] >= 1 else "non significativo con il solo 10 % dei dati. ")
                     + "Pubblicato con tutti i dati: 6,5 % verso RA 100°, Dec −24° (5,2 sigma).")
        else:
            r.append(f"Auger dipole above {dp['soglia']:g} EeV ({dp['N']} events of the 10 % sample): amplitude "
                     f"{100 * dp['d']:.1f} ± {100 * dp['err_d']:.1f} %, towards RA {dp['ra']:.0f}°, Dec {dp['dec']:.0f}° "
                     f"(± {dp['err_dir']:.0f}°), {dp['sigma']:.1f} sigma. Published with all data: 6.5 % towards "
                     f"RA 100°, Dec −24°.")
    sp = (ris.get("spettro") or {}).get("fit")
    if sp:
        if it:
            r.append(f"Spettro: caviglia a {sp['caviglia']:.1f} ± {sp['err_caviglia']:.1f} EeV (pubblicato 5,0), pendenza "
                     f"{sp['gamma1']:.2f} sotto e {sp['gamma2']:.2f} sopra (pubblicato 3,29 e 2,51), taglio verso "
                     f"{sp['Es']:.0f} EeV (energia di dimezzamento; pubblicata 23).")
        else:
            r.append(f"Spectrum: ankle at {sp['caviglia']:.1f} ± {sp['err_caviglia']:.1f} EeV (published 5.0), index "
                     f"{sp['gamma1']:.2f} below and {sp['gamma2']:.2f} above (published 3.29, 2.51), suppression "
                     f"towards {sp['Es']:.0f} EeV (half-flux energy; published 22.7).")
    ca = ris.get("cena")
    if ca:
        if it:
            r.append(f"Centaurus A: {ca['oss']} dei {ca['N']} eventi più energetici (≥ {ca['Emin']:.0f} EeV) entro "
                     f"{ca['raggio']:.0f}°, ne aspetteremmo {ca['att']:.1f} se il cielo fosse uniforme "
                     f"({ca['sigma']:.1f} sigma, senza contare i tentativi).")
        else:
            r.append(f"Centaurus A: {ca['oss']} of the {ca['N']} highest-energy events (≥ {ca['Emin']:.0f} EeV) within "
                     f"{ca['raggio']:.0f}°, {ca['att']:.1f} expected for isotropy ({ca['sigma']:.1f} sigma pre-trial).")
    for s in (ris.get("nu_energia") or [])[:5]:
        g20 = f", IceCube 2020: γ {s['gamma_2020']}" if s.get("gamma_2020") else ""
        if it:
            r.append(f"Neutrini con l'energia da {s['nome']}: ns = {s['ns']:.1f}, γ = {s['gamma']:.2f}, TS = {s['TS']:.1f} "
                     f"(circa {s['sigma']:.1f} sigma locali{g20})")
        else:
            r.append(f"Neutrinos with energy from {s['nome']}: n_s = {s['ns']:.1f}, γ = {s['gamma']:.2f}, TS = {s['TS']:.1f} "
                     f"(≈ {s['sigma']:.1f} sigma local{g20})")
    sc = ris.get("scansione")
    if sc and sc["caldi"]:
        c = sc["caldi"][0]
        v = nome_vicino(c["ra"], c["dec"])
        dove = f", a {v[1]:.1f}° da {v[0]}" if v else ""
        if it:
            r.append(f"Scansione del cielo Nord: il punto più caldo è a RA {c['ra']:.1f}°, Dec {c['dec']:+.1f}°{dove} "
                     f"(TS {c['TS']:.1f}, ns {c['ns']:.0f}, γ {c['gamma']:.1f}); IceCube 2020 lo trovò a 0,35° da NGC 1068.")
        else:
            r.append(f"Northern sky scan: hottest spot at RA {c['ra']:.1f}°, Dec {c['dec']:+.1f}°{dove} "
                     f"(TS {c['TS']:.1f}, n_s {c['ns']:.0f}, γ {c['gamma']:.1f}); IceCube 2020 found it 0.35° from NGC 1068.")
    for s in ris.get("sorgenti", [])[:4]:
        if it:
            r.append(f"Neutrini da {s['nome']}: ns = {s['ns']:.1f}, TS = {s['TS']:.1f} (circa {s['sigma']:.1f} sigma locali, "
                     f"solo direzioni)" + (f"; IceCube 2020: ns = {s['pubblicato'][0]}" if s.get("pubblicato") else ""))
        else:
            r.append(f"Neutrinos from {s['nome']}: ns = {s['ns']:.1f}, TS = {s['TS']:.1f} (≈ {s['sigma']:.1f} sigma local, "
                     f"directions only)" + (f"; IceCube 2020: ns = {s['pubblicato'][0]}" if s.get("pubblicato") else ""))
    return "\n".join(r)


# ================================================================ esportazione per la pagina
def esporta_pagina(d, ris, cartella, soglia_auger=4.0, logE_nord=4.3, logE_sud=5.9):
    """Scrive dati_pioggia.js (variabile DATI_PIOGGIA) accanto alla pagina."""
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    ev = []      # [t, ra, dec, energia_log10_eV, tipo]  tipo: 0 Auger 10 %, 1 Auger catalogo, 2 IceCube, 3 IceCat-1
    visti = set()
    if d.catalogo is not None:
        c = d.catalogo
        for t, ra, de, E in zip(c["t"], c["ra"], c["dec"], c["E"]):
            if np.isfinite(t):
                ev.append([float(t), float(ra), float(de), math.log10(E * 1e18), 1])
                visti.add(int(round(t)))
    for k in ("SD1500", "Inclined"):
        a = d.auger.get(k)
        if a is None:
            continue
        s = a["E"] >= soglia_auger
        for t, ra, de, E in zip(a["t"][s], a["ra"][s], a["dec"][s], a["E"][s]):
            if any(abs(int(round(t)) - v) <= 1 for v in (visti if E >= 40 else ())):
                continue                                   # gia' nel catalogo
            ev.append([float(t), float(ra), float(de), math.log10(E * 1e18), 0])
    if d.icecube is not None:
        ic = d.icecube
        s = np.where(ic["dec"] > -5, ic["logE"] >= logE_nord, ic["logE"] >= logE_sud)
        for t, ra, de, lE in zip(ic["t"][s], ic["ra"][s], ic["dec"][s], ic["logE"][s]):
            ev.append([float(t), float(ra), float(de), float(lE) + 9, 2])
    if d.icecat is not None:
        c = d.icecat
        for t, ra, de, E, sg, veto in zip(c["t"], c["ra"], c["dec"], c["energy"], c["signal"], c["veto"]):
            if np.isfinite(t) and np.isfinite(ra):
                ev.append([float(t), float(ra), float(de), math.log10(max(E, 1) * 1e12), 3, round(float(sg), 2)])
    ev.sort(key=lambda x: x[0])
    for e in ev:
        e[0] = round(e[0])
        e[1] = round(e[1], 2)
        e[2] = round(e[2], 2)
        e[3] = round(e[3], 2)
    # esposizione relativa di Auger per riga di declinazione (per la mappa lisciata nella pagina)
    decs = np.arange(-89.5, 90, 1.0)
    parti = eventi_dipolo(d, soglia_auger) if d.auger else []
    espo = esposizione_combinata(parti, decs) if parti else esposizione_sommers(decs, 80.0)
    espo = espo / max(espo.max(), 1e-12)
    dp = ris.get("dipolo") or {}
    info = dict(
        versione=VERSIONE, creato=time.strftime("%Y-%m-%d %H:%M"),
        galassie=[dict(nome=g[0], ra=g[1], dec=g[2], dist=g[3], tipo=g[4], testo=g[5]) for g in GALASSIE],
        esposizione=[round(float(x), 4) for x in espo],
        dipolo=dict(ra=dp.get("ra"), dec=dp.get("dec"), d=dp.get("d"), err=dp.get("err_d"), soglia=dp.get("soglia"),
                    sigma=dp.get("sigma"), N=dp.get("N")) if dp else None,
        dipolo_pubblicato=dict(ra=AUGER_2017["ra"], dec=AUGER_2017["dec"], d=AUGER_2017["d"]),
        cena=dict(oss=ris["cena"]["oss"], att=round(ris["cena"]["att"], 1), N=ris["cena"]["N"]) if ris.get("cena") else None,
        sorgenti=[dict(nome=s["nome"], ns=round(s["ns"], 1), TS=round(s["TS"], 1)) for s in ris.get("sorgenti", [])],
        nu_energia=[dict(nome=s["nome"], ns=round(s["ns"], 1), TS=round(s["TS"], 1), gamma=round(s["gamma"], 2))
                    for s in (ris.get("nu_energia") or [])],
        caldi=[dict(ra=round(c["ra"], 2), dec=round(c["dec"], 2), TS=round(c["TS"], 1), ns=round(c["ns"], 1), gamma=round(c["gamma"], 2))
               for c in ((ris.get("scansione") or {}).get("caldi") or [])],
        soglie=dict(auger_EeV=soglia_auger, icecube_nord_logE=logE_nord, icecube_sud_logE=logE_sud),
        catalogo=_catalogo_per_pagine(d), icecat=_icecat_per_pagine(d),
        universo=[dict(nome=g[0], ra=g[1], dec=g[2], dist=g[3], tipo=g[4], testo=g[5]) for g in UNIVERSO],
        fonti=FONTI, firma=FIRMA,
    )
    js = ("// Messaggeri dal cosmo – dati per «La pioggia dal cosmo» – " + FIRMA + "\n"
          "// eventi: [tempo UNIX, RA, Dec, log10(E/eV), tipo (0 Auger 10%, 1 Auger catalogo, 2 IceCube, 3 IceCat-1), signalness]\n"
          "var DATI_PIOGGIA = " + json.dumps(dict(info=info, eventi=ev), separators=(",", ":")) + ";\n")
    p = cartella / "dati_pioggia.js"
    p.write_text(js, encoding="utf-8")
    return p, len(ev)


def _catalogo_per_pagine(d):
    """Eventi del catalogo Auger con tutto quello che serve allo sciame (Xmax dagli eventi ibridi, se c'è)."""
    c = d.catalogo
    if c is None:
        return []
    xmax = {}
    if d.ibridi is not None:
        for i, x in zip(d.ibridi["id"], d.ibridi["xmax"]):
            if np.isfinite(x):
                xmax.setdefault(str(i), []).append(float(x))
    out = []
    for k in range(len(c["E"])):
        if not np.isfinite(c["t"][k]):
            continue
        idv = str(c["id"][k])
        out.append(dict(id=idv, t=int(c["t"][k]), E=float(c["E"][k]), theta=float(c["theta"][k]), phi=float(c["phi"][k]),
                        ra=float(c["ra"][k]), dec=float(c["dec"][k]), n=int(c["multiplicity"][k]) if np.isfinite(c["multiplicity"][k]) else None,
                        xmax=round(float(np.mean(xmax[idv])), 1) if idv in xmax else None))
    out.sort(key=lambda e: -e["E"])
    return out


def _icecat_per_pagine(d):
    c = d.icecat
    if c is None:
        return []
    out = []
    for k in range(len(c["ra"])):
        if not (np.isfinite(c["ra"][k]) and np.isfinite(c["t"][k])):
            continue
        out.append(dict(nome=str(c["nome"][k]), t=int(round(c["t"][k])), ra=float(c["ra"][k]), dec=float(c["dec"][k]),
                        E=float(c["energy"][k]) if np.isfinite(c["energy"][k]) else None,
                        s=round(float(c["signal"][k]), 3) if np.isfinite(c["signal"][k]) else None, tipo=str(c["tipo"][k])))
    return out


PAGINE = ("pioggia.html", "sciame.html", "viaggio.html")


def prepara_pagine(d, ris, cartella, sorgenti):
    """Scrive dati_pioggia.js e copia le tre pagine (pioggia, sciame, viaggio) accanto. sorgenti: cartella delle pagine."""
    cartella = Path(cartella)
    p, n = esporta_pagina(d, ris, cartella)
    for nome in PAGINE:
        src = Path(sorgenti) / nome
        if src.exists():
            (cartella / nome).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return cartella / "pioggia.html", n


def prepara_pagina(d, ris, cartella, sorgente_html):
    """Copia la pagina accanto ai dati e restituisce il percorso di pioggia.html."""
    cartella = Path(cartella)
    p, n = esporta_pagina(d, ris, cartella)
    html = Path(sorgente_html).read_text(encoding="utf-8")
    dest = cartella / "pioggia.html"
    dest.write_text(html, encoding="utf-8")
    return dest, n


# ================================================================ grafici (matplotlib, in inglese)
def _mollweide_x(ra):
    """RA in gradi -> longitudine per l'asse mollweide con RA che cresce verso sinistra (come in cielo)."""
    x = np.radians(np.asarray(ra, float))
    x = np.where(x > math.pi, x - 2 * math.pi, x)
    return -x


def _griglia_mollweide(ax):
    ax.grid(True, color="#94a3b8", alpha=0.35, lw=0.5)
    ticks = np.radians(np.arange(-150, 181, 30))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(round(-math.degrees(t))) % 360}°" for t in ticks], fontsize="x-small", color="#475569")
    ax.tick_params(axis="y", labelsize="x-small")


def _linea_cielo(ax, ra, dec, **kw):
    """Disegna una linea in RA/Dec sulla mollweide spezzandola dove salta da un bordo all'altro."""
    x = _mollweide_x(np.asarray(ra) % 360)
    y = np.radians(dec)
    salti = np.where(np.abs(np.diff(x)) > math.pi)[0] + 1
    for sx, sy in zip(np.split(x, salti), np.split(y, salti)):
        ax.plot(sx, sy, **kw)


def _cerchio(ra0, dec0, raggio, n=360):
    """Punti (RA, Dec) di un cerchio vero sulla sfera."""
    c = vettore(ra0, dec0)
    a1 = np.cross(c, [0, 0, 1.0]) if abs(c[2]) < 0.999 else np.array([1.0, 0, 0])
    a1 /= np.linalg.norm(a1)
    a2 = np.cross(c, a1)
    t = np.linspace(0, 2 * math.pi, n)
    r = math.radians(raggio)
    pts = np.outer(np.full_like(t, math.cos(r)), c) + math.sin(r) * (np.outer(np.cos(t), a1) + np.outer(np.sin(t), a2))
    return np.degrees(np.arctan2(pts[:, 1], pts[:, 0])) % 360, np.degrees(np.arcsin(np.clip(pts[:, 2], -1, 1)))


def _piano_galattico(ax, **kw):
    l = np.linspace(0, 360, 721)
    R = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],
                  [0.4941094279, -0.4448296300, 0.7469822445],
                  [-0.8676661490, -0.1980763734, 0.4559837762]])
    v = vettore(l, np.zeros_like(l)) @ R            # galattiche -> equatoriali (matrice inversa = trasposta)
    ra = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360
    dec = np.degrees(np.arcsin(v[:, 2]))
    _linea_cielo(ax, ra, dec, **kw)
    gc_ra, gc_dec = 266.405, -28.936
    ax.plot(_mollweide_x(gc_ra), math.radians(gc_dec), "*", color=kw.get("color", "k"), ms=7)


def disegna_dipolo(fig, d, ris):
    m, dp = ris.get("mappa"), ris.get("dipolo")
    if not m or not dp:
        fig.text(0.5, 0.5, "Auger data missing", ha="center")
        return
    ax = fig.add_subplot(111, projection="mollweide")
    RA, DE = np.meshgrid(m["ra"], m["dec"])
    x = _mollweide_x(RA)
    ordine = np.argsort(x[0])
    Z = 100 * m["eccesso"][:, ordine]
    lim = np.nanmax(np.abs(Z)) if np.isfinite(Z).any() else 10
    lim = max(5.0, min(lim, 40))
    pc = ax.pcolormesh(x[:, ordine], np.radians(DE[:, ordine]), Z, cmap="RdBu_r", vmin=-lim, vmax=lim, shading="auto")
    cb = fig.colorbar(pc, ax=ax, orientation="horizontal", fraction=0.05, pad=0.08, shrink=0.6)
    cb.set_label(f"excess over isotropy within {m['raggio']:.0f}° (%)", fontsize="small")
    _griglia_mollweide(ax)
    _piano_galattico(ax, color="#334155", lw=0.9, alpha=0.8)
    ax.plot(_mollweide_x(dp["ra"]), math.radians(dp["dec"]), "o", ms=11, mfc="none", mec="#0f172a", mew=2,
            label=f"this work: {100 * dp['d']:.1f} ± {100 * dp['err_d']:.1f} %")
    ax.plot(_mollweide_x(AUGER_2017["ra"]), math.radians(AUGER_2017["dec"]), "x", ms=11, color="#b45309", mew=2.5,
            label="Auger 2017 (all data): 6.5 %")
    if dp["err_dir"] < 40:                       # cerchio di incertezza (solo se ha senso)
        _linea_cielo(ax, *_cerchio(dp["ra"], dp["dec"], dp["err_dir"]), ls=":", color="#0f172a", lw=1)
    ax.set_title(f"Auger arrival directions above {dp['soglia']:g} EeV – {dp['N']} events (10 % open data), "
                 f"dipole {dp['sigma']:.1f} σ", fontsize="medium", pad=14)
    ax.legend(loc="lower left", fontsize="x-small", bbox_to_anchor=(0.0, -0.02), framealpha=0.85)


def disegna_dipolo_soglie(fig, d, ris):
    dps = ris.get("dipoli") or []
    ax = fig.add_subplot(121)
    if dps:
        E = [x["soglia"] for x in dps]
        ax.errorbar(E, [100 * x["d"] for x in dps], yerr=[100 * x["err_d"] for x in dps], fmt="o", color="#1d4ed8",
                    capsize=3, label="this work (10 %)")
        for x in dps:
            ax.annotate(f"N={x['N']}", (x["soglia"], 100 * x["d"]), textcoords="offset points", xytext=(6, 4),
                        fontsize="x-small", color="#475569")
    ax.errorbar([8], [6.5], yerr=[[0.9], [1.3]], fmt="s", color="#b45309", capsize=3, label="Auger 2017 (all data)")
    ax.set_xscale("log")
    ax.set_ylim(0, min(60, ax.get_ylim()[1]))
    ax.set_xlabel("energy threshold (EeV)")
    ax.set_ylabel("dipole amplitude (%)")
    ax.set_title("Dipole vs energy", fontsize="medium")
    ax.legend(fontsize="x-small")
    ax2 = fig.add_subplot(122)
    dp = ris.get("dipolo")
    if dp:
        parti = eventi_dipolo(d, dp["soglia"])
        ra = np.concatenate([p[1] for p in parti])
        n, b = np.histogram(ra, np.linspace(0, 360, 13))
        c = 0.5 * (b[1:] + b[:-1])
        ax2.errorbar(c, n / n.mean(), yerr=np.sqrt(n) / n.mean(), fmt="o", color="#1d4ed8", label="events / mean")
        x = np.linspace(0, 360, 361)
        ry = dp["rayleigh"]
        ax2.plot(x, 1 + ry["r"] * np.cos(np.radians(x - ry["fase"])), color="#1d4ed8", lw=1.5,
                 label=f"first harmonic: r = {100 * ry['r']:.1f} %, phase {ry['fase']:.0f}°")
        ax2.plot(x, 1 + AUGER_2017["r_ra"] * np.cos(np.radians(x - AUGER_2017["fase"])), color="#b45309", ls="--",
                 lw=1.5, label="Auger 2017: 4.7 %, 100°")
        ax2.set_xlim(0, 360)
        ax2.set_xticks(range(0, 361, 60))
        ax2.set_xlabel("right ascension (°)")
        ax2.set_ylabel("relative rate")
        ax2.set_title(f"Rayleigh analysis in RA (E ≥ {dp['soglia']:g} EeV)", fontsize="medium")
        ax2.legend(fontsize="x-small", loc="lower right")


def disegna_spettro(fig, d, ris):
    sp = ris.get("spettro") or {}
    ax = fig.add_subplot(111)
    colori = {"SD750": "#7c3aed", "SD1500": "#1d4ed8"}
    nomi = {"SD750": "SD-750 (dense array)", "SD1500": "SD-1500 vertical"}
    for k in ("SD750", "SD1500"):
        s = sp.get(k)
        if not s:
            continue
        ok = s["n"] > 0
        ax.errorbar(s["E"][ok] * 1e18, s["E3J"][ok], yerr=s["err"][ok], fmt="o", ms=4, color=colori[k], capsize=2,
                    label=f"{nomi[k]}: {int(s['n'].sum())} events, exposure {s['esposizione']:.0f} km² sr yr (10 %)")
        lim = np.isfinite(s["limite"])
        if lim.any():
            ax.plot(s["E"][lim] * 1e18, s["limite"][lim], "v", color=colori[k], ms=5, alpha=0.6)
    f = sp.get("fit")
    if f:
        x = np.geomspace(3, 200, 200)
        ax.plot(x * 1e18, f["modello"](x) * (x * 1e18) ** 3, color="#0f172a", lw=1.6,
                label=f"fit: ankle {f['caviglia']:.1f} EeV, γ {f['gamma1']:.2f} → {f['gamma2']:.2f}, "
                      f"E½ {f['Es']:.0f} EeV")
        for E in (f["caviglia"], f["Es"]):
            ax.axvline(E * 1e18, color="#64748b", ls=":", lw=1)
    ax.axvline(5.0e18, color="#b45309", ls="--", lw=1, alpha=0.7, label="Auger (all data): ankle 5.0 EeV, E½ 22.7 EeV")
    ax.axvline(22.7e18, color="#b45309", ls="--", lw=1, alpha=0.7)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("energy (eV)")
    ax.set_ylabel("E³ J(E)  (eV² km⁻² sr⁻¹ yr⁻¹)")
    ax.set_title("Cosmic-ray energy spectrum from the Auger open data", fontsize="medium")
    ax.legend(fontsize="x-small", loc="lower left")
    ax.grid(True, which="both", alpha=0.2)


def disegna_cena(fig, d, ris):
    ca = ris.get("cena")
    if not ca:
        fig.text(0.5, 0.5, "Auger catalog missing", ha="center")
        return
    gs = fig.add_gridspec(1, 3)
    ax = fig.add_subplot(gs[0, :2], projection="mollweide")
    _griglia_mollweide(ax)
    _piano_galattico(ax, color="#64748b", lw=0.8, alpha=0.7)
    sc = ax.scatter(_mollweide_x(ca["ra"]), np.radians(ca["dec"]), c=ca["E"], s=12 + (ca["E"] - ca["E"].min()) * 0.8,
                    cmap="plasma", edgecolor="k", linewidth=0.3, zorder=3)
    fig.colorbar(sc, ax=ax, orientation="horizontal", fraction=0.05, pad=0.08, shrink=0.6).set_label("energy (EeV)",
                                                                                                     fontsize="small")
    cen = next(g for g in GALASSIE if g[0] == "Cen A")
    _linea_cielo(ax, *_cerchio(cen[1], cen[2], ca["raggio"]), color="#dc2626", lw=1.2)
    for g in GALASSIE:
        if g[3] < 25:
            ax.plot(_mollweide_x(g[1]), math.radians(g[2]), "+", color="#059669", ms=7)
            ax.text(_mollweide_x(g[1]) + 0.05, math.radians(g[2]) + 0.04, g[0], fontsize="xx-small", color="#065f46")
    ax.set_title(f"The {ca['N']} highest-energy Auger events (≥ {ca['Emin']:.0f} EeV)", fontsize="medium")
    ax2 = fig.add_subplot(gs[0, 2])
    cu = ca["curva"]
    ax2.plot(cu[:, 0], cu[:, 1], "o-", ms=3, color="#dc2626", label="observed")
    ax2.plot(cu[:, 0], cu[:, 2], "--", color="#475569", label="isotropy")
    ax2.axvline(ca["raggio"], color="#94a3b8", ls=":")
    ax2.set_xlabel("radius around Cen A (°)")
    ax2.set_ylabel("events")
    ax2.set_title(f"{ca['oss']} vs {ca['att']:.1f} within {ca['raggio']:.0f}° ({ca['sigma']:.1f} σ pre-trial)",
                  fontsize="small")
    ax2.legend(fontsize="x-small")


def disegna_neutrini(fig, d, ris):
    srg = ris.get("sorgenti") or []
    mn = ris.get("mappa_nu")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.1, 1])
    ax = fig.add_subplot(gs[0, 0])
    if mn is not None:
        cd = math.cos(math.radians(mn["dec0"]))
        X = mn["ra0"] + mn["dra"] / cd
        Y = mn["dec0"] + mn["ddec"]
        im = ax.pcolormesh(X, Y, mn["TS"], cmap="magma", shading="auto")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02).set_label("TS (directions only)", fontsize="small")
        ic = d.icecube
        vic = (np.abs(ic["dec"] - mn["dec0"]) < 6) & (distanza(ic["ra"], ic["dec"], mn["ra0"], mn["dec0"]) < 6)
        alto = vic & (ic["logE"] >= 4.0)
        ax.scatter(ic["ra"][alto], ic["dec"][alto], s=4 + 6 * (ic["logE"][alto] - 4), c="#7dd3fc", alpha=0.8,
                   edgecolor="none", label="tracks with E_μ > 10 TeV")
        ax.plot(mn["ra0"], mn["dec0"], "+", color="#22c55e", ms=14, mew=2, label="NGC 1068")
        ax.invert_xaxis()
        ax.set_xlabel("RA (°)")
        ax.set_ylabel("Dec (°)")
        ax.set_title("IceCube 2008–2018 around NGC 1068", fontsize="medium")
        ax.legend(fontsize="x-small", loc="lower left")
        ax.set_aspect(1 / cd)
    ax2 = fig.add_subplot(gs[0, 1])
    if srg:
        nomi = [s["nome"] for s in srg]
        y = np.arange(len(srg))[::-1]
        ax2.barh(y, [s["ns"] for s in srg], color=["#1d4ed8" if s["TS"] > 4 else "#94a3b8" for s in srg])
        for yy, s in zip(y, srg):
            ax2.text(s["ns"] + 1, yy, f"TS {s['TS']:.1f}" + (f" (IceCube ns {s['pubblicato'][0]})" if s.get("pubblicato") else ""),
                     va="center", fontsize="x-small")
            if s.get("pubblicato"):
                ax2.plot(s["pubblicato"][0], yy, "D", color="#b45309", ms=5)
        ax2.set_yticks(y)
        ax2.set_yticklabels(nomi, fontsize="small")
        en = {e["nome"]: e for e in (ris.get("nu_energia") or [])}
        for yy, s in zip(y, srg):
            e = en.get(s["nome"])
            if e:
                ax2.plot(e["ns"], yy, "o", color="#7c3aed", ms=6)
                ax2.text(e["ns"] + 1, yy - 0.32, f"with energy: TS {e['TS']:.1f}, γ {e['gamma']:.1f}", fontsize="xx-small", color="#6d28d9")
        ax2.set_xlabel("n_s  (bars: directions · ● with energy · ◆ IceCube 2020)")
        ax2.set_title("Point-source likelihood", fontsize="medium")
        ax2.set_xlim(0, max([s["ns"] for s in srg] + [55]) * 1.6)


def disegna_cielo_nord(fig, d, ris):
    sc = ris.get("scansione")
    if not sc:
        fig.text(0.5, 0.5, "Northern sky scan not computed yet\n(button «Scansione del cielo Nord»)", ha="center", va="center")
        return
    ax = fig.add_subplot(111, projection="mollweide")
    ax.set_facecolor("#0b1020")
    for r in sc["righe"]:
        x = _mollweide_x(r["ra"])
        o = np.argsort(x)
        ax.scatter(x[o], np.full(len(o), math.radians(r["dec"])), c=r["TS"][o], s=7, marker="s", cmap="magma",
                   vmin=0, vmax=max(16.0, max(c["TS"] for c in sc["caldi"]) if sc["caldi"] else 16), linewidths=0)
    _griglia_mollweide(ax)
    _piano_galattico(ax, color="#e2e8f0", lw=0.6, alpha=0.6)
    sm = matplotlib_cm_scalar(max(16.0, max(c["TS"] for c in sc["caldi"]) if sc["caldi"] else 16))
    fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.05, pad=0.08, shrink=0.6).set_label("TS (with energy)", fontsize="small")
    for k, c in enumerate(sc["caldi"][:5]):
        ax.plot(_mollweide_x(c["ra"]), math.radians(c["dec"]), "o", ms=12, mfc="none", mec="#22d3ee", mew=1.6)
        v = nome_vicino(c["ra"], c["dec"])
        ax.text(_mollweide_x(c["ra"]) + 0.06, math.radians(c["dec"]) + 0.05,
                f"{k + 1}: TS {c['TS']:.0f}" + (f" ({v[0]})" if v else ""), color="#a5f3fc", fontsize="x-small")
    for g in GALASSIE:
        if g[0] in SORGENTI_NU and g[2] > -5:
            ax.plot(_mollweide_x(g[1]), math.radians(g[2]), "+", color="#86efac", ms=7)
    ax.set_title(f"IceCube 2008–2018: northern sky scan with energy ({sum(len(r['ra']) for r in sc['righe'])} points)", fontsize="medium")


def matplotlib_cm_scalar(vmax):
    import matplotlib
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    return ScalarMappable(norm=Normalize(0, vmax), cmap=matplotlib.colormaps["magma"])


def disegna_cielo(fig, d, ris):
    """Tutti i messaggeri su una mappa (anteprima statica della pioggia)."""
    ax = fig.add_subplot(111, projection="mollweide")
    ax.set_facecolor("#0b1020")
    _griglia_mollweide(ax)
    _piano_galattico(ax, color="#e2e8f0", lw=0.6, alpha=0.6)
    if d.icecube is not None:
        ic = d.icecube
        s = np.where(ic["dec"] > -5, ic["logE"] >= 4.3, ic["logE"] >= 5.9)
        ax.scatter(_mollweide_x(ic["ra"][s]), np.radians(ic["dec"][s]), s=2, c="#38bdf8", alpha=0.35, edgecolor="none",
                   label=f"IceCube tracks ({s.sum()})")
    if d.icecat is not None:
        c = d.icecat
        ax.scatter(_mollweide_x(c["ra"]), np.radians(c["dec"]), s=10 + 40 * np.nan_to_num(c["signal"]), facecolor="none",
                   edgecolor="#a5f3fc", lw=0.7, label=f"IceCat-1 alerts ({len(c['ra'])})")
    for k in ("SD1500", "Inclined"):
        a = d.auger.get(k)
        if a is None:
            continue
        s = a["E"] >= 8
        ax.scatter(_mollweide_x(a["ra"][s]), np.radians(a["dec"][s]), s=3, c="#fbbf24", alpha=0.45, edgecolor="none",
                   label=f"Auger {k} ≥ 8 EeV ({s.sum()})")
    if d.catalogo is not None:
        c = d.catalogo
        ax.scatter(_mollweide_x(c["ra"]), np.radians(c["dec"]), s=c["E"] * 0.6, c="#f97316", edgecolor="#fff7ed", lw=0.4,
                   label=f"Auger catalog ≥ 46 EeV ({len(c['ra'])})")
    for g in GALASSIE[:6]:
        ax.text(_mollweide_x(g[1]), math.radians(g[2]), " " + g[0], color="#86efac", fontsize="x-small")
    ax.set_title("Cosmic messengers: cosmic rays (Auger) and neutrinos (IceCube)", fontsize="medium")
    ax.legend(loc="lower left", fontsize="xx-small", bbox_to_anchor=(-0.02, -0.12), ncol=3, framealpha=0.85)


# ================================================================ scheda PDF / PNG / CSV
def cartella_risultati():
    c = RISULTATI / time.strftime("%Y-%m-%d_%H%M")
    c.mkdir(parents=True, exist_ok=True)
    return c


def salva_scheda(d, ris, cartella):
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    file = []
    pdf_p = cartella / "cosmic_messengers.pdf"
    with matplotlib.rc_context({"font.size": 9}):
        with PdfPages(pdf_p) as pdf:
            for nome, funz in (("sky", disegna_cielo), ("dipole_map", disegna_dipolo), ("dipole_energy", disegna_dipolo_soglie),
                               ("spectrum", disegna_spettro), ("centaurus_a", disegna_cena), ("neutrinos", disegna_neutrini),
                               ("northern_sky_scan", disegna_cielo_nord)):
                fig = Figure(figsize=(11.7, 7.2), layout="constrained")
                FigureCanvasAgg(fig)
                funz(fig, d, ris)
                fig.text(0.995, 0.003, f"Messaggeri dal cosmo {VERSIONE} · {FIRMA}", ha="right", va="bottom",
                         fontsize=6, color="#6b7280")
                pdf.savefig(fig)
                png = cartella / f"{nome}.png"
                fig.savefig(png, dpi=150)
                file.append(png)
            # pagina di testo
            fig = Figure(figsize=(11.7, 8.3))
            FigureCanvasAgg(fig)
            testo = "Cosmic messengers – results\n\n" + testo_risultati(d, ris, "en") + "\n\nData:\n" + "\n".join(
                "• " + f for f in FONTI) + ("\n\nNotes: the Auger open data are 10 % of the events, so the uncertainties are "
                                            "about √10 ≈ 3 times larger than in the published analyses. The neutrino "
                                            "likelihood is computed twice: with directions only, and with the reconstructed muon energy "
                                            "(effective areas and smearing matrices of the release, γ free).")
            fig.text(0.05, 0.95, testo, va="top", ha="left", fontsize=8.5, wrap=True, family="DejaVu Sans")
            fig.text(0.995, 0.003, f"Messaggeri dal cosmo {VERSIONE} · {FIRMA}", ha="right", va="bottom", fontsize=6,
                     color="#6b7280")
            pdf.savefig(fig)
    file.insert(0, pdf_p)
    file.append(salva_csv(d, ris, cartella))
    return file


def salva_csv(d, ris, cartella):
    p = Path(cartella) / "cosmic_messengers_results.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["quantity", "value", "error", "published", "reference"])
        for dp in ris.get("dipoli", []):
            w.writerow([f"dipole amplitude E>={dp['soglia']:g} EeV (N={dp['N']})", f"{dp['d']:.4f}", f"{dp['err_d']:.4f}",
                        "0.065" if dp["soglia"] == 8 else "", AUGER_2017["rif"] if dp["soglia"] == 8 else ""])
            w.writerow([f"dipole RA, Dec E>={dp['soglia']:g} EeV", f"{dp['ra']:.1f}, {dp['dec']:.1f}", f"{dp['err_dir']:.1f}",
                        "100, -24" if dp["soglia"] == 8 else "", ""])
        f_ = (ris.get("spettro") or {}).get("fit")
        if f_:
            for k, pub in (("caviglia", 5.0), ("gamma1", 3.29), ("gamma2", 2.51), ("Es", 22.7)):
                e = f_.get("err_" + k)
                w.writerow([{"caviglia": "ankle energy (EeV)", "gamma1": "index below ankle", "gamma2": "index above ankle",
                             "Es": "half-flux energy E1/2 (EeV)"}[k], f"{f_[k]:.3f}", "" if e is None else f"{e:.3f}", pub,
                            AUGER_SPETTRO_2020["rif"]])
        ca = ris.get("cena")
        if ca:
            w.writerow([f"events within {ca['raggio']:.0f} deg of Cen A (N={ca['N']})", ca["oss"], f"expected {ca['att']:.2f}",
                        "", AUGER_CENA_2022["rif"]])
        for s in ris.get("nu_energia") or []:
            w.writerow([f"IceCube n_s with energy {s['nome']}", f"{s['ns']:.2f}", f"TS {s['TS']:.2f}, gamma {s['gamma']:.2f}",
                        f"gamma {s['gamma_2020']}" if s.get("gamma_2020") else "", "PRL 124, 051103 (2020)"])
        sc = ris.get("scansione")
        for c in (sc or {}).get("caldi", []):
            w.writerow(["northern sky hotspot", f"RA {c['ra']:.2f} Dec {c['dec']:.2f}", f"TS {c['TS']:.2f}, n_s {c['ns']:.1f}, gamma {c['gamma']:.2f}", "", ""])
        for s in ris.get("sorgenti", []):
            w.writerow([f"IceCube n_s {s['nome']}", f"{s['ns']:.2f}", f"TS {s['TS']:.2f}",
                        s["pubblicato"][0] if s.get("pubblicato") else "", "PRL 124, 051103 (2020)" if s.get("pubblicato") else ""])
    return p


# ================================================================ autotest dei calcoli
def autotest_motore(d=None, stampa=print):
    """Prove dei calcoli su dati simulati (e sui dati veri se d e' dato). Restituisce (riusciti, totali)."""
    ok = tot = 0

    def prova(nome, cond, nota=""):
        nonlocal ok, tot
        tot += 1
        ok += bool(cond)
        stampa(f"  {'OK ' if cond else 'NO '} {nome}" + (f" – {nota}" if nota else ""))
    rng = np.random.default_rng(3)
    # esposizione: zero sopra dec = lat + theta_max
    e = esposizione_sommers(np.array([-80.0, 0.0, 24.0, 26.0, 60.0]), 60.0)
    prova("esposizione di Sommers (theta < 60: nulla sopra +24,8 gradi)", e[3] == 0 and e[2] > 0 and e[0] > e[1])
    # dipolo simulato: 20000 eventi con d = 0,10 verso RA 100, Dec -24
    N = 20000
    dv = 0.10 * vettore(100.0, -24.0)
    griglia = np.linspace(-90, 90, 1801)
    om = esposizione_sommers(griglia, 60.0) * np.cos(np.radians(griglia))
    cdf = np.cumsum(om) / om.sum()
    ra_s, dec_s = [], []
    while len(ra_s) < N:
        dec = np.interp(rng.random(4 * N), cdf, griglia)
        ra = rng.random(4 * N) * 360
        acc = rng.random(4 * N) < (1 + vettore(ra, dec) @ dv) / 1.11
        ra_s += list(ra[acc])
        dec_s += list(dec[acc])
    ra_s, dec_s = np.array(ra_s[:N]), np.array(dec_s[:N])
    finto = Dati()
    finto.auger["SD1500"] = dict(E=np.full(N, 10.0), ra=ra_s, dec=dec_s, phi=np.zeros(N), theta=np.zeros(N), t=np.zeros(N))
    finto.auger["Inclined"] = dict(E=np.zeros(0), ra=np.zeros(0), dec=np.zeros(0), phi=np.zeros(0), theta=np.zeros(0),
                                   t=np.zeros(0))
    r = dipolo_auger(finto, 8.0)
    prova("dipolo simulato 10 % verso (100, -24) ritrovato",
          abs(r["d"] - 0.10) < 3 * r["err_d"] and distanza(r["ra"], r["dec"], 100, -24) < 3 * r["err_dir"] + 5,
          f"d = {100 * r['d']:.1f} ± {100 * r['err_d']:.1f} %, verso {r['ra']:.0f}/{r['dec']:.0f}, {r['sigma']:.1f} sigma")
    # cielo isotropo: niente dipolo significativo
    sel = rng.random(N) < 1 / (1 + vettore(ra_s, dec_s) @ dv)
    iso = Dati()
    dec = np.interp(rng.random(N), cdf, griglia)
    iso.auger["SD1500"] = dict(E=np.full(N, 10.0), ra=rng.random(N) * 360, dec=dec, phi=np.zeros(N), theta=np.zeros(N),
                               t=np.zeros(N))
    iso.auger["Inclined"] = finto.auger["Inclined"]
    r = dipolo_auger(iso, 8.0)
    prova("cielo isotropo: dipolo compatibile con zero", r["sigma"] < 3.5, f"d = {100 * r['d']:.2f} %, {r['sigma']:.1f} sigma")
    # Rayleigh
    ry = rayleigh(np.array([10.0, 10.0, 190.0]))
    prova("Rayleigh: fase e ampiezza", abs(ry["fase"] - 10) < 1e-6 and abs(ry["r"] - 2 / 3) < 1e-9)
    # sorgente di neutrini simulata
    M = 200000
    sd = rng.uniform(-1, 1, M)
    ic = dict(ra=rng.random(M) * 360, dec=np.degrees(np.arcsin(sd)), err=np.full(M, 0.6), logE=np.full(M, 3.0))
    k = 60
    ic["ra"][:k] = 40.67 + rng.normal(0, 0.6, k)
    ic["dec"][:k] = rng.normal(0, 0.6, k)
    s = sorgente_icecube(ic, 40.67, 0.0)
    prova("sorgente simulata di 60 neutrini ritrovata", 35 < s["ns"] < 85 and s["TS"] > 25,
          f"ns = {s['ns']:.1f}, TS = {s['TS']:.1f}")
    s = sorgente_icecube(ic, 200.0, 30.0)
    prova("nessuna sorgente dove non c'e'", s["TS"] < 9, f"ns = {s['ns']:.1f}, TS = {s['TS']:.1f}")
    # equatoriali -> galattiche: centro galattico
    l, b = eq_gal(266.405, -28.936)
    prova("coordinate galattiche del centro galattico", (abs(l) < 0.1 or abs(l - 360) < 0.1) and abs(b) < 0.1,
          f"l = {float(l):.2f}, b = {float(b):.2f}")
    if d is not None:
        if d.auger:
            dp = dipolo_auger(d, 8.0)
            prova("dati veri: dipolo Auger sopra 8 EeV calcolato", dp is not None and dp["N"] > 2000,
                  f"{100 * dp['d']:.1f} ± {100 * dp['err_d']:.1f} % verso {dp['ra']:.0f}/{dp['dec']:.0f}" if dp else "")
            prova("dati veri: dipolo entro 2,5 sigma dal valore pubblicato (6,5 %)",
                  dp is not None and abs(dp["d"] - 0.065) < 2.5 * dp["err_d"])
            sp = spettro_auger(d)
            f_ = sp.get("fit")
            prova("dati veri: caviglia dello spettro tra 3,5 e 7 EeV", f_ is not None and 3.5 < f_["caviglia"] < 7,
                  f"{f_['caviglia']:.2f} EeV" if f_ else "")
        if d.catalogo is not None:
            ca = cen_a(d)
            prova("dati veri: eventi del catalogo vicino a Cen A sopra l'atteso", ca["oss"] > ca["att"],
                  f"{ca['oss']} contro {ca['att']:.1f}")
        if d.icecube is not None:
            prova("dati veri: 1 134 450 tracce IceCube (come nel rilascio)",
                  abs(len(d.icecube["ra"]) - 1134450) <= 1, f"{len(d.icecube['ra'])}")
            s = sorgenti_icecube(d, ["NGC 1068"])[0]
            prova("dati veri: eccesso di neutrini da NGC 1068 (TS > 4)", s["TS"] > 4, f"ns = {s['ns']:.1f}, TS = {s['TS']:.1f}")
            if risposta_neutrini(d, lambda x: None) is not None:
                e = mn.sorgenti_con_energia(d.risposta, d.fondo, d.icecube, GALASSIE, ["NGC 1068", "TXS 0506+056"], lambda x: None)
                prova("dati veri, con l'energia: NGC 1068 ns 30–90, γ 2,7–4", 30 < e[0]["ns"] < 90 and 2.7 <= e[0]["gamma"] <= 4.0,
                      f"ns = {e[0]['ns']:.1f}, γ = {e[0]['gamma']:.2f}, TS = {e[0]['TS']:.1f} (IceCube 2020: 50,4 e 3,2)")
                prova("dati veri, con l'energia: TXS 0506+056 γ più duro (< 2,8)", e[1]["gamma"] < 2.8,
                      f"ns = {e[1]['ns']:.1f}, γ = {e[1]['gamma']:.2f} (IceCube 2020: 12,3 e 2,1)")
    return ok, tot


if __name__ == "__main__":
    import sys
    c = Path(sys.argv[1]) if len(sys.argv) > 1 else DATI
    d = carica_tutto(c, rete=False)
    print(d.riassunto())
    ok, tot = autotest_motore(d)
    print(f"{ok}/{tot}")
