#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Messaggeri dal cosmo 1.0 – raggi cosmici (Auger) e neutrini (IceCube)
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1.
Uso:
    python3 messaggeri.py                  finestra
    python3 messaggeri.py --autotest       prove dei calcoli + finestra (controlla_finestra)
    python3 messaggeri.py --scala 200      dimensione del testo all'avvio
    python3 messaggeri.py --pioggia        prepara e apre «La pioggia dal cosmo», senza finestra
    python3 messaggeri.py --salvaschermo   la pioggia a tutto schermo, senza riquadri (si chiude con Esc/F11 del browser)
    python3 messaggeri.py --scheda         scheda PDF + PNG + CSV, senza finestra
    (con --dati CARTELLA per usare un'altra cartella dei dati)
"""
import argparse
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

import motore_messaggeri as mm

VERSIONE = mm.VERSIONE
NOME = "Messaggeri dal cosmo"
SOGLIE = {"4 EeV (più particelle)": 4.0, "8 EeV (come Auger 2017)": 8.0,
          "16 EeV": 16.0, "32 EeV (poche particelle)": 32.0}     # valori ≤ 34 caratteri (regola 22b)
BASE = dict(soglia="8 EeV (come Auger 2017)", sorgente="NGC 1068", cartella_dati="")

NOTE = (
    ("Cosa sono i messaggeri", "Dal cosmo non arriva solo luce. I raggi cosmici sono nuclei atomici accelerati fino a "
     "energie milioni di volte più alte di quelle del più grande acceleratore sulla Terra. I neutrini sono particelle "
     "quasi senza massa che attraversano tutto, anche la Terra intera, e arrivano dritti dalla sorgente."),
    ("Perché il dipolo è debole qui", "L'Osservatorio Pierre Auger rende pubblico il 10 % dei suoi eventi. Con un "
     "decimo delle particelle gli errori sono circa tre volte più grandi (radice di 10): il dipolo del 6,5 % che "
     "Auger ha misurato con tutti i dati, oltre 5 sigma, qui si vede solo come una tendenza. Il programma lo dice "
     "chiaramente e mostra accanto il valore pubblicato."),
    ("Lo spettro", "La «caviglia» intorno a 5 EeV è dove lo spettro diventa meno ripido; sopra qualche decina di EeV "
     "il flusso crolla (taglio GZK o fine della capacità delle sorgenti). La forma usata qui ha come parametro "
     "l'energia dove il flusso si dimezza, E½ (Auger: 22,7 EeV)."),
    ("Centaurus A", "La radiogalassia più vicina (12 milioni di anni luce). Attorno a lei, entro 27 gradi, arrivano più "
     "raggi cosmici del previsto: Auger nel 2022 ha trovato 4 sigma con tutti gli eventi sopra 38 EeV. Il catalogo "
     "pubblico dei 109 eventi più energetici permette di rivederlo."),
    ("I neutrini di NGC 1068", "IceCube ha visto un eccesso di neutrini dalla galassia attiva NGC 1068: 2,9 sigma nel 2020 "
     "con questi dati, 4,2 sigma nel 2022 con dati migliori. Qui si usa solo la direzione delle tracce, senza "
     "l'energia: la sensibilità è un po' più bassa di quella dell'analisi di IceCube, ma il numero di neutrini di "
     "segnale torna (circa 50)."),
    ("Da citare", "\n".join(mm.FONTI)),
)


class Programma:
    def __init__(self, autotest=False, scala=None, cartella_dati=None):
        import finestra_comune as fc
        from tkinter import ttk
        import tkinter as tk
        self.fc, self.tk, self.ttk = fc, tk, ttk
        self.autotest = autotest
        f = self.f = fc.Finestra("MessaggeriCosmo", f"{NOME} {VERSIONE} – raggi cosmici e neutrini",
                                 programma="messaggeri_cosmo", icona="messaggeri.png", versione=VERSIONE,
                                 impostazioni_base=BASE, autotest=autotest, scala=scala)
        self.imp = f.impostazioni
        f.stato = lambda testo, _orig=fc.Finestra.stato: _orig(f, self.breve(testo))
        self.cartella_dati = Path(cartella_dati or self.imp.get("cartella_dati") or mm.DATI)
        self.d = None
        self.ris = None
        self.cartella = None
        self.pagina = None
        self.errori = []
        self.lavoro_carica = None
        self.lavoro_calcolo = None
        self.lavoro_scheda = None
        self.lavoro_pagina = None
        self.lavoro_nu = None
        self._costruisci()
        f.radice.after(200, self.carica)

    # ------------------------------------------------------------------ finestra
    def _costruisci(self):
        fc, ttk, tk, f = self.fc, self.ttk, self.tk, self.f
        pannello = fc.PannelloDiviso(f.corpo)
        pannello.pack(fill="both", expand=True)
        col = self.colonna = fc.ColonnaScorrevole(pannello)
        destra = ttk.Frame(pannello)
        pannello.metti(col, destra)
        i = col.interno
        intro = fc.Etichetta(i, "Raggi cosmici di energia estrema (Osservatorio Pierre Auger) e neutrini (IceCube) "
                                "arrivati sulla Terra: da dove vengono?", style="Piccolo.TLabel")
        col.aggiungi(intro)
        f.nascondi_da_scala(intro)
        riga = fc.RigaPulsanti(i)
        self.b_pioggia = riga.pulsante("La pioggia dal cosmo", self.apri_pioggia, grande=True)
        col.aggiungi(riga)
        self.info = col.aggiungi(fc.Etichetta(i, "Carico i dati…"))
        soglia = self.imp.get("soglia") if self.imp.get("soglia") in SOGLIE else BASE["soglia"]
        self.t_soglia = col.aggiungi(fc.RigaTendina(i, "Energia minima per il dipolo", list(SOGLIE),
                                                    tk.StringVar(f.radice, value=soglia), larga=True,
                                                    comando=self._cambio_soglia))
        sorg = self.imp.get("sorgente") if self.imp.get("sorgente") in mm.SORGENTI_NU else BASE["sorgente"]
        self.t_sorgente = col.aggiungi(fc.RigaTendina(i, "Sorgente di neutrini (mappa)", mm.SORGENTI_NU,
                                                      tk.StringVar(f.radice, value=sorg), comando=self._cambio_sorgente))
        self.suggerimento = col.aggiungi(fc.Suggerimento(i))
        riga2 = fc.RigaPulsanti(i)
        self.b_cartella_dati = riga2.pulsante("Cartella dei dati…", self.scegli_cartella_dati)
        col.aggiungi(riga2)
        col.aggiungi(f.tendina_scala(i))
        # schede (nomi corti, regola 19)
        sc = self.schede = fc.Schede(destra)
        sc.pack(fill="both", expand=True)
        self.grafici = {}
        for chiave, nome, funz, file in (("cielo", "Cielo", mm.disegna_cielo, "messengers_sky"),
                                         ("dipolo", "Dipolo", mm.disegna_dipolo, "auger_dipole_map"),
                                         ("soglie", "Soglie", mm.disegna_dipolo_soglie, "auger_dipole_energy"),
                                         ("spettro", "Spettro", mm.disegna_spettro, "auger_spectrum"),
                                         ("cena", "Cen A", mm.disegna_cena, "auger_centaurus_a"),
                                         ("neutrini", "Neutrini", mm.disegna_neutrini, "icecube_sources")):
            g = fc.Grafico(sc.aggiungi(nome), nome_file=file)
            g.pack(fill="both", expand=True)
            g.funzione_motore = funz
            self.grafici[chiave] = g
        # risultati e note: testo lungo che cambia -> tk.Text (regola 23b)
        pag = sc.aggiungi("Risultati", padding=8)
        pag.columnconfigure(0, weight=1)
        pag.rowconfigure(0, weight=1)
        self.testo = tk.Text(pag, wrap="word", font="TkDefaultFont", width=1, height=1, padx=10, pady=8,
                             relief="flat", state="disabled")
        sb = ttk.Scrollbar(pag, orient="vertical", command=self.testo.yview)
        self.testo.configure(yscrollcommand=sb.set)
        self.testo.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.testo.tag_configure("titolo", font="FCTitolo", spacing1=10, spacing3=4)
        self.testo.tag_configure("risultato", foreground="#92400e", spacing3=6)
        self._scrivi_testo()
        self.registro = fc.Registro(sc.aggiungi("Registro"))
        self.registro.pack(fill="both", expand=True)
        # barra in basso
        b = f.barra
        self.b_scheda = b.pulsante("Salva la scheda (PDF + PNG + CSV)", self.salva_scheda, grande=True)
        self.b_pioggia2 = b.pulsante("Apri la pioggia", self.apri_pioggia)
        b.pulsante("Apri la cartella dei risultati", self.apri_cartella)
        b.pulsante("Esci", f.chiudi)
        for w in (self.b_pioggia, self.b_pioggia2, self.b_scheda):
            w.state(["disabled"])

    def _scrivi_testo(self):
        t = self.testo
        t.configure(state="normal")
        t.delete("1.0", "end")
        if self.ris is not None:
            t.insert("end", "Risultati\n", "titolo")
            for riga in mm.testo_risultati(self.d, self.ris, "it").split("\n"):
                t.insert("end", "• " + riga + "\n", "risultato")
        for titolo, testo in NOTE:
            t.insert("end", titolo + "\n", "titolo")
            t.insert("end", testo + "\n")
        t.configure(state="disabled")

    # ------------------------------------------------------------------ messaggi
    def avvisa(self, testo):
        self.registro.scrivi(f"{time.strftime('%H:%M:%S')}  {testo}")
        self.f.stato(self.breve(testo))
        if self.autotest:
            print("   ·", testo, flush=True)

    @staticmethod
    def breve(testo, massimo=90):
        """Riga di stato corta (regola 22a): una riga, percorsi ridotti al nome del file."""
        riga = str(testo).splitlines()[0] if str(testo).strip() else ""
        riga = " ".join(Path(p).name if "/" in p and len(p) > 25 else p for p in riga.split(" "))
        return riga if len(riga) <= massimo else riga[:massimo - 1] + "…"

    def _errore(self, titolo, testo):
        self.errori.append(f"{titolo}: {testo[-500:]}")
        self.registro.scrivi(testo)
        self.f.errore(titolo, testo[-3000:])

    # ------------------------------------------------------------------ dati e calcoli
    def soglia(self):
        return SOGLIE.get(self.t_soglia.get(), 8.0)

    def carica(self):
        self.avvisa(f"carico i dati da {self.cartella_dati}…")
        cartella, soglia = self.cartella_dati, self.soglia()
        sorg = self.t_sorgente.get()

        def lavoro(avvisa, fermo):
            d = mm.carica_tutto(cartella, avvisa, rete=not self.autotest)
            ris = mm.calcola_tutto(d, avvisa, soglia, con_mappa_nu=False)
            if d.icecube is not None:
                g = next(x for x in mm.GALASSIE if x[0] == sorg)
                avvisa(f"neutrini: mappa attorno a {sorg}…")
                ris["mappa_nu"] = mm.mappa_neutrini(d, g[1], g[2])
            return d, ris
        self.lavoro_carica = self.fc.Lavoro(self.f, lavoro, al_termine=self._caricato,
                                            al_errore=lambda t: self._errore("Dati non caricati", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_cartella_dati])

    def _caricato(self, valore):
        self.d, self.ris = valore
        for w in (self.b_pioggia, self.b_pioggia2, self.b_scheda):
            w.state(["!disabled"])
        self._mostra()
        mancano = self.d.fonti_mancanti
        self.avvisa("pronto: " + self.d.riassunto() + (f" – mancano: {', '.join(mancano)}" if mancano else ""))

    def _mostra(self):
        d, ris = self.d, self.ris
        for g in self.grafici.values():
            g.disegna(lambda fig, funz=g.funzione_motore: funz(fig, d, ris))
        dp = ris.get("dipolo")
        righe = []
        if d.auger:
            righe.append(f"{sum(len(a['E']) for k, a in d.auger.items() if k != 'SD750'):,} raggi cosmici sopra 1 EeV "
                         f"(10 % pubblico), {len(d.catalogo['E']) if d.catalogo is not None else 0} oltre 46 EeV".replace(",", "."))
        if d.icecube is not None:
            righe.append(f"{len(d.icecube['ra']):,} tracce di neutrini, {len(d.icecat['ra']) if d.icecat is not None else 0} "
                         f"allarmi".replace(",", "."))
        if dp:
            righe.append(f"Dipolo sopra {dp['soglia']:g} EeV: {100 * dp['d']:.1f} ± {100 * dp['err_d']:.1f} % "
                         f"(Auger con tutti i dati: 6,5 %)".replace(".", ","))
        self.info.configure(text="\n".join(righe))
        if dp and dp["sigma"] < 2:
            self.suggerimento.mostra("Con il solo 10 % dei dati il dipolo non è ancora significativo: la freccia gialla "
                                     "nella pioggia mostra quello misurato con tutti i dati.")
        else:
            self.suggerimento.mostra("")
        self._scrivi_testo()

    def _cambio_soglia(self, valore):
        self.imp.imposta("soglia", valore)
        if self.d is None or (self.lavoro_calcolo is not None and self.lavoro_calcolo.attivo):
            return
        d, s = self.d, self.soglia()

        def lavoro(avvisa, fermo):
            avvisa(f"dipolo sopra {s:g} EeV…")
            return mm.dipolo_auger(d, s), mm.mappa_eccesso(d, s)

        def fine(v):
            self.ris["dipolo"], self.ris["mappa"] = v
            self._mostra()
            self.avvisa(f"dipolo sopra {s:g} EeV calcolato")
        self.lavoro_calcolo = self.fc.Lavoro(self.f, lavoro, al_termine=fine,
                                             al_errore=lambda t: self._errore("Calcolo non riuscito", t),
                                             al_messaggio=self.avvisa)

    def _cambio_sorgente(self, valore):
        self.imp.imposta("sorgente", valore)
        if self.d is None or self.d.icecube is None or (self.lavoro_nu is not None and self.lavoro_nu.attivo):
            return
        g = next(x for x in mm.GALASSIE if x[0] == valore)
        d = self.d

        def fine(m):
            self.ris["mappa_nu"] = m
            self._mostra()
            self.schede.select(self.schede.tabs()[5])
            self.avvisa(f"mappa dei neutrini attorno a {valore} pronta")
        self.avvisa(f"neutrini: mappa attorno a {valore}…")
        self.lavoro_nu = self.fc.Lavoro(self.f, lambda avvisa, fermo: mm.mappa_neutrini(d, g[1], g[2]), al_termine=fine,
                                        al_errore=lambda t: self._errore("Mappa non calcolata", t), al_messaggio=self.avvisa)

    def scegli_cartella_dati(self):
        p = self.f.scegli_cartella("Cartella dei dati (quella della prova di rete)", self.cartella_dati)
        if not p:
            return
        self.cartella_dati = Path(p)
        self.imp.imposta("cartella_dati", p)
        self.carica()

    # ------------------------------------------------------------------ pioggia e salvataggi
    def apri_pioggia(self, apri=True):
        if self.d is None:
            return
        dest = mm.DATI / "pagina" if not self.autotest else Path(tempfile.mkdtemp(prefix="messaggeri_pagina_"))
        d, ris = self.d, self.ris

        def fine(v):
            self.pagina, n = v
            self.avvisa(f"pioggia pronta: {n} particelle in {self.pagina.name}")
            if apri and not self.autotest:
                if not apri_nel_browser(self.pagina):
                    self.f.messaggio("La pioggia dal cosmo", f"Apri questo file nel browser:\n{self.pagina}")
        self.lavoro_pagina = self.fc.Lavoro(self.f, lambda avvisa, fermo: mm.prepara_pagina(d, ris, dest, risorsa("pioggia.html")),
                                            al_termine=fine, al_errore=lambda t: self._errore("Pagina non preparata", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_pioggia, self.b_pioggia2])

    def salva_scheda(self):
        if self.ris is None:
            return
        if self.cartella is None:
            self.cartella = mm.cartella_risultati()
        d, ris, cartella = self.d, self.ris, self.cartella

        def fine(file):
            self.avvisa(f"scheda salvata: {len(file)} file in {cartella.name}")
            if not self.autotest:
                self.f.messaggio("Scheda salvata", "Ho salvato:\n" + "\n".join(str(p) for p in file))
        self.lavoro_scheda = self.fc.Lavoro(self.f, lambda avvisa, fermo: mm.salva_scheda(d, ris, cartella), al_termine=fine,
                                            al_errore=lambda t: self._errore("Scheda non salvata", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_scheda])

    def apri_cartella(self):
        p = self.cartella or mm.RISULTATI
        p.mkdir(parents=True, exist_ok=True)
        if not self.fc.apri_con_sistema(p):
            self.f.messaggio("Cartella dei risultati", str(p))

    def avvia(self):
        self.f.avvia()


# =========================================================================== utilità
def risorsa(nome):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, nome)


def apri_nel_browser(pagina, schermo_intero=False, modo=""):
    """Chromium/Chrome in modalità app (finestra senza barre), altrimenti Firefox, altrimenti xdg-open."""
    import subprocess
    try:
        import finestra_comune as fc
        env = fc.ambiente_esterno()
    except Exception:  # noqa: BLE001 (senza tkinter, es. --pioggia da terminale senza Tk)
        env = dict(os.environ)
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        elif getattr(sys, "frozen", False):
            env.pop("LD_LIBRARY_PATH", None)
    url = Path(pagina).resolve().as_uri() + (f"?modo={modo}" if modo else "")
    for prog in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(prog):
            arg = [prog, f"--app={url}", "--allow-file-access-from-files"]
            if schermo_intero:
                arg.insert(1, "--start-fullscreen")
            subprocess.Popen(arg, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    if shutil.which("firefox"):
        subprocess.Popen(["firefox", "--new-window", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return False


# =========================================================================== senza finestra
def senza_finestra(args):
    import matplotlib
    matplotlib.use("Agg")
    d = mm.carica_tutto(args.dati or mm.DATI, print)
    ris = mm.calcola_tutto(d, print)
    print(mm.testo_risultati(d, ris, "it"))
    if args.scheda:
        for p in mm.salva_scheda(d, ris, mm.cartella_risultati()):
            print("salvato:", p)
    if args.pioggia or args.salvaschermo:
        pagina, n = mm.prepara_pagina(d, ris, mm.DATI / "pagina", risorsa("pioggia.html"))
        print(f"pagina: {pagina} ({n} particelle)")
        apri_nel_browser(pagina, schermo_intero=args.salvaschermo, modo="salvaschermo" if args.salvaschermo else "")
    return 0


# =========================================================================== autotest
def autotest(scala=None, cartella_dati=None):
    print(f"=== AUTOTEST {NOME} {VERSIONE} – {time.strftime('%d/%m/%Y %H:%M:%S')}")
    import numpy as np
    import matplotlib
    import scipy
    print(f"Python {sys.version.split()[0]}, numpy {np.__version__}, scipy {scipy.__version__}, "
          f"matplotlib {matplotlib.__version__}")
    esiti = []
    print("--- 1. Calcoli (dati simulati)")
    ok, n = mm.autotest_motore()
    esiti.append(("calcoli su dati simulati", ok == n, f"{ok}/{n}"))
    temp = Path(tempfile.mkdtemp(prefix="messaggeri_autotest_"))
    mm.RISULTATI = temp
    print("--- 2. Finestra e dati veri")
    p = Programma(autotest=True, scala=scala, cartella_dati=cartella_dati)
    import finestra_comune as fc
    r = p.f.radice
    r.deiconify()

    def attendi(condizione, secondi, nome):
        fine = time.time() + secondi
        while time.time() < fine:
            r.update()
            if condizione():
                return True
            time.sleep(0.03)
        print(f"  NO   tempo scaduto: {nome}")
        return False
    if not attendi(lambda: p.ris is not None or p.errori, 400, "dati e calcoli") or p.ris is None:
        esiti.append(("dati e calcoli", False, "; ".join(p.errori)))
    else:
        esiti.append(("dati caricati", not p.d.fonti_mancanti, p.d.riassunto()[:200]))
        ok, n = mm.autotest_motore(p.d)
        esiti.append(("calcoli sui dati veri", ok == n, f"{ok}/{n}"))
        print(mm.testo_risultati(p.d, p.ris, "it"))
        # ogni scheda disegnata
        for k, t in enumerate(p.schede.tabs()[:6]):
            p.schede.select(t)
            fc.aspetta(r, 0.8)
        nomi = [k for k, g in p.grafici.items() if g.disegnato_a is None]
        esiti.append(("tutti i grafici disegnati", not nomi, ", ".join(nomi)))
        # soglia del dipolo
        for v in list(SOGLIE)[::-1]:
            p.t_soglia.set(v)
            p._cambio_soglia(v)
            attendi(lambda: not p.lavoro_calcolo.attivo, 60, f"dipolo {v}")
        esiti.append(("cambio della soglia del dipolo", p.ris["dipolo"]["soglia"] == 4.0, f"{p.ris['dipolo']['soglia']:g} EeV"))
        p.t_soglia.set(BASE["soglia"])
        p._cambio_soglia(BASE["soglia"])
        attendi(lambda: not p.lavoro_calcolo.attivo, 60, "dipolo 8 EeV")
        # sorgente dei neutrini
        p.t_sorgente.set("TXS 0506+056")
        p._cambio_sorgente("TXS 0506+056")
        buono = attendi(lambda: p.lavoro_nu is not None and not p.lavoro_nu.attivo, 120, "mappa TXS")
        esiti.append(("mappa dei neutrini attorno a TXS 0506+056", buono and abs(p.ris["mappa_nu"]["ra0"] - 77.36) < 0.1, ""))
        p.t_sorgente.set(BASE["sorgente"])
        p._cambio_sorgente(BASE["sorgente"])
        attendi(lambda: not p.lavoro_nu.attivo, 120, "mappa NGC 1068")
        # scheda PDF
        p.salva_scheda()
        attendi(lambda: p.lavoro_scheda is not None and not p.lavoro_scheda.attivo, 120, "scheda")
        pdf = list(p.cartella.glob("*.pdf")) if p.cartella else []
        esiti.append(("scheda PDF + PNG + CSV", bool(pdf) and pdf[0].stat().st_size > 50000 and
                      len(list(p.cartella.glob("*.png"))) == 6 and len(list(p.cartella.glob("*.csv"))) == 1,
                      f"{pdf[0].stat().st_size // 1024} kB" if pdf else "manca"))
        # pagina della pioggia (senza aprire il browser)
        p.apri_pioggia(apri=False)
        attendi(lambda: p.lavoro_pagina is not None and not p.lavoro_pagina.attivo, 120, "pagina")
        js = p.pagina.parent / "dati_pioggia.js" if p.pagina else None
        esiti.append(("pagina «La pioggia dal cosmo»", bool(js) and js.exists() and js.stat().st_size > 200000 and
                      "DATI_PIOGGIA" in js.read_text("utf-8")[:400], f"{js.stat().st_size // 1024} kB" if js and js.exists() else ""))
        # finestra a 100/150/200 % (regola 23c: davanti alle altre finestre)
        print("--- 3. Controllo della finestra (libreria comune)")
        p.schede.select(p.schede.tabs()[0])
        fc.aspetta(r, 0.5)
        try:
            r.attributes("-topmost", True)
            r.lift()
            r.focus_force()
        except Exception:  # noqa: BLE001
            pass
        controlli, problemi = fc.controlla_finestra(p.f)
        try:
            r.attributes("-topmost", False)
        except Exception:  # noqa: BLE001
            pass
        esiti.append(("finestra", not problemi, f"{controlli} controlli, {len(problemi)} problemi"))
    esiti.append(("nessun errore nella finestra", not p.errori, "; ".join(p.errori)[:300]))
    print("--- RIASSUNTO")
    for nome, ok, nota in esiti:
        print(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {nota}" if nota else ""))
    tutti_ok = all(e[1] for e in esiti)
    print(f"{sum(e[1] for e in esiti)}/{len(esiti)} – " + ("AUTOTEST SUPERATO" if tutti_ok else "AUTOTEST NON SUPERATO"))
    try:
        p.f.chiudi()
    except Exception:  # noqa: BLE001
        pass
    return 0 if tutti_ok else 1


def main():
    ap = argparse.ArgumentParser(description=f"{NOME} {VERSIONE} – © 2026 Edoardo Battistel")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--scala", type=int, choices=(100, 125, 150, 175, 200))
    ap.add_argument("--pioggia", action="store_true", help="prepara e apre la pagina 3D, senza finestra")
    ap.add_argument("--salvaschermo", action="store_true", help="la pioggia a tutto schermo senza riquadri")
    ap.add_argument("--scheda", action="store_true", help="scheda PDF + PNG + CSV, senza finestra")
    ap.add_argument("--dati", help="cartella dei dati (predefinita ~/Scrivania/Astronomia/Messaggeri)")
    args = ap.parse_args()
    scala = args.scala / 100 if args.scala else None
    if args.autotest:
        try:
            return autotest(scala, args.dati)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            print("AUTOTEST NON SUPERATO (eccezione)")
            return 1
    if args.pioggia or args.scheda or args.salvaschermo:
        return senza_finestra(args)
    Programma(scala=scala, cartella_dati=args.dati).avvia()
    return 0


if __name__ == "__main__":
    sys.exit(main())
