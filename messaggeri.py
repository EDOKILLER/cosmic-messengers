#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Messaggeri dal cosmo 1.1 – raggi cosmici (Auger) e neutrini (IceCube)
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1.
Uso:
    python3 messaggeri.py                  finestra
    python3 messaggeri.py --autotest       prove dei calcoli + finestra (controlla_finestra)
    python3 messaggeri.py --scala 200      dimensione del testo all'avvio
    python3 messaggeri.py --pioggia        prepara e apre «La pioggia dal cosmo», senza finestra
    python3 messaggeri.py --salvaschermo   la pioggia a tutto schermo, senza riquadri (si chiude con Esc/F11 del browser)
    python3 messaggeri.py --scheda         scheda PDF + PNG + CSV (con la scansione del cielo Nord), senza finestra
    python3 messaggeri.py --sciame         lo sciame in 3D (raggio cosmico o neutrino), senza finestra
    python3 messaggeri.py --viaggio        il viaggio verso le sorgenti, senza finestra
    python3 messaggeri.py --video          registra la pioggia e la salva in MP4, senza finestra
    python3 messaggeri.py --sfondo         esporta lo sfondo animato in ~/Immagini/Messaggeri_sfondo
    (con --dati CARTELLA per usare un'altra cartella dei dati)
"""
import argparse
import glob
import os
import subprocess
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
     "con questi dati, 4,2 sigma nel 2022 con dati migliori. Il programma lo cerca in due modi: con la sola direzione "
     "delle tracce e con anche l'energia del muone (aree efficaci e matrici di risoluzione pubblicate, indice spettrale γ "
     "libero), come IceCube. Con l'energia i neutrini molto energetici, rari nel fondo atmosferico, pesano di più."),
    ("La scansione del cielo Nord", "La stessa verosimiglianza calcolata su oltre 21 000 punti del cielo Nord: il punto più "
     "caldo dice dove c'è più segnale. IceCube nel 2020 lo trovò a 0,35° da NGC 1068. Senza contare i tentativi (tanti "
     "punti = tante occasioni di un caso fortunato) le significatività locali sembrano più alte di quanto sono."),
    ("Lo sciame e il viaggio", "«Lo sciame in 3D» mostra come un raggio cosmico vero del catalogo diventa miliardi di "
     "particelle nell'atmosfera e accende i serbatoi di Auger, e come un neutrino vero di IceCat-1 diventa una scia di "
     "luce nel ghiaccio del Polo Sud. «Il viaggio verso le sorgenti» mostra le galassie vicine con le distanze vere e "
     "perché i raggi cosmici arrivano deviati mentre i neutrini arrivano dritti."),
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
        self.lavoro_scansione = None
        self.lavoro_video = None
        self.video_file = None
        self.sfondo_file = None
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
        riga = fc.RigaPulsanti(i)
        self.b_sciame = riga.pulsante("Lo sciame in 3D", lambda: self.apri_pioggia(pagina="sciame.html"))
        col.aggiungi(riga)
        riga = fc.RigaPulsanti(i)
        self.b_viaggio = riga.pulsante("Il viaggio verso le sorgenti", lambda: self.apri_pioggia(pagina="viaggio.html"))
        col.aggiungi(riga)
        self.info = col.aggiungi(fc.Etichetta(i, "Carico i dati…"))
        soglia = self.imp.get("soglia") if self.imp.get("soglia") in SOGLIE else BASE["soglia"]
        self.t_soglia = col.aggiungi(fc.RigaTendina(i, "Energia minima per il dipolo", list(SOGLIE),
                                                    tk.StringVar(f.radice, value=soglia), larga=True,
                                                    comando=self._cambio_soglia))
        sorg = self.imp.get("sorgente") if self.imp.get("sorgente") in mm.SORGENTI_NU else BASE["sorgente"]
        self.t_sorgente = col.aggiungi(fc.RigaTendina(i, "Sorgente di neutrini (mappa)", mm.SORGENTI_NU,
                                                      tk.StringVar(f.radice, value=sorg), comando=self._cambio_sorgente))
        riga = fc.RigaPulsanti(i)
        self.b_scansione = riga.pulsante("Scansione del cielo Nord", self.scansione)
        col.aggiungi(riga)
        # video e sfondo nella colonna: con cinque pulsanti nella barra in basso, al 200 % l'ultimo finiva coperto (autotest 8/12)
        riga = fc.RigaPulsanti(i)
        self.b_video = riga.pulsante("Video MP4", self.video)
        col.aggiungi(riga)
        riga = fc.RigaPulsanti(i)
        self.b_sfondo = riga.pulsante("Sfondo animato", self.sfondo)
        col.aggiungi(riga)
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
                                         ("neutrini", "Neutrini", mm.disegna_neutrini, "icecube_sources"),
                                         ("nord", "Cielo Nord", mm.disegna_cielo_nord, "icecube_northern_sky_scan")):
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
        b.pulsante("Apri la cartella dei risultati", self.apri_cartella)
        b.pulsante("Esci", f.chiudi)
        for w in self._pulsanti_dati():
            w.state(["disabled"])

    def _pulsanti_dati(self):
        return (self.b_pioggia, self.b_sciame, self.b_viaggio, self.b_scheda, self.b_video, self.b_sfondo, self.b_scansione)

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
        for w in self._pulsanti_dati():
            w.state(["!disabled"])
        if self.d.risposta is None:
            self.b_scansione.state(["disabled"])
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
        if d.icecube is not None and d.risposta is None:
            self.suggerimento.mostra("Per i neutrini con l'energia e la scansione del cielo servono le matrici di risoluzione "
                                     "di IceCube: lancia la prova di rete con --con-smearing.")
        elif dp and dp["sigma"] < 2:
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
    def apri_pioggia(self, apri=True, pagina="pioggia.html"):
        if self.d is None:
            return
        dest = mm.DATI / "pagina" if not self.autotest else Path(tempfile.mkdtemp(prefix="messaggeri_pagina_"))
        d, ris = self.d, self.ris

        def fine(v):
            self.pagina, n = v
            file = self.pagina.parent / pagina
            self.avvisa(f"pagine pronte: {n} particelle; apro {pagina}")
            if apri and not self.autotest:
                if not apri_nel_browser(file):
                    self.f.messaggio("Messaggeri dal cosmo", f"Apri questo file nel browser:\n{file}")
        self.lavoro_pagina = self.fc.Lavoro(self.f, lambda avvisa, fermo: mm.prepara_pagine(d, ris, dest, risorsa("")),
                                            al_termine=fine, al_errore=lambda t: self._errore("Pagina non preparata", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_pioggia, self.b_sciame, self.b_viaggio])

    def scansione(self):
        if self.d is None or self.d.risposta is None or (self.lavoro_scansione is not None and self.lavoro_scansione.attivo):
            return
        d = self.d

        def fine(sc):
            self.ris["scansione"] = sc
            self._mostra()
            self.schede.select(self.schede.tabs()[6])
            c = sc["caldi"][0] if sc and sc["caldi"] else None
            if c:
                v = mm.nome_vicino(c["ra"], c["dec"])
                self.avvisa(f"cielo Nord: punto più caldo RA {c['ra']:.1f}°, Dec {c['dec']:+.1f}°, TS {c['TS']:.1f}"
                            + (f" ({v[1]:.1f}° da {v[0]})" if v else ""))
        self.lavoro_scansione = self.fc.Lavoro(self.f, lambda avvisa, fermo: mm.scansione_nord(d, avvisa, fermo), al_termine=fine,
                                               al_errore=lambda t: self._errore("Scansione non riuscita", t),
                                               al_messaggio=self.avvisa, pulsanti=[self.b_scansione])

    def video(self):
        if self.d is None or (self.lavoro_video is not None and self.lavoro_video.attivo):
            return
        if not self.autotest and not self.f.domanda("Video MP4", "Si apre una finestra del browser che registra la pioggia dal 2004 al "
                                                   "2023 (circa un minuto e mezzo, 1920×1080). Non chiuderla finché non lo dice: "
                                                   "alla fine il programma salva il video in MP4 nella cartella dei risultati. Procedo?"):
            return
        if self.cartella is None:
            self.cartella = mm.cartella_risultati()
        d, ris, cartella = self.d, self.ris, self.cartella

        def lavoro(avvisa, fermo):
            dest = mm.DATI / "pagina"
            mm.prepara_pagine(d, ris, dest, risorsa(""))
            return registra_video(dest / "pioggia.html", cartella, avvisa, fermo)

        def fine(p):
            self.video_file = p
            self.avvisa(f"video salvato: {Path(p).name}")
            self.f.messaggio("Video salvato", f"Ho salvato il video:\n{p}")
        self.lavoro_video = self.fc.Lavoro(self.f, lavoro, al_termine=fine, al_errore=lambda t: self._errore("Video non riuscito", t),
                                           al_messaggio=self.avvisa, pulsanti=[self.b_video])

    def sfondo(self):
        if self.d is None:
            return
        try:
            p = esporta_sfondo(self.d, self.ris, Path(tempfile.mkdtemp(prefix="messaggeri_sfondo_")) if self.autotest else None)
        except Exception as e:  # noqa: BLE001
            self._errore("Sfondo non esportato", f"{type(e).__name__}: {e}")
            return
        self.sfondo_file = p
        self.avvisa(f"sfondo animato: {p.name}")
        if not self.autotest:
            self.f.messaggio("Sfondo animato", f"Ho preparato la pagina dello sfondo animato:\n{p}\n\nSu Windows: Lively Wallpaper "
                             "(da GitHub, gratuito) → «Aggiungi sfondo» → scegli questo file. Su Ubuntu: Hidamari (Flathub), "
                             "modalità pagina web. Lo sfondo gira da solo, senza riquadri, e ricomincia alla fine dei vent'anni.")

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


def apri_nel_browser(pagina, schermo_intero=False, modo="", extra="", finestra=None):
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
    url = Path(pagina).resolve().as_uri() + (f"?modo={modo}{extra}" if modo else "")
    for prog in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(prog):
            arg = [prog, f"--app={url}", "--allow-file-access-from-files"]
            if schermo_intero:
                arg.insert(1, "--start-fullscreen")
            if finestra:
                arg.insert(1, f"--window-size={finestra[0]},{finestra[1]}")
            subprocess.Popen(arg, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    if shutil.which("firefox"):
        subprocess.Popen(["firefox", "--new-window", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return False


def cartella_scaricati():
    try:
        r = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return Path(r.stdout.strip())
    except Exception:  # noqa: BLE001
        pass
    for nome in ("Scaricati", "Downloads"):
        if (Path.home() / nome).is_dir():
            return Path.home() / nome
    return Path.home()


def converti_mp4(webm, mp4):
    """WebM (registrato dal browser) → MP4 H.264, leggibile ovunque."""
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg non trovato: installalo con «sudo apt install ffmpeg» (il video WebM resta in " + str(webm) + ")")
    env = dict(os.environ)
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    r = subprocess.run([ff, "-y", "-v", "error", "-i", str(webm), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-r", "30", str(mp4)],
                       capture_output=True, text=True, env=env, timeout=1800)
    if r.returncode != 0 or not Path(mp4).exists():
        raise RuntimeError("ffmpeg non è riuscito: " + (r.stderr or "")[-800:])
    return Path(mp4)


def registra_video(pagina, cartella, avvisa=print, fermo=None, secondi_per_anno=4, attesa_max=600):
    """Apre la pioggia in modo «video» (il browser registra e scarica pioggia_dal_cosmo.webm), aspetta il file
    nella cartella Scaricati e lo converte in MP4 nella cartella dei risultati."""
    scaricati = cartella_scaricati()
    inizio = time.time()
    prima = {p: os.path.getmtime(p) for p in glob.glob(str(scaricati / "pioggia_dal_cosmo*.webm"))}
    if not apri_nel_browser(pagina, modo="video", extra=f"&secondi={secondi_per_anno}", finestra=(1920, 1080)):
        raise RuntimeError("nessun browser trovato (Chromium, Chrome o Firefox)")
    avvisa(f"registrazione in corso nel browser (circa {20 * secondi_per_anno + 5} s)…")
    trovato = None
    while time.time() - inizio < attesa_max:
        if fermo is not None and fermo.is_set():
            raise RuntimeError("registrazione interrotta")
        for p in glob.glob(str(scaricati / "pioggia_dal_cosmo*.webm")):
            if p not in prima or os.path.getmtime(p) > prima[p]:
                trovato = Path(p)
        if trovato is not None:
            d1 = trovato.stat().st_size
            time.sleep(2)
            if trovato.exists() and trovato.stat().st_size == d1 and d1 > 0:
                break
        time.sleep(1)
    else:
        raise RuntimeError(f"il video non è arrivato in {scaricati} entro {attesa_max // 60} minuti")
    avvisa("converto il video in MP4…")
    mp4 = converti_mp4(trovato, Path(cartella) / "pioggia_dal_cosmo.mp4")
    try:
        trovato.unlink()
    except OSError:
        pass
    return mp4


def esporta_sfondo(d, ris, cartella=None):
    """Copia le pagine in ~/Immagini/Messaggeri_sfondo e scrive sfondo.html (la pioggia senza riquadri, che ricomincia da sola)."""
    if cartella is None:
        immagini = Path.home() / "Immagini"
        try:
            r = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                immagini = Path(r.stdout.strip())
        except Exception:  # noqa: BLE001
            pass
        cartella = immagini / "Messaggeri_sfondo"
    cartella = Path(cartella)
    mm.prepara_pagine(d, ris, cartella, risorsa(""))
    html = (cartella / "pioggia.html").read_text(encoding="utf-8")
    riga = 'const MODO = PARAM.get("modo") || "";'
    if riga not in html:
        raise RuntimeError("pioggia.html non riconosciuta")
    (cartella / "sfondo.html").write_text(html.replace(riga, 'const MODO = PARAM.get("modo") || "sfondo";'), encoding="utf-8")
    return cartella / "sfondo.html"


# =========================================================================== senza finestra
def senza_finestra(args):
    import matplotlib
    matplotlib.use("Agg")
    d = mm.carica_tutto(args.dati or mm.DATI, print)
    ris = mm.calcola_tutto(d, print)
    if args.scheda:
        ris["scansione"] = mm.scansione_nord(d, print)
    print(mm.testo_risultati(d, ris, "it"))
    if args.sciame or args.viaggio:
        pagina, n = mm.prepara_pagine(d, ris, mm.DATI / "pagina", risorsa(""))
        apri_nel_browser(pagina.parent / ("sciame.html" if args.sciame else "viaggio.html"))
    if args.video:
        c = mm.cartella_risultati()
        mm.prepara_pagine(d, ris, mm.DATI / "pagina", risorsa(""))
        print("video:", registra_video(mm.DATI / "pagina" / "pioggia.html", c, print))
    if args.sfondo:
        print("sfondo:", esporta_sfondo(d, ris))
    if args.scheda:
        for p in mm.salva_scheda(d, ris, mm.cartella_risultati()):
            print("salvato:", p)
    if args.pioggia or args.salvaschermo:
        pagina, n = mm.prepara_pagine(d, ris, mm.DATI / "pagina", risorsa(""))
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
        for k, t in enumerate(p.schede.tabs()[:7]):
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
                      len(list(p.cartella.glob("*.png"))) == 7 and len(list(p.cartella.glob("*.csv"))) == 1,
                      f"{pdf[0].stat().st_size // 1024} kB" if pdf else "manca"))
        # neutrini con l'energia e scansione del cielo Nord
        ne = p.ris.get("nu_energia") or []
        n1068 = next((x for x in ne if x["nome"] == "NGC 1068"), None)
        esiti.append(("neutrini con l'energia (matrici di risoluzione)", n1068 is not None and 30 < n1068["ns"] < 90,
                      f"NGC 1068: ns {n1068['ns']:.1f}, γ {n1068['gamma']:.2f}, TS {n1068['TS']:.1f}" if n1068 else
                      "mancano le matrici: prova di rete con --con-smearing"))
        if p.d.risposta is not None:
            t0 = time.time()
            p.scansione()
            attendi(lambda: p.lavoro_scansione is not None and not p.lavoro_scansione.attivo, 600, "scansione")
            sc = p.ris.get("scansione")
            c = sc["caldi"][0] if sc and sc["caldi"] else None
            v = mm.nome_vicino(c["ra"], c["dec"]) if c else None
            esiti.append(("scansione del cielo Nord: punto più caldo vicino a NGC 1068", bool(v) and v[0] == "NGC 1068",
                          f"RA {c['ra']:.1f}, Dec {c['dec']:+.1f}, TS {c['TS']:.1f}, {time.time() - t0:.0f} s" if c else ""))
        # pagine (senza aprire il browser)
        p.apri_pioggia(apri=False)
        attendi(lambda: p.lavoro_pagina is not None and not p.lavoro_pagina.attivo, 120, "pagine")
        js = p.pagina.parent / "dati_pioggia.js" if p.pagina else None
        testo_js = js.read_text("utf-8") if js and js.exists() else ""
        esiti.append(("pagina «La pioggia dal cosmo»", bool(js) and js.stat().st_size > 200000 and "DATI_PIOGGIA" in testo_js[:400],
                      f"{js.stat().st_size // 1024} kB" if js and js.exists() else ""))
        esiti.append(("pagine «Lo sciame» e «Il viaggio» con i loro dati",
                      bool(js) and (p.pagina.parent / "sciame.html").exists() and (p.pagina.parent / "viaggio.html").exists()
                      and '"catalogo":[{' in testo_js and '"universo":[{' in testo_js and "IC170922A" in testo_js, ""))
        p.sfondo()
        esiti.append(("sfondo animato", p.sfondo_file is not None and "|| \"sfondo\"" in p.sfondo_file.read_text("utf-8"),
                      str(p.sfondo_file.name) if p.sfondo_file else ""))
        if shutil.which("ffmpeg"):
            prova = Path(tempfile.mkdtemp(prefix="messaggeri_video_"))
            rv = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30", "-t", "2",
                                 "-c:v", "libvpx-vp9", str(prova / "prova.webm")], capture_output=True, timeout=120,
                                env=fc.ambiente_esterno())
            try:
                mp4 = converti_mp4(prova / "prova.webm", prova / "prova.mp4") if rv.returncode == 0 else None
                esiti.append(("conversione del video WebM → MP4 (ffmpeg)", bool(mp4) and mp4.stat().st_size > 1000,
                              f"{mp4.stat().st_size // 1024} kB" if mp4 else (rv.stderr or b"")[-200:].decode("utf-8", "replace")))
            except Exception as e:  # noqa: BLE001
                esiti.append(("conversione del video WebM → MP4 (ffmpeg)", False, str(e)[:200]))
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
    ap.add_argument("--sciame", action="store_true", help="lo sciame in 3D nel browser, senza finestra")
    ap.add_argument("--viaggio", action="store_true", help="il viaggio verso le sorgenti nel browser, senza finestra")
    ap.add_argument("--video", action="store_true", help="registra la pioggia e la salva in MP4")
    ap.add_argument("--sfondo", action="store_true", help="esporta lo sfondo animato in ~/Immagini/Messaggeri_sfondo")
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
    if args.pioggia or args.scheda or args.salvaschermo or args.sciame or args.viaggio or args.video or args.sfondo:
        return senza_finestra(args)
    Programma(scala=scala, cartella_dati=args.dati).avvia()
    return 0


if __name__ == "__main__":
    sys.exit(main())
