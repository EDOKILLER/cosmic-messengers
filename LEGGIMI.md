# Messaggeri dal cosmo 1.3

Raggi cosmici di energia estrema (Osservatorio Pierre Auger) e neutrini (IceCube) dai dati aperti delle due collaborazioni.
© 2026 Edoardo Battistel · licenza BSD-3

## Novità della 1.3 (8/12/2026)

- Pioggia: il riquadro delle spiegazioni a destra (e quello dei conteggi) finisce sopra la linea del tempo e scorre se il testo è lungo: la linea non passa più sopra le scritte.

## Novità della 1.2 (8/12/2026)
- Pioggia: la linea del tempo resta sempre sopra il riquadro dei comandi (con lo schermo ingrandito i comandi vanno su due righe e la coprivano).
- Viaggio: le linee del neutrino e del raggio cosmico si vedono anche quando la sorgente è alle spalle della telecamera; per le sorgenti oltre l'orizzonte la telecamera non si avvicina più alla Via Lattea.
- Finestra: «Video MP4» e «Sfondo animato» nella colonna di sinistra (al 200 % il quinto pulsante della barra in basso finiva coperto).

## Novità della 1.1 (8/12/2026)
- **Lo sciame in 3D** (`sciame.html`): un raggio cosmico vero del catalogo (energia, angolo, Xmax degli eventi ibridi) colpisce l'atmosfera, diventa miliardi di particelle e accende i serbatoi della rete di Auger (1,5 km); profilo di Gaisser-Hillas e luce di fluorescenza. Per IceCube: il muone di un allarme vero di IceCat-1 (anche IC170922A di TXS 0506+056) attraversa il ghiaccio e la luce Čerenkov accende i sensori, colorati dal rosso al blu secondo il tempo. Nella pioggia, un clic su una pallina arancione o su un cerchio bianco apre lo sciame di quell'evento.
- **Il viaggio verso le sorgenti** (`viaggio.html`): l'universo vicino in 3D con le distanze vere (fino all'ammasso della Chioma e a TXS 0506+056), l'orizzonte dei raggi cosmici sopra 60 EeV, il neutrino che arriva dritto e il raggio cosmico che arriva deviato (protone, elio, azoto o ferro; 20–120 EeV; campo tra le galassie 0,1–10 nG) e il «cielo piccolo» con dove arriverebbero 300 raggi cosmici dalla stessa sorgente.
- **Neutrini con l'energia** (`motore_neutrini.py`): la verosimiglianza di IceCube con l'energia del muone (aree efficaci + matrici di risoluzione della release, γ libero, stagione per stagione) e la **scansione del cielo Nord** (21 662 punti, ~30 s). Servono le matrici di risoluzione: `python3 ../prova_rete/prova_rete.py --con-smearing` (292 MB).
- **Video MP4**: la pioggia si registra nel browser (1920×1080, circa un minuto e mezzo) e il programma la converte in MP4 con ffmpeg nella cartella dei risultati.
- **Sfondo animato**: `~/Immagini/Messaggeri_sfondo/sfondo.html` per Lively Wallpaper (Windows) o Hidamari (Ubuntu).

## Uso
    python3 messaggeri.py                 finestra
    python3 messaggeri.py --autotest      prove dei calcoli e della finestra
    python3 messaggeri.py --pioggia       la pioggia dal cosmo (senza finestra)
    python3 messaggeri.py --sciame        lo sciame in 3D
    python3 messaggeri.py --viaggio       il viaggio verso le sorgenti
    python3 messaggeri.py --salvaschermo  la pioggia a tutto schermo
    python3 messaggeri.py --video         video MP4 della pioggia
    python3 messaggeri.py --sfondo        sfondo animato
    python3 messaggeri.py --scheda        scheda PDF + PNG + CSV con la scansione del cielo Nord
    bash crea_eseguibile_ubuntu.sh        autotest, compilazione, installazione (menu e Scrivania)

I dati vengono dalla prova di rete (`../prova_rete/prova_rete.py`) in `~/Scrivania/Astronomia/Messaggeri/`.
Risultati in `~/Scrivania/Astronomia/Messaggeri/Risultati/<data>/`, le pagine in `~/Scrivania/Astronomia/Messaggeri/pagina/`.

## Dati (da citare)
- Pierre Auger Observatory Open Data, release 3 (2024), DOI 10.5281/zenodo.4487612 – 10 % degli eventi
- Catalogo Auger degli eventi più energetici: ApJS 264, 50 (2023)
- IceCube 10-year point-source data 2008–2018: DOI 10.7910/DVN/VKL316, PRL 124, 051103 (2020), arXiv:2101.09836
- IceCat-1: DOI 10.7910/DVN/SCRUCD, ApJS 269, 25 (2023)

La Pierre Auger Collaboration non approva né garantisce lavori fatti con i suoi dati aperti.
