"""A stick for a car that already has valinet's version from before 2026.12.24 (made for 2026.12.13.40). Worked in a real car on 2026-12-28:
2013 F10, NBT_O16255A, .40 in slot A in use, 2026.12.25.154 installed into slot B and started, .40 kept.

The normal stick replaces the startup file libNbtAndroidAuto.so while iDrive is using it. Whether BMW's updater can do that is not
known. This one leaves that file alone: the new startup file goes next to it under another name, and the small text file that names
it (NbtAndroidAuto.manifest, only read when iDrive starts) points to the new name. At the next real restart valinet's own update
code runs from there, installs the staged version and puts the folder back to the normal names.

It also leaves two signs the old version shows on its own screen, before any restart:
  Settings > About: the slot not in use is called MARK -> the updater wrote, and can write over a file
  Settings > Advanced > Logging: box is ticked   -> the updater wrote a new file
All programs are the release's own, unchanged. Usage: old_version_stick.py <release folder> <output file> <slot NOT in use: a or b>
"""
import io
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'app'))
import nbt_aa_installer_150 as v150

OLD, NEW = 'libNbtAndroidAuto.so', 'libNbtAndroidAutoNew.so'
MARK = b'STICK WROTE THIS\n'


def build(folder, spare):
    if spare not in ('a', 'b'):
        raise SystemExit('Say which slot is not in use: a or b.')
    v150.payload_dir = lambda: Path(folder) / 'payload'
    manifest = v150.load_manifest()                                     # checks every file's SHA-256
    normal = v150.build_swip_update(manifest, 'auto', srm=False)
    root = '%s/%s/' % (v150.SWIP_PREFIX, v150.SWIP_IDENT)
    plugin, rt = (root + d[len('/var/'):] + '/' for d in (v150.PLUGIN_DIR, v150.RT_DIR))
    out, changed = io.BytesIO(), []
    with tarfile.open(fileobj=io.BytesIO(normal)) as old, tarfile.open(fileobj=out, mode='w', format=tarfile.GNU_FORMAT) as new:
        def add(name, mode, data):
            new.addfile(v150._swip_regular(name, mode, data), io.BytesIO(data))
        for m in old.getmembers():
            if not m.isreg():
                new.addfile(m)
                continue
            data = old.extractfile(m).read()
            if m.name == plugin + OLD:
                m.name = plugin + NEW
                changed.append('loader')
            elif m.name == plugin + 'NbtAndroidAuto.manifest':
                line = b'<file>{pluginDir}/%s</file>'
                if data.count(line % OLD.encode()) != 1:
                    raise SystemExit('The manifest looks different in this release. Nothing written.')
                data = data.replace(line % OLD.encode(), line % NEW.encode())
                changed.append('manifest')
            elif m.name.endswith('/request'):                           # stays last
                add(rt + 'slot-%s/version' % spare, 0o644, MARK)
                add(rt + 'session-logs', 0o644, b'')
                changed.append('signs')
            add(m.name, m.mode, data)
    if changed != ['loader', 'manifest', 'signs']:
        raise SystemExit('Unexpected order in this release: %s. Nothing written.' % changed)
    return out.getvalue()


if __name__ == '__main__':
    data = build(sys.argv[1], sys.argv[3])
    Path(sys.argv[2]).parent.mkdir(parents=True, exist_ok=True)
    Path(sys.argv[2]).write_bytes(data)
    print(sys.argv[2], len(data), v150.hashlib.sha256(data).hexdigest())
