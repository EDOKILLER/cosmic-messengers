#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motore_neutrini.py – verosimiglianza dei neutrini con l'energia (Messaggeri dal cosmo 1.1)
© 2026 Edoardo Battistel · licenza BSD-3

Come nell'analisi di IceCube (PRL 124, 051103, 2020; dati: DOI 10.7910/DVN/VKL316):
  L(ns, γ) = Π_stagioni Π_eventi [ ns_s/N_s · S_i + (1 − ns_s/N_s) · B_i ]
  S_i = gaussiana(distanza, AngErr) · P_segnale(log E_μ | δ_sorgente, γ, stagione)
  B_i = densità di fondo(sin δ_i)    · P_fondo(log E_μ | sin δ_i, stagione)     (dai dati stessi)
  ns_s = ns · (accettanza della stagione per E^−γ) / somma delle accettanze
P_segnale viene dalle aree efficaci (energia vera × declinazione) e dalle matrici di risoluzione
(«smearing»: energia vera → energia ricostruita del muone) pubblicate con i dati.
Senza termine di energia la sorgente si riconosce solo dall'addensamento delle direzioni; con l'energia
i neutrini più energetici, rari nel fondo atmosferico, pesano di più.
"""
import math
import time
from pathlib import Path

import numpy as np

BORDI_LOGE = np.round(np.arange(1.0, 9.01, 0.1), 2)            # log10(E_μ/GeV), energia ricostruita
CENTRI_LOGE = 0.5 * (BORDI_LOGE[1:] + BORDI_LOGE[:-1])
GAMMI = np.round(np.arange(1.0, 4.001, 0.1), 2)
GAMMI_SCANSIONE = (2.0, 2.5, 3.0, 3.5)
BORDI_SIND = np.linspace(-1, 1, 81)     # fasce sottili e NESSUNA lisciatura: a Dec −5° i dati cambiano di colpo (Nord/Sud)
IRF_DI = {"IC40": "IC40", "IC59": "IC59", "IC79": "IC79", "IC86_I": "IC86_I"}   # le stagioni IC86 dalla II usano IC86_II
GAMMA_2020 = {"NGC 1068": 3.2, "TXS 0506+056": 2.1, "PKS 1424+240": 3.9, "GB6 J1542+6129": 2.9}


def _irf(stagione):
    return IRF_DI.get(stagione, "IC86_II")


def _distanza(ra1, dec1, ra2, dec2):
    ra1, dec1, ra2, dec2 = map(np.radians, (ra1, dec1, ra2, dec2))
    s = np.sin((dec2 - dec1) / 2) ** 2 + np.cos(dec1) * np.cos(dec2) * np.sin((ra2 - ra1) / 2) ** 2
    return np.degrees(2 * np.arcsin(np.sqrt(np.clip(s, 0, 1))))


# ======================================================================= risposta del rivelatore
class Risposta:
    """Aree efficaci, matrici di energia (marginalizzate su PSF e AngErr) e tempi di presa dati."""

    def __init__(self):
        self.aeff = {}        # irf -> (logE_lo, logE_hi, dec_lo, dec_hi, A[cm²]) array (n, 5)
        self.smear = {}       # irf -> (Etrue_bordi_lo (14,), dec_bordi (3,2), M (14, 3, 80))
        self.livetime = {}    # stagione -> giorni


def _marginale_smearing(file):
    a = np.loadtxt(file, comments="#", ndmin=2)
    etrue = np.unique(a[:, 0])
    decs = np.unique(a[:, 2])
    M = np.zeros((len(etrue), len(decs), len(CENTRI_LOGE)))
    ie = np.searchsorted(etrue, a[:, 0])
    idd = np.searchsorted(decs, a[:, 2])
    lo, hi, fr = a[:, 4], a[:, 5], a[:, 10]
    larg = np.maximum(hi - lo, 1e-9)
    # ogni riga sparsa uniformemente nei bin comuni che il suo intervallo [lo, hi] copre
    for k in range(len(CENTRI_LOGE)):
        b0, b1 = BORDI_LOGE[k], BORDI_LOGE[k + 1]
        sovr = np.clip(np.minimum(hi, b1) - np.maximum(lo, b0), 0, None) / larg
        np.add.at(M, (ie, idd, np.full(len(ie), k)), fr * sovr)
    s = M.sum(2, keepdims=True)
    M = np.where(s > 0, M / np.where(s > 0, s, 1), 0)
    dec_bordi = np.array([[a[a[:, 2] == d][0, 2], a[a[:, 2] == d][0, 3]] for d in decs])
    return etrue, dec_bordi, M


def carica_risposta(cartella_ic, avvisa=print, cache=True):
    """cartella_ic = …/icecube_10anni. Usa una cache compressa (le matrici sono 5 × 58 MB)."""
    c = Path(cartella_ic)
    R = Risposta()
    cache_p = c / "cache_risposta_energia.npz"
    if cache and cache_p.exists():
        z = np.load(cache_p, allow_pickle=False)
        for irf in ("IC40", "IC59", "IC79", "IC86_I", "IC86_II"):
            if f"aeff_{irf}" in z:
                R.aeff[irf] = z[f"aeff_{irf}"]
                R.smear[irf] = (z[f"etrue_{irf}"], z[f"decb_{irf}"], z[f"M_{irf}"])
    for irf in ("IC40", "IC59", "IC79", "IC86_I", "IC86_II"):
        if irf in R.smear:
            continue
        fa, fs = c / "irfs" / f"{irf}_effectiveArea.csv", c / "irfs" / f"{irf}_smearing.csv"
        if not (fa.exists() and fs.exists()):
            continue
        avvisa(f"neutrini: leggo la risposta del rivelatore {irf}…")
        R.aeff[irf] = np.loadtxt(fa, comments="#", ndmin=2)
        R.smear[irf] = _marginale_smearing(fs)
    if cache and R.smear and not cache_p.exists():
        try:
            dati = {}
            for irf in R.smear:
                dati[f"aeff_{irf}"] = R.aeff[irf]
                dati[f"etrue_{irf}"], dati[f"decb_{irf}"], dati[f"M_{irf}"] = R.smear[irf]
            np.savez_compressed(cache_p, **dati)
        except OSError:
            pass
    for f in sorted((c / "uptime").glob("*_exp.csv")):
        u = np.loadtxt(f, comments="#", ndmin=2)
        R.livetime[f.stem.replace("_exp", "")] = float(np.sum(u[:, 1] - u[:, 0]))
    return R


def risposta_completa(R, stagioni):
    mancano = sorted({_irf(s) for s in stagioni} - set(R.smear))
    return not mancano, mancano


def _flusso_integrato(lo, hi, gamma):
    """∫ E^−γ dE tra 10^lo e 10^hi GeV (normalizzazione arbitraria)."""
    a, b = 10.0 ** lo, 10.0 ** hi
    if abs(gamma - 1) < 1e-9:
        return np.log(b / a)
    return (b ** (1 - gamma) - a ** (1 - gamma)) / (1 - gamma)


def energia_segnale(R, irf, dec, gamma):
    """(P_segnale(log E_μ) sui bin comuni, accettanza relativa) per una sorgente a declinazione dec."""
    A = R.aeff[irf]
    sel = (A[:, 2] <= dec) & (dec < A[:, 3])
    if not sel.any():
        sel = np.argmin(np.abs(0.5 * (A[:, 2] + A[:, 3]) - dec)) == np.arange(len(A))
    a = A[sel]
    peso_aeff = a[:, 4] * _flusso_integrato(a[:, 0], a[:, 1], gamma)
    etrue, decb, M = R.smear[irf]
    jd = int(np.clip(np.searchsorted(decb[:, 1], dec, side="right"), 0, len(decb) - 1))
    w = np.zeros(len(etrue))
    for k, e0 in enumerate(etrue):
        e1 = etrue[k + 1] if k + 1 < len(etrue) else e0 + 0.5
        w[k] = peso_aeff[(a[:, 0] >= e0 - 1e-9) & (a[:, 1] <= e1 + 1e-9)].sum()
    P = (w[:, None] * M[:, jd, :]).sum(0)
    tot = P.sum()
    return (P / tot if tot > 0 else np.full(len(CENTRI_LOGE), 1 / len(CENTRI_LOGE))), float(peso_aeff.sum())


# ======================================================================= fondo dai dati
class Fondo:
    """Per ogni stagione: densità spaziale per steradiante in sin δ e P(log E_μ | sin δ)."""

    def __init__(self, ic):
        self.stagioni = list(ic["nomi_stagioni"])
        self.N = {}
        self.spazio = {}
        self.energia = {}
        sd_all = np.sin(np.radians(ic["dec"]))
        for k, s in enumerate(self.stagioni):
            m = ic["stagione"] == k
            sd, le = sd_all[m], ic["logE"][m]
            self.N[s] = int(m.sum())
            h, _ = np.histogram(sd, BORDI_SIND)
            self.spazio[s] = np.maximum(h, 0.5) / (max(m.sum(), 1) * np.diff(BORDI_SIND) * 2 * math.pi)
            h2, _, _ = np.histogram2d(sd, le, [BORDI_SIND, BORDI_LOGE])
            h2 = h2 + 0.5                                    # niente zeri nelle code
            self.energia[s] = h2 / h2.sum(1, keepdims=True)

    def riga(self, dec):
        return np.clip(np.searchsorted(BORDI_SIND, np.sin(np.radians(dec))) - 1, 0, len(BORDI_SIND) - 2)


def indice_loge(logE):
    return np.clip(np.searchsorted(BORDI_LOGE, logE) - 1, 0, len(CENTRI_LOGE) - 1)


# ======================================================================= una sorgente
def _eventi_vicini(ic, idx_stag, ra0, dec0, finestra):
    m = np.abs(ic["dec"] - dec0) <= finestra
    if idx_stag is not None:
        m &= ic["stagione"] == idx_stag
    idx = np.where(m)[0]
    dist = _distanza(ic["ra"][idx], ic["dec"][idx], ra0, dec0)
    return idx[dist <= finestra], dist[dist <= finestra]


def prepara_sorgente(ic, F, ra0, dec0, finestra=6.0, sotto=None):
    """Raccoglie per stagione gli eventi vicini con i rapporti spaziali e l'indice di energia."""
    sotto = ic if sotto is None else sotto
    blocchi = []
    for k, s in enumerate(F.stagioni):
        idx, dist = _eventi_vicini(sotto, k, ra0, dec0, finestra)
        sig = np.radians(np.maximum(sotto["err"][idx], 0.2))
        psi = np.radians(dist)
        Ssp = np.exp(-psi ** 2 / (2 * sig ** 2)) / (2 * math.pi * sig ** 2)
        righe = F.riga(sotto["dec"][idx])
        Bsp = F.spazio[s][righe]
        ie = indice_loge(sotto["logE"][idx])
        BE = F.energia[s][righe, ie]
        blocchi.append(dict(stagione=s, N=F.N[s], n=len(idx), rap_sp=Ssp / np.maximum(Bsp, 1e-30), ie=ie, BE=BE))
    return blocchi


def _massimo_ns(blocchi, Psig, w):
    """Massimo di ln L in ns ≥ 0 per uno γ fissato (Newton). Psig: stagione -> P_segnale; w: stagione -> frazione."""
    X, a, fuori = [], [], 0.0
    for b in blocchi:
        s = b["stagione"]
        if w[s] <= 0:
            continue
        X.append(b["rap_sp"] * Psig[s][b["ie"]] / np.maximum(b["BE"], 1e-30) - 1.0)
        a.append(np.full(b["n"], w[s] / b["N"]))
        fuori += (b["N"] - b["n"]) * w[s] / b["N"]
    if not X:
        return 0.0, 0.0
    X, a = np.concatenate(X), np.concatenate(a)
    ns = 0.0
    for _ in range(60):
        den = 1 + ns * a * X
        if np.any(den <= 0):
            ns *= 0.5
            continue
        g = np.sum(a * X / den) - fuori
        h = -np.sum((a * X / den) ** 2)
        if h >= 0:
            break
        nuovo = max(0.0, ns - g / h)
        if abs(nuovo - ns) < 1e-5:
            ns = nuovo
            break
        ns = nuovo
    lnL = float(np.sum(np.log(np.maximum(1 + ns * a * X, 1e-300))) - ns * fuori)
    return ns, max(0.0, 2 * lnL)


def segnale_per_gamma(R, F, dec, gammi):
    """Per ogni γ: P_segnale per stagione e frazioni dell'accettanza (con i giorni di presa dati)."""
    out = {}
    for g in gammi:
        Ps, acc = {}, {}
        for s in F.stagioni:
            irf = _irf(s)
            if irf not in R.smear:
                continue
            Ps[s], acc_s = energia_segnale(R, irf, dec, g)
            acc[s] = acc_s * R.livetime.get(s, 365.0)
        tot = sum(acc.values()) or 1.0
        out[g] = (Ps, {s: acc.get(s, 0.0) / tot for s in F.stagioni})
    return out


def adatta_sorgente(R, F, ic, ra0, dec0, gammi=GAMMI, blocchi=None, segnale=None):
    blocchi = blocchi or prepara_sorgente(ic, F, ra0, dec0)
    segnale = segnale or segnale_per_gamma(R, F, dec0, gammi)
    prove = []
    for g in gammi:
        Ps, w = segnale[g]
        ns, TS = _massimo_ns(blocchi, Ps, w)
        prove.append((TS, ns, g))
    TS, ns, g = max(prove)
    # γ affinato con una parabola attorno al massimo
    gs = [p[2] for p in prove]
    k = gs.index(g)
    if 0 < k < len(prove) - 1:
        y0, y1, y2 = prove[k - 1][0], prove[k][0], prove[k + 1][0]
        den = y0 - 2 * y1 + y2
        if den < 0:
            g = g + 0.5 * (y0 - y2) / den * (gs[1] - gs[0])
    return dict(ns=ns, gamma=float(g), TS=TS, sigma=math.sqrt(TS), profilo=[(p[2], p[0], p[1]) for p in prove],
                n_vicini=sum(b["n"] for b in blocchi))


def sorgenti_con_energia(R, F, ic, galassie, nomi, avvisa=print):
    out = []
    for nome in nomi:
        g = next(x for x in galassie if x[0] == nome)
        avvisa(f"neutrini con l'energia: {nome}…")
        r = adatta_sorgente(R, F, ic, g[1], g[2])
        r.update(nome=nome, ra=g[1], dec=g[2], gamma_2020=GAMMA_2020.get(nome))
        out.append(r)
    return out


# ======================================================================= scansione del cielo Nord
def _newton_vett(rap, Esig, a):
    """Massimo in ns ≥ 0 di Σ log(1 + ns·a·(rap·Esig − 1)) − ns·(1 − Σ a) (eventi lontani linearizzati)."""
    X = rap * Esig - 1.0
    fuori = 1.0 - a.sum()
    ns = 0.0
    for _ in range(40):
        den = 1 + ns * a * X
        if np.any(den <= 0):
            ns *= 0.5
            continue
        q = a * X / den
        g = q.sum() - fuori
        h = -(q * q).sum()
        if h >= 0:
            break
        nuovo = max(0.0, ns - g / h)
        if abs(nuovo - ns) < 1e-4:
            ns = nuovo
            break
        ns = nuovo
    TS = 2 * (np.log(np.maximum(1 + ns * a * X, 1e-300)).sum() - ns * fuori)
    return ns, max(0.0, float(TS))


def scansione_nord(R, F, ic, avvisa=print, passo=1.0, dec_min=-3.0, dec_max=81.0, fermo=None, finestra=5.0):
    """TS su una griglia del cielo Nord con γ in GAMMI_SCANSIONE (eventi della fascia ordinati per RA),
    poi i cinque punti più caldi rifiniti con la griglia completa di γ."""
    t0 = time.time()
    stag = F.stagioni
    Nvett = np.array([F.N[s] for s in stag], float)
    decs = np.arange(dec_min, dec_max + 1e-9, passo)
    righe = []
    for j, d0 in enumerate(decs):
        if fermo is not None and fermo.is_set():
            break
        m = np.abs(ic["dec"] - d0) <= finestra + 0.5
        ordine = np.argsort(ic["ra"][m])
        ra_b = ic["ra"][m][ordine]
        dec_b = ic["dec"][m][ordine]
        sig_b = np.radians(np.maximum(ic["err"][m][ordine], 0.2))
        k_b = ic["stagione"][m][ordine]
        ie_b = indice_loge(ic["logE"][m][ordine])
        riga_b = F.riga(dec_b)
        Bsp_b = np.array([F.spazio[stag[k]][r] for k, r in zip(k_b, riga_b)]) if len(k_b) else np.zeros(0)
        BE_b = np.array([F.energia[stag[k]][r, e] for k, r, e in zip(k_b, riga_b, ie_b)]) if len(k_b) else np.zeros(0)
        segnale = segnale_per_gamma(R, F, d0, GAMMI_SCANSIONE)
        Esig, A = {}, {}
        for g in GAMMI_SCANSIONE:
            Ps, w = segnale[g]
            Pmat = np.array([Ps.get(s, np.zeros(len(CENTRI_LOGE))) for s in stag])
            wv = np.array([w.get(s, 0.0) for s in stag])
            Esig[g] = Pmat[k_b, ie_b] / np.maximum(BE_b, 1e-30)
            A[g] = wv[k_b] / Nvett[k_b]
        n_ra = max(12, int(round(360 * math.cos(math.radians(d0)) / passo)))
        ras = (np.arange(n_ra) + 0.5) * 360 / n_ra
        dra = min(180.0, (finestra + 0.5) / max(math.cos(math.radians(min(abs(d0) + finestra, 89.0))), 1e-3))
        TS = np.zeros(n_ra)
        NS = np.zeros(n_ra)
        GM = np.zeros(n_ra)
        for i, r0 in enumerate(ras):
            lo, hi = r0 - dra, r0 + dra
            if dra >= 180:
                idx = np.arange(len(ra_b))
            else:
                parti = [np.arange(np.searchsorted(ra_b, max(lo, 0)), np.searchsorted(ra_b, min(hi, 360)))]
                if lo < 0:
                    parti.append(np.arange(np.searchsorted(ra_b, lo + 360), len(ra_b)))
                if hi > 360:
                    parti.append(np.arange(0, np.searchsorted(ra_b, hi - 360)))
                idx = np.concatenate(parti)
            if len(idx) == 0:
                continue
            dist = _distanza(ra_b[idx], dec_b[idx], r0, d0)
            v = dist <= finestra
            idx, dist = idx[v], dist[v]
            psi = np.radians(dist)
            rap = np.exp(-psi ** 2 / (2 * sig_b[idx] ** 2)) / (2 * math.pi * sig_b[idx] ** 2) / np.maximum(Bsp_b[idx], 1e-30)
            migliore = (0.0, 0.0, GAMMI_SCANSIONE[0])
            for g in GAMMI_SCANSIONE:
                ns, ts = _newton_vett(rap, Esig[g][idx], A[g][idx])
                if ts > migliore[0]:
                    migliore = (ts, ns, g)
            TS[i], NS[i], GM[i] = migliore
        righe.append(dict(dec=float(d0), ra=ras, TS=TS, ns=NS, gamma=GM))
        if j % 10 == 0:
            avvisa(f"scansione del cielo Nord: Dec {d0:+.0f}° ({j + 1}/{len(decs)}, {time.time() - t0:.0f} s)")
    tutti = sorted(((float(r["TS"][i]), float(r["ra"][i]), r["dec"]) for r in righe for i in range(len(r["ra"]))), reverse=True)
    caldi = []
    for TS, ra, dec in tutti:
        if all(_distanza(ra, dec, c[1], c[2]) > 5 for c in caldi):
            caldi.append((TS, ra, dec))
        if len(caldi) >= 5:
            break
    rifiniti = []
    for TS, ra, dec in caldi:
        meglio = None
        for dd in np.arange(-0.75, 0.76, 0.25):
            for dr in np.arange(-0.75, 0.76, 0.25):
                d1 = dec + dd
                r1 = (ra + dr / max(math.cos(math.radians(d1)), 0.1)) % 360
                r = adatta_sorgente(R, F, ic, r1, d1, GAMMI_SCANSIONE)
                if meglio is None or r["TS"] > meglio["TS"]:
                    meglio = dict(r, ra=r1, dec=d1)
        fine = adatta_sorgente(R, F, ic, meglio["ra"], meglio["dec"])
        fine.update(ra=meglio["ra"], dec=meglio["dec"])
        rifiniti.append(fine)
    rifiniti.sort(key=lambda r: -r["TS"])
    avvisa(f"scansione del cielo Nord finita in {time.time() - t0:.0f} s")
    return dict(righe=righe, caldi=rifiniti, passo=passo)


def nome_vicino(ra, dec, galassie, raggio=3.0):
    migliore = None
    for g in galassie:
        d = float(_distanza(ra, dec, g[1], g[2]))
        if d <= raggio and (migliore is None or d < migliore[1]):
            migliore = (g[0], d)
    return migliore
