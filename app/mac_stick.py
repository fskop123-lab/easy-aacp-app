"""USB sticks on a Mac: find them, format one, let it go. It only asks and tells Apple's own diskutil.

easy_aacp.py uses this inside sticks(), drive_kind(), format_stick(), eject() and plugged(). "diskutil eraseDisk" asks nothing
and takes the whole disk, so everything here says no when it is not sure: why_not() wants every answer, and the right one.
"""
import os
import plistlib
import re
import subprocess
import time
from pathlib import Path

DISKUTIL = '/usr/sbin/diskutil'
FATS = ('FAT32', 'FAT')
SETTLE = 8          # seconds a new stick gets to show up as a volume, before it counts as one without a format
_seen, _kept = {}, [None, 0, []]
refused = []        # what else is plugged in by USB, and why it is not used: for stick.py


def tell(*words, timeout=60):
    """diskutil with these words: (its exit code, what it printed, its complaint). Never through a shell, never as root."""
    try:
        done = subprocess.run([DISKUTIL] + list(words), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout)
        return done.returncode, done.stdout, done.stderr.decode('utf-8', 'replace').strip()
    except subprocess.TimeoutExpired:
        return -1, b'', 'diskutil gave no answer'
    except OSError as exc:
        return -1, b'', str(exc)


def ask(*words):
    """The same for a question with -plist: a dict, empty when there is no good answer."""
    code, out, _ = tell(*words)
    try:
        found = plistlib.loads(out) if code == 0 else {}
    except Exception:               # whatever is wrong with it, it is no answer
        return {}
    return found if isinstance(found, dict) and not found.get('Error') else {}


def info(what):
    return ask('info', '-plist', what)


def plug_ids():
    """{'disk4': a number macOS gives to that disk when it is plugged in, and to no other one until it is started again}."""
    try:
        done = subprocess.run(['/usr/sbin/ioreg', '-a', '-r', '-c', 'IOMedia', '-d', '1'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=20)
        return {str(m['BSD Name']): m['IORegistryEntryID'] for m in plistlib.loads(done.stdout) if m.get('BSD Name') and m.get('IORegistryEntryID')}
    except Exception:               # then there is none, and erase() does nothing
        return {}


def apfs_names(disk):
    """The names of what is on an APFS stick: macOS lists that as another disk."""
    return [str(v.get('Name') or '') for c in ask('apfs', 'list', '-plist').get('Containers') or []
            if any(re.fullmatch(disk + r's\d+', str(s.get('DeviceIdentifier'))) for s in c.get('PhysicalStores') or [])
            for v in c.get('Volumes') or []]


def start_disks():
    """The disks macOS runs from, the container and the real one under it. Empty: not known."""
    root = info('/')
    found = {root.get('ParentWholeDisk')} | {re.sub(r's\d+$', '', str(s.get('APFSPhysicalStore', ''))) for s in root.get('APFSPhysicalStores') or []}
    return {disk for disk in found if disk}


def why_not(disk, start):
    """disk: diskutil's answer about a whole disk. None: that is a USB stick. Else the reason, for "not a USB stick, but ...".
    A missing answer is a no."""
    name = disk.get('DeviceIdentifier')
    if not isinstance(name, str) or not re.fullmatch(r'disk\d+', name) or disk.get('WholeDisk') is not True or not start:
        return 'something else'
    if disk.get('Internal') is not False or name in start or disk.get('SystemImage') is True:
        return 'a drive of this computer'
    if disk.get('BusProtocol') == 'Disk Image' or disk.get('VirtualOrPhysical') != 'Physical':
        return 'a disk image'
    if disk.get('BusProtocol') != 'USB' or disk.get('RemovableMedia') is not True:
        return 'an external hard disk, or a stick that says it is one'
    if not isinstance(disk.get('TotalSize'), int) or disk['TotalSize'] <= 0:
        return 'something else'
    return None


def file_system(volume):
    """'FAT32', 'FAT', 'EXFAT', ... or '?' of diskutil's answer about a volume."""
    kind, name = str(volume.get('FilesystemType') or '').lower(), str(volume.get('FilesystemName') or '').upper()
    if kind == 'msdos':
        return 'FAT32' if 'FAT32' in name else 'FAT'
    return kind.upper() or '?'


def one_stick(entry, disk, volumes, plug_id=None, more=()):
    """What the app has to know about a stick. entry: from "diskutil list", disk and volumes: from "diskutil info", more: names
    of what else is on it."""
    first = volumes[0] if volumes else {}
    main = next((v for v in volumes if v.get('MountPoint')), {})
    kind = file_system(main) if main else '?'
    if kind in FATS and (main is not first or entry.get('Content') == 'GUID_partition_scheme'):
        kind += ' (GUID)' if main is first else ' (not the first part)'         # Windows makes none like that: not tried in a car
    names = [str(v.get('VolumeName') or '') for v in volumes] + list(more)
    return {'disk': disk['DeviceIdentifier'], 'root': main.get('MountPoint') or '/dev/' + disk['DeviceIdentifier'],
            'name': ', '.join(n for n in names if n), 'kind': kind, 'free': int(main.get('FreeSpace') or 0), 'size': disk['TotalSize'],
            'known': bool(plug_id),
            'number': '/'.join([disk['DeviceIdentifier'], str(plug_id), str(disk.get('MediaName') or '')]
                               + [str(v.get('VolumeUUID') or v.get('DiskUUID') or '') for v in volumes]),
            'writable': disk.get('WritableMedia') is not False, 'mounted': bool(main)}


def answers():
    """False: diskutil cannot be asked at all here, which is not the same as no stick."""
    return tell('list', '-plist')[0] == 0


def look(fresh=False):
    """All sticks, see one_stick(). Asked once a second by the window: the same list of disks is looked into only now and then."""
    code, out, _ = tell('list', '-plist')
    if code != 0:
        return []
    if not fresh and out == _kept[0] and time.monotonic() - _kept[1] < 5:
        return _kept[2]
    try:
        entries = plistlib.loads(out).get('AllDisksAndPartitions') or []
    except Exception:
        return []
    found, others, start, ids = [], [], start_disks(), None
    for entry in entries:
        disk = info(str(entry.get('DeviceIdentifier')))
        no = why_not(disk, start)
        if no:
            if disk.get('BusProtocol') == 'USB':
                others.append(dict({key: disk.get(key) for key in ('Internal', 'BusProtocol', 'RemovableMedia', 'VirtualOrPhysical', 'WholeDisk',
                                                                   'TotalSize', 'SystemImage')}, why='This is %s' % no))
            continue
        ids = plug_ids() if ids is None else ids
        parts = [p for p in entry.get('Partitions') or [] if p.get('Content') != 'EFI']
        volumes = [info(str(p.get('DeviceIdentifier'))) for p in parts] if entry.get('Partitions') else [disk]
        more = apfs_names(disk['DeviceIdentifier']) if any(p.get('Content') == 'Apple_APFS' for p in parts) else ()
        found.append(one_stick(entry, disk, volumes, ids.get(disk['DeviceIdentifier']), more))
    refused[:] = others
    _kept[:] = [out, time.monotonic(), found]
    return found


def sticks():
    """The same as easy_aacp.sticks() gives on Windows: (place, name, format, free bytes, size, what tells it from another one).
    The place is its folder, /Volumes/NAME, or /dev/diskN while it has none."""
    now, found, there = time.monotonic(), [], look()
    for old in set(_seen) - {s['number'] for s in there}:
        del _seen[old]
    for s in there:
        since = _seen.setdefault(s['number'], now)
        if s['mounted'] or now - since >= SETTLE:           # not "has to be formatted" about one that is just being read in
            found.append((s['root'], s['name'], s['kind'], s['free'], s['size'], s['number']))
    return found


def stick_at(root):
    """The stick with this place now, or None."""
    return next((s for s in look(fresh=True) if s['root'] == str(root)), None)


def drive_kind(path):
    """(2 for a USB stick, else in words what it is; its format), as easy_aacp.drive_kind()."""
    place = str(path)
    found = stick_at(place) or stick_at(os.path.realpath(place))
    if found:
        return 2, found['kind']
    volume = info(place)
    disk = info(str(volume.get('ParentWholeDisk'))) if volume.get('ParentWholeDisk') else {}
    return why_not(disk, start_disks()) or 'something else', file_system(volume)


def erase(stick, log):
    """Makes the whole disk one FAT32 volume with a Master Boot Record. stick: what stick_at() said a moment ago. Returns
    (its new place, None) or (None, what went wrong)."""
    if not stick['writable']:
        return None, 'locked'
    if not stick['known']:                          # nothing to tell it from another one with
        return None, 'failed'
    code, out, trouble = tell('eraseDisk', 'FAT32', 'CARPLAY', 'MBRFormat', '/dev/' + stick['disk'], timeout=300)
    said = (trouble or out.decode('utf-8', 'replace')).strip()
    for _ in range(20 if code == 0 else 0):         # macOS opens the new volume by itself, a moment later
        now = next((s for s in look(fresh=True) if s['disk'] == stick['disk']), None)
        if now and now['mounted'] and now['kind'] in FATS:
            return now['root'], None
        time.sleep(1)
    log('Format: diskutil says %s, %s' % (code, said[-300:]))
    if re.search(r'-69464|sandbox|not permitted', said, re.IGNORECASE):
        return None, 'not allowed'
    return None, 'busy' if re.search(r'-69888|-69877|-69879|dissent|busy|unmount', said, re.IGNORECASE) else 'failed'


def eject(root, log=None):
    """True: everything is written, and macOS has let it go."""
    stick = stick_at(root)
    if not stick:
        return False
    for again in range(12):
        code, out, trouble = tell('eject', '/dev/' + stick['disk'])
        if code == 0:
            return True
        time.sleep(1)               # Spotlight looks into a stick right after something was written to it
    if log:
        log('Eject: diskutil says %s' % (trouble or out.decode('utf-8', 'replace').strip())[-300:])
    return False


def tidy(folder, names):
    """Takes away the "._NAME" files a Mac puts next to what it writes to such a stick, only those of the files we wrote, and
    has the stick keep what is written."""
    for name in names:
        twin = Path(folder) / ('._' + name)
        try:
            with open(twin, 'rb') as file:
                ours = file.read(4) == b'\0\x05\x16\x07'            # AppleDouble
            if ours:
                twin.unlink()
        except OSError:             # there is none
            pass
        try:
            import fcntl
            with open(Path(folder) / name, 'rb') as file:
                fcntl.fcntl(file.fileno(), fcntl.F_FULLFSYNC)
        except (ImportError, AttributeError, OSError):              # eject() makes sure of it as well
            pass
