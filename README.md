# Cosmic Messengers (Messaggeri dal cosmo)

**Watch twenty years of the most energetic particles in the Universe rain onto the sky, one by one, in the order they really arrived** – ultra-high-energy cosmic rays from the Pierre Auger Observatory and neutrinos from IceCube, from their open data.

![The cosmic rain after twenty years: 23,296 real particles on the celestial sphere](docs/img/cosmic_rain.png)

*Interface in Italian, scientific results (PDF, plots, CSV) in English.*

## What it does

**The cosmic rain** (`pioggia.html`, WebGL, no libraries) – the whole sky as a sphere seen from outside, with a procedural Milky Way, the galactic centre and nearby galaxies (Cen A, M 87, NGC 253, M 82, NGC 1068, TXS 0506+056, …). The real particles fall onto it in time order, 2004–2023, like drops that leave a mark:

- **gold** – Auger cosmic rays above 4 EeV (the public 10 % sample);
- **orange, with a flash** – the 109 highest-energy Auger events (46 to 166 EeV);
- **blue** – the most energetic IceCube muon tracks 2008–2018;
- **white rings** – IceCat-1 neutrino alerts (ring size = probability of being astrophysical).

While they pile up, a smoothed map (red = more than expected, blue = fewer) of the cosmic rays above 8 EeV builds up on the sphere, using the detector exposure. Optional sound (each arrival is a note, pitch = energy, pan = position), dipole arrows (published and measured), galaxy cards on mouse-over with distances, a clickable time line, and a screensaver mode (`pioggia.html?modo=salvaschermo`).

**The physics behind it** (control window built with Tk and matplotlib):

- **Auger large-scale anisotropy** – 3D dipole by maximum likelihood with the exposure of vertical (θ ≤ 60°) and inclined (60–80°) events, plus the classical Rayleigh analysis in right ascension, at 4/8/16/32 EeV;
- **energy spectrum** E³J(E) from the SD-750 and SD-1500 arrays with the released exposure, fitted with an ankle and a suppression (half-flux energy E½);
- **Centaurus A** – highest-energy events within 27° against an exposure-weighted isotropic sky;
- **neutrino point sources** – unbinned spatial likelihood (n_s, TS) at known sources with the background from the declination band, and a TS map around the chosen source;
- a 7-page PDF summary, PNG plots and a CSV of the results.

## Tested on real data

| Quantity | This program (open data) | Published |
|---|---|---|
| IceCube tracks in the 10-year release | 1,134,450 | 1,134,450 |
| Neutrinos from NGC 1068 (n_s) | **52.0** (TS 18.2) | 50.4 (IceCube 2020) |
| PKS 1424+240 (n_s) | 38.7 (TS 8.9) | 41.5 |
| GB6 J1542+6129 (n_s) | 28.0 (TS 8.6) | 29.7 |
| TXS 0506+056 (n_s) | 16.5 (TS 1.9) | 12.3 |
| Spectrum: ankle | 5.8 ± 0.4 EeV | 5.0 EeV (Auger 2020) |
| Spectrum: half-flux energy E½ | 26 ± 9 EeV | 22.7 EeV |
| Events ≥ 46 EeV within 27° of Cen A | 16 (10.2 expected) | 4 σ with all events ≥ 38 EeV (Auger 2022) |
| Dipole above 8 EeV | 3.3 ± 3.3 % | 6.5 % (Auger 2017, 5.2 σ) |

The neutrino likelihood uses directions only (no energy term), so it is less sensitive than the IceCube analysis, but the fitted numbers of signal neutrinos agree. **The Auger open data are 10 % of the events**, so the uncertainties are about √10 ≈ 3 times larger than in the published analyses: the dipole is compatible with the published value but not significant on its own, and the program says so (the cosmic rain shows the published dipole as an arrow).

![Neutrinos around NGC 1068](docs/img/neutrinos.png)

![The energy spectrum of cosmic rays](docs/img/spectrum.png)

![The highest-energy events and Centaurus A](docs/img/centaurus_a.png)

## Quick start (Ubuntu)

1. Get the data with the network test of the project (`prova_rete.py`, not included here) or by hand into `~/Scrivania/Astronomia/Messaggeri/`:
   - `auger/release_10488964/summary.zip` and `auger/ausiliari/sd*exposure*.csv` (Auger Open Data, Zenodo 10488964);
   - `auger/catalogo/auger_catalogSD.csv` (https://opendata.auger.org/catalog/);
   - `icecube_10anni/events/*.csv` (IceCube 10-year data, Harvard Dataverse);
   - `icecat1/IceCube_Gold_Bronze_Tracks.csv` (IceCat-1, Harvard Dataverse).
   The small Auger files are downloaded automatically if missing; `--dati FOLDER` uses another folder.
2. `pip install -r requirements.txt` (and `python3-tk`), then:

```
python3 messaggeri.py                 # control window
python3 messaggeri.py --pioggia       # just the cosmic rain in the browser
python3 messaggeri.py --salvaschermo  # the cosmic rain full screen, no panels
python3 messaggeri.py --scheda        # PDF + PNG + CSV, no window
python3 messaggeri.py --autotest      # tests of the calculations and of the window
bash crea_eseguibile_ubuntu.sh        # autotest, PyInstaller build, menu and desktop launcher
```

In the cosmic rain: drag to rotate, wheel or ↑/↓ to move closer or away, ←/→ to move sideways, space = pause, H = hide panels, double click = auto-rotation.

## Files

| File | |
|---|---|
| `messaggeri.py` | control window, command line, autotest |
| `motore_messaggeri.py` | data reading, exposure, dipole, spectrum, Cen A, neutrino likelihood, plots, PDF |
| `pioggia.html` | the cosmic rain (WebGL page; the program writes `dati_pioggia.js` next to it) |
| `finestra_comune.py` | shared Tk window library (version 1.1) of the author's programs |
| `messaggeri.png` | icon |
| `crea_eseguibile_ubuntu.sh` | build and install script |
| `LEGGIMI.md` | Italian notes |

No data are included in this repository.

## Data and credits

Please cite the data as the collaborations ask:

- Pierre Auger Observatory Open Data, release 3 (2024), DOI [10.5281/zenodo.4487612](https://doi.org/10.5281/zenodo.4487612) – 10 % of the events. *The Pierre Auger Collaboration does not endorse or guarantee work done with its open data.*
- Pierre Auger Collaboration, catalog of the highest-energy cosmic rays, ApJS 264, 50 (2023).
- IceCube Collaboration, 10-year point-source data, DOI [10.7910/DVN/VKL316](https://doi.org/10.7910/DVN/VKL316); PRL 124, 051103 (2020); arXiv:2101.09836.
- IceCube Collaboration, IceCat-1, DOI [10.7910/DVN/SCRUCD](https://doi.org/10.7910/DVN/SCRUCD); ApJS 269, 25 (2023).

Comparison values: Pierre Auger Collaboration, Science 357, 1266 (2017); PRD 102, 062005 (2020); ApJ 935, 170 (2022). Exposure: P. Sommers, Astropart. Phys. 14, 271 (2001).

## Version

1.0 (2026-12-07) – first version. Status: stable (autotest 10/10 for the script and the executable).

## License

BSD 3-Clause – © 2026 Edoardo Battistel
