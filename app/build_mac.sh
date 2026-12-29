#!/bin/sh
# Build the macOS app: app/dist/Easy-AACP.app and app/dist/Easy-AACP-mac.zip, for Macs with an Apple chip and with an Intel one.
# Not signed with an Apple account: at the first start macOS says no, then System Settings > Privacy & Security > Open Anyway.
# The app downloads the official release at runtime, so there is NO payload to bundle.
# Needs Python 3.13 from python.org (it is for both kinds of Mac): PYTHON=/path/to/python3.13 sh build_mac.sh
set -e
cd "$(dirname "$0")"
rm -rf build/mac && mkdir -p build/mac
"${PYTHON:-python3.13}" -m venv build/mac/venv
py="$PWD/build/mac/venv/bin/python"
"$py" -m pip install -q pyinstaller pillow delocate
# cffi comes for one kind of Mac at a time: get both, make one of them. The versions of the other two are the last for both kinds.
for kind in macosx_11_0_arm64 macosx_10_13_x86_64; do
  "$py" -m pip download -q --no-deps --only-binary=:all: --python-version 3.13 --platform "$kind" -d "build/mac/$kind" 'cffi==2.0.0'
done
build/mac/venv/bin/delocate-merge build/mac/macosx_11_0_arm64/cffi*.whl build/mac/macosx_10_13_x86_64/cffi*.whl -w build/mac/both
"$py" -m pip install -q build/mac/both/cffi*.whl
"$py" -m pip install -q --only-binary=:all: 'paramiko>=3.4,<4' 'cryptography==48.0.1' 'bcrypt==5.0.0' 'pynacl==1.6.2'
PYINSTALLER_STRICT_BUNDLE_CODESIGN_ERROR=1 PYINSTALLER_VERIFY_BUNDLE_SIGNATURE=1 \
  "$py" -m PyInstaller --noconfirm --clean --distpath dist --workpath build/mac/work easy_aacp_mac.spec
codesign --verify --deep --strict dist/Easy-AACP.app
lipo -archs dist/Easy-AACP.app/Contents/MacOS/Easy-AACP
rm -f dist/Easy-AACP-mac.zip
ditto -c -k --keepParent dist/Easy-AACP.app dist/Easy-AACP-mac.zip      # a plain zip loses the links in it
ls -l dist/Easy-AACP-mac.zip
