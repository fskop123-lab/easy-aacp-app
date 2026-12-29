#!/usr/bin/env python3
"""Does a release of valinet's make the same USB stick as our copy of his installer? For the owner, not part of the app.

    python tools/same_stick.py v2026.12.29.204-ba7d80a2 ...

Builds the update file with both, from the files of that release, and compares every byte: install and uninstall. All the same?
Then its code, printed at the end, can go into STICK_CODES in app/usb_stick.py. This runs the downloaded installer's own function
on this computer: read the file first. Nothing is written to a stick.
"""
import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import easy_aacp as easy  # noqa: E402
import usb_stick  # noqa: E402


def compare(tag):
    name = 'NBT-AndroidAuto-Installer-%s-python.zip' % tag.lstrip('v')
    data, sums = (easy.fetch(easy.DOWNLOADS + tag + '/' + n) for n in (name, 'SHA256SUMS.txt'))
    if hashlib.sha256(data).hexdigest() not in sums.decode().split():
        raise SystemExit('%s: the checksum does not fit' % tag)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        listed = next(n for n in archive.namelist() if n.endswith('payload/manifest.json'))
        manifest = json.loads(archive.read(listed))
        for entry in manifest['files']:
            entry['data'] = archive.read(listed[:-len('manifest.json')] + entry['source'])
        script = archive.read(next(n for n in archive.namelist() if 'payload/' not in n and n.endswith('/nbt_aa_installer.py')))
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'his_installer.py'
        path.write_bytes(script)
        spec = importlib.util.spec_from_file_location('his_installer', path)
        his = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(his)
    same = all(his.build_swip_update(*what) == usb_stick.v150.build_swip_update(*what) for what in (
        (manifest, 'auto', False, 'install'), ({}, None, False, 'uninstall')))
    code = usb_stick.stick_code(script)
    print('%s: %s, code %s%s' % (tag, 'the same stick' if same else 'ANOTHER STICK', code, ' (known)' if code in usb_stick.STICK_CODES else ''))
    return same


if __name__ == '__main__':
    sys.exit(0 if sys.argv[1:] and all([compare(tag) for tag in sys.argv[1:]]) else 1)
