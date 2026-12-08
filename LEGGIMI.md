# Messaggeri dal cosmo 1.0

Raggi cosmici di energia estrema (Osservatorio Pierre Auger) e neutrini (IceCube) dai dati aperti delle due collaborazioni.
© 2026 Edoardo Battistel · licenza BSD-3

## Cosa fa
- **La pioggia dal cosmo** (pagina 3D WebGL): il cielo intero come una sfera, con la Via Lattea e le galassie vicine; le particelle vere arrivano una alla volta nell'ordine degli anni (2004–2023), come gocce che lasciano un segno. Gialle = raggi cosmici Auger (10 % pubblico, ≥ 4 EeV), arancioni = i 109 più energetici (≥ 46 EeV), azzurre = tracce IceCube più energetiche, bianche con alone = allarmi IceCat-1. La mappa lisciata (rosso/blu) dei raggi cosmici sopra 8 EeV si forma mentre arrivano. Suono facoltativo (altezza = energia), frecce del dipolo, schede delle galassie al passaggio del mouse. Frecce della tastiera: su/giù = avvicinarsi/allontanarsi, sinistra/destra = spostarsi di lato; spazio = pausa; H = nasconde i riquadri; doppio clic = rotazione automatica. `pioggia.html?modo=salvaschermo` = senza riquadri, ricomincia da sola.
- **Calcoli** (risultati in inglese nella scheda PDF): dipolo 3D di Auger a massima verosimiglianza con l'esposizione (verticali + inclinati) e analisi di Rayleigh in RA; spettro E³J con caviglia ed E½; eventi più energetici attorno a Centaurus A contro l'isotropia; verosimiglianza spaziale dei neutrini alle sorgenti note (NGC 1068, TXS 0506+056, PKS 1424+240, GB6 J1542+6129, NGC 4151, …) e mappa TS.

## Uso
    python3 messaggeri.py                 finestra
    python3 messaggeri.py --autotest      prove dei calcoli e della finestra
    python3 messaggeri.py --pioggia       solo la pagina 3D (senza finestra)
    python3 messaggeri.py --salvaschermo  la pioggia a tutto schermo
    python3 messaggeri.py --scheda        scheda PDF + PNG + CSV (senza finestra)
    bash crea_eseguibile_ubuntu.sh        autotest, compilazione, installazione (menu e Scrivania)

I dati vengono dalla prova di rete (`../prova_rete/prova_rete.py`) in `~/Scrivania/Astronomia/Messaggeri/`.
Risultati in `~/Scrivania/Astronomia/Messaggeri/Risultati/<data>/`, la pagina in `~/Scrivania/Astronomia/Messaggeri/pagina/`.

## Dati (da citare)
- Pierre Auger Observatory Open Data, release 3 (2024), DOI 10.5281/zenodo.4487612 – 10 % degli eventi
- Catalogo Auger degli eventi più energetici: ApJS 264, 50 (2023)
- IceCube 10-year point-source data 2008–2018: DOI 10.7910/DVN/VKL316, PRL 124, 051103 (2020), arXiv:2101.09836
- IceCat-1: DOI 10.7910/DVN/SCRUCD, ApJS 269, 25 (2023)

La Pierre Auger Collaboration non approva né garantisce lavori fatti con i suoi dati aperti.
