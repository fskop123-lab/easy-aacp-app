#!/bin/sh
# Build the macOS app: app/dist/Easy-AACP.app (unsigned: first start with right click -> Open).
# The Easy AACP downloads the official release at runtime, so there is NO payload to bundle.
# Needs python3 with tkinter (the python.org installer has it).
set -e
cd "$(dirname "$0")"
python3 -m venv ../build/installer-venv-mac
../build/installer-venv-mac/bin/python -m pip install -q pyinstaller "paramiko>=3.4,<4"
../build/installer-venv-mac/bin/python -m PyInstaller --noconfirm --clean --windowed --name Easy-AACP \
  --add-data "$PWD/../LICENSE:." --add-data "$PWD/../NOTICE.md:." --add-data "$PWD/../NOTICE-nbt-aacp.md:." \
  --distpath dist --workpath build --specpath build "$PWD/easy_aacp.py"
# whoever gets the app gets the license and the notices with it (LICENSE, "Notices"): they are in the app
ls -ld dist/Easy-AACP.app
