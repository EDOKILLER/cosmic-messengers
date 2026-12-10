#!/bin/bash
# Messaggeri dal cosmo 1.1 – autotest, compilazione con PyInstaller e installazione su Ubuntu
# © 2026 Edoardo Battistel · licenza BSD-3
# Uso: bash crea_eseguibile_ubuntu.sh   (dalla cartella versione_1.0; chiudere prima il programma)
set -e
cd "$(dirname "$0")"
QUI="$(pwd)"
PY="$HOME/Claude/Astropy/venv_compila/bin/python"
NOME="MessaggeriCosmo"
CLASSE="Messaggericosmo"          # classe vera della finestra Tk (solo l'iniziale maiuscola)

echo "=== Messaggeri dal cosmo 1.1 – $(date '+%d/%m/%Y %H:%M') ==="
if pgrep -f "$HOME/.local/bin/$NOME" >/dev/null 2>&1; then
    echo "Il programma è aperto: chiudilo prima (altrimenti «File di testo occupato»)."; exit 1
fi
for f in messaggeri.py motore_messaggeri.py motore_neutrini.py finestra_comune.py pioggia.html sciame.html viaggio.html messaggeri.png; do
    [ -f "$f" ] || { echo "Manca $f"; exit 1; }
done
grep -q 'VERSIONE_FINESTRA = "1.1"' finestra_comune.py || echo "ATTENZIONE: finestra_comune.py non è la 1.1"

echo "--- 1. Autotest dello script (Python di sistema)"
python3 messaggeri.py --autotest 2>&1 | tee autotest_script.txt
grep -q "AUTOTEST SUPERATO" autotest_script.txt || { echo "Autotest dello script NON superato: mi fermo."; exit 1; }

echo "--- 2. Compilazione"
rm -rf build dist "$NOME.spec"
"$PY" -m PyInstaller --noconfirm --onefile --name "$NOME" \
    --add-data "pioggia.html:." --add-data "sciame.html:." --add-data "viaggio.html:." --add-data "messaggeri.png:." \
    --hidden-import PIL._tkinter_finder \
    --exclude-module astropy \
    messaggeri.py 2>&1 | tail -5

echo "--- 3. Autotest dell'eseguibile"
./dist/$NOME --autotest 2>&1 | tee autotest_eseguibile.txt
grep -q "AUTOTEST SUPERATO" autotest_eseguibile.txt || { echo "Autotest dell'eseguibile NON superato: non installo."; exit 1; }

echo "--- 4. Installazione"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/icons" "$HOME/.local/share/applications"
cp "dist/$NOME" "$HOME/.local/bin/$NOME"
cp messaggeri.png "$HOME/.local/share/icons/messaggeri_cosmo.png"
DESK="$HOME/.local/share/applications/messaggericosmo.desktop"
cat > "$DESK" <<EOF
[Desktop Entry]
Type=Application
Name=Messaggeri dal cosmo
Comment=Raggi cosmici (Auger) e neutrini (IceCube): la pioggia dal cosmo – © 2026 Edoardo Battistel
Exec=$HOME/.local/bin/$NOME
Icon=$HOME/.local/share/icons/messaggeri_cosmo.png
Terminal=false
Categories=Education;Science;Astronomy;
StartupWMClass=$CLASSE
Actions=pioggia;sciame;viaggio;salvaschermo;

[Desktop Action pioggia]
Name=La pioggia dal cosmo
Exec=$HOME/.local/bin/$NOME --pioggia

[Desktop Action sciame]
Name=Lo sciame in 3D
Exec=$HOME/.local/bin/$NOME --sciame

[Desktop Action viaggio]
Name=Il viaggio verso le sorgenti
Exec=$HOME/.local/bin/$NOME --viaggio

[Desktop Action salvaschermo]
Name=La pioggia a tutto schermo
Exec=$HOME/.local/bin/$NOME --salvaschermo
EOF
chmod +x "$DESK"
SCRIVANIA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Scrivania")"
cp "$DESK" "$SCRIVANIA/" && chmod +x "$SCRIVANIA/messaggericosmo.desktop"
gio set "$SCRIVANIA/messaggericosmo.desktop" metadata::trusted true 2>/dev/null || true
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Installato: $HOME/.local/bin/$NOME (menu e Scrivania, StartupWMClass=$CLASSE)"
ls -la "$HOME/.local/bin/$NOME"
echo "=== FINE ==="
