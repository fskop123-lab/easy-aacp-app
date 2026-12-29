"""The Mac part for USB sticks and the command line: python app/test_mac_stick.py   (every system, no stick needed)

Which disk counts as a stick is tested with made-up answers of diskutil. On a Mac there is more: a real, empty disk image is
formatted, written, ejected and read again with the real diskutil. Real disks are never touched: the app refuses disk images, so the
test has to let that one image in by its name.
"""
import contextlib
import hashlib
import io
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import easy_aacp as easy  # noqa: E402
import mac_stick as mac  # noqa: E402
import stick as command  # noqa: E402

FAILED = []


def check(good, what):
    """As in test_easy_aacp.py, which needs paramiko: this file runs with nothing but Python."""
    print('%s %s' % ('ok   ' if good else 'FAIL ', what))
    if not good:
        FAILED.append(what)


GB = 10 ** 9
STICK = {'DeviceIdentifier': 'disk4', 'WholeDisk': True, 'Internal': False, 'BusProtocol': 'USB', 'RemovableMedia': True, 'VirtualOrPhysical': 'Physical',
         'TotalSize': 16 * GB, 'MediaName': 'Ultra', 'WritableMedia': True, 'SystemImage': False}
VOLUME = {'DeviceIdentifier': 'disk4s1', 'MountPoint': '/Volumes/CARPLAY', 'VolumeName': 'CARPLAY', 'FilesystemType': 'msdos', 'FilesystemName': 'MS-DOS FAT32',
          'FreeSpace': 15 * GB, 'VolumeUUID': 'AAAA'}
START = {'disk0', 'disk3'}
REMOVAL = 'e1dfb95831bafebd9ac9890dd2f62fb209899ad840a4f1952e70bebea0b39496'      # of the UPD12345.BIN that removes CarPlay, the same everywhere


def test_which():
    check(mac.why_not(STICK, START) is None, 'mac: a USB stick is one')
    for key in ('DeviceIdentifier', 'WholeDisk', 'Internal', 'BusProtocol', 'RemovableMedia', 'VirtualOrPhysical', 'TotalSize'):
        check(mac.why_not({k: v for k, v in STICK.items() if k != key}, START), 'mac: no answer about %s is a no' % key)
    for what, change, word in (
            ('the drive of the Mac', {'Internal': True, 'BusProtocol': 'Apple Fabric', 'RemovableMedia': False}, 'this computer'),
            ('a USB stick macOS runs from', {'DeviceIdentifier': 'disk3'}, 'this computer'), ('a hard disk', {'RemovableMedia': False}, 'hard disk'),
            ('a Thunderbolt disk', {'BusProtocol': 'PCI-Express', 'RemovableMedia': False}, 'hard disk'), ('a disk image', {'BusProtocol': 'Disk Image'}, 'image'),
            ('something virtual', {'VirtualOrPhysical': 'Virtual'}, 'image'), ('a part of a disk', {'DeviceIdentifier': 'disk4s1'}, 'else'),
            ('an odd name', {'DeviceIdentifier': 'disk4; x'}, 'else'), ('no size', {'TotalSize': 0}, 'else'), ('1 as yes', {'RemovableMedia': 1}, 'hard disk')):
        check(word in str(mac.why_not(dict(STICK, **change), START)), 'mac: refused, %s' % what)
    check(mac.why_not(STICK, set()), 'mac: when the start disk is not known, nothing is a stick')


def test_format():
    mbr, gpt = {'Content': 'FDisk_partition_scheme'}, {'Content': 'GUID_partition_scheme'}
    kind = lambda entry, *volumes: mac.one_stick(entry, STICK, list(volumes), 7)['kind']
    exfat, none = dict(VOLUME, FilesystemType='exfat', FilesystemName='ExFAT'), {'DeviceIdentifier': 'disk4s1'}
    check(kind(mbr, VOLUME) == 'FAT32' and kind(mbr, dict(VOLUME, FilesystemName='MS-DOS FAT16')) == 'FAT', 'mac: FAT32 and FAT are ready')
    for what, told in (('exFAT', kind(mbr, exfat)), ('GUID', kind(gpt, VOLUME)), ('not the first part', kind(mbr, none, VOLUME)), ('nothing', kind({}))):
        check(told not in mac.FATS, 'mac: has to be formatted, %s: %s' % (what, told))
    two = mac.one_stick(mbr, STICK, [VOLUME, dict(exfat, VolumeName='PHOTOS')], 7, ['Backup'])
    check(two['name'] == 'CARPLAY, PHOTOS, Backup', 'mac: the question before formatting names all that is on it')
    check(mac.one_stick(mbr, STICK, [VOLUME], 7)['number'] != mac.one_stick(mbr, STICK, [VOLUME], 8)['number'], 'mac: a stick that was swapped is another one')


def pretend(**more):
    """diskutil as it answers with one stick in, everything it was told to do goes to the list."""
    done = []

    def tell(*words, timeout=60):
        done.append(words)
        if words[0] in ('eraseDisk', 'eject'):
            return more.get(words[0], (0, b'', ''))
        if words[0] == 'list':
            parts = [{'DeviceIdentifier': 'disk4s1', 'Content': 'DOS_FAT_32'}]
            return 0, plistlib.dumps({'AllDisksAndPartitions': [{'DeviceIdentifier': 'disk0'}, {'DeviceIdentifier': 'disk4', 'Content': 'FDisk_partition_scheme', 'Partitions': parts}]}), ''
        said = {'/': {'ParentWholeDisk': 'disk3', 'APFSPhysicalStores': [{'APFSPhysicalStore': 'disk0s2'}]}, 'disk0': dict(STICK, DeviceIdentifier='disk0', Internal=True, BusProtocol='Apple Fabric'),
                'disk4': dict(STICK, **more.get('disk', {})), 'disk4s1': dict(VOLUME, **more.get('volume', {}))}
        said['/Volumes/CARPLAY'] = dict(said['disk4s1'], ParentWholeDisk='disk4')
        return (0, plistlib.dumps(said[words[-1]]), '') if words[-1] in said else (1, b'', 'Could not find disk')
    return done, tell


@contextlib.contextmanager
def a_mac(**more):
    old = mac.tell, mac.plug_ids, easy.MAC, mac.time.sleep, sys.platform
    done, mac.tell = pretend(**more)
    mac.plug_ids, easy.MAC, mac.time.sleep = lambda: more.get('ids', {'disk4': 99}), True, lambda seconds: None
    mac._kept[:], sys.platform = [None, 0, []], 'darwin'
    mac._seen.clear()
    try:
        yield done
    finally:
        mac.tell, mac.plug_ids, easy.MAC, mac.time.sleep, sys.platform = old
        mac._kept[:] = [None, 0, []]


def error(job):
    try:
        job()
    except easy.InstallError as exc:
        return str(exc)
    return ''


def test_erase():
    log = lambda text: None
    with a_mac() as done:
        one = easy.sticks()[0]
        check(one[:5] == ('/Volumes/CARPLAY', 'CARPLAY', 'FAT32', 15 * GB, 16 * GB), 'mac: the stick as the window gets it')
        check(easy.drive_kind('/Volumes/CARPLAY') == (2, 'FAT32'), 'mac: the chosen folder is that stick')
        check(easy.drive_kind('/Volumes/Other')[0] == 'something else', 'mac: any other place is not')
        check(easy.format_stick(one, log) == '/Volumes/CARPLAY' and [w for w in done if w[0] == 'eraseDisk'] ==
              [('eraseDisk', 'FAT32', 'CARPLAY', 'MBRFormat', '/dev/disk4')], 'mac: formats that disk, once')
        check(easy.eject('/Volumes/CARPLAY') and done[-1] == ('eject', '/dev/disk4'), 'mac: ejects that disk')
        check('not the same' in error(lambda: easy.format_stick(one[:5] + ('another',), log)), 'mac: another stick in its place')
        check(len([w for w in done if w[0] == 'eraseDisk']) == 1, 'mac: and nothing was formatted then')
    for what, more, word in (
            ('too large', {'disk': {'TotalSize': 64 * GB}}, '32 GB'), ('write-protected', {'disk': {'WritableMedia': False}}, 'write-protected'),
            ('no sure identity', {'ids': {}}, 'could not format'), ('in use', {'eraseDisk': (1, b'', "Error: -69888: Couldn't unmount disk")}, 'Another program'),
            ('not allowed', {'eraseDisk': (1, b'', 'restricted by Sandbox (-69464)')}, 'Removable Volumes')):
        with a_mac(**more) as done:
            check(word in error(lambda: easy.format_stick(easy.sticks()[0], log)), 'mac: not formatted, %s' % what)
            check(what in ('in use', 'not allowed') or not [w for w in done if w[0] == 'eraseDisk'], 'mac: not even tried, %s' % what)
    with a_mac(volume={'MountPoint': ''}):
        check(easy.sticks() == [], 'mac: a stick that is just being read in is not "to be formatted" yet')
        for number in mac._seen:
            mac._seen[number] -= 60
        check(easy.sticks()[0][:3] == ('/dev/disk4', 'CARPLAY', '?'), 'mac: later it is')
    with a_mac(eject=(1, b'', 'Unmount was dissented by PID 9')):
        check(easy.eject('/Volumes/CARPLAY') is False, 'mac: not ejected is said')
    with a_mac(disk={'RemovableMedia': False}):
        check(easy.sticks() == [] and 'hard disk' in mac.refused[0]['why'], 'mac: a USB hard disk is not offered, and the reason is there')


def run(*words):
    """stick.py with these words: (exit code, its answer)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = command.main(list(words))
    return code, json.loads(out.getvalue())


def test_command():
    real = easy.make_stick, easy.eject, easy.format_stick, easy.sticks, command.there, sys.platform, easy.MAC
    done, stick = [], ['E:\\', 'OLD', 'EXFAT', 5, 16 * GB, 7]
    easy.MAC, sys.platform = False, 'win32'
    easy.sticks = lambda: [tuple(stick)] if stick else []
    command.there = lambda wait=0: easy.sticks()
    easy.format_stick = lambda one, log: done.append(('format', one[0])) or one[0]
    easy.make_stick = lambda kind, root, log: done.append((kind, root)) or '2026.12.25.154'
    easy.eject = lambda root: done.append(('eject', root)) or True
    try:
        code, told = run('list')
        one = told['sticks'][0]
        check(code == 0 and one['needs_erase'] and not one['ready'] and '--erase' in one['note'] and told['tell_the_owner_before'], 'command: list says what is the matter')
        code, told = run('make', one['id'])
        check(code == 1 and not told['ok'] and not done, 'command: nothing is formatted without --erase')
        code, told = run('make', 'deadbeef', '--erase')
        check(code == 1 and 'Nothing was changed' in told['error'] and not done, 'command: an unknown ID does nothing')
        code, told = run('make', one['id'], '--erase')
        check(code == 0 and told['ejected'] and done == [('format', 'E:\\'), ('nbt', 'E:\\'), ('eject', 'E:\\')], 'command: format, write, eject')
        check(set(told['in_the_car']) == {'first install', 'CarPlay from this project is in the car already'}, 'command: the steps for the car are in the answer')
        stick[2] = 'FAT32'
        check(run('make', one['id'])[0] == 1, 'command: the ID of before is no good any more')
        done.clear()
        check(run('make', run('list')[1]['sticks'][0]['id'], '--remove')[0] == 0 and done[0] == ('nbt-off', 'E:\\'), 'command: a removal stick, not formatted')
        for bad in ([], ['make'], ['format', 'x']):
            try:
                run(*bad)
                check(False, 'command: refused %s' % bad)
            except SystemExit as exc:
                check(exc.code == 2, 'command: refused %s' % bad)
        sys.platform = 'linux'
        check('Windows and macOS only' in run('list')[1]['error'], 'command: says so on another system')
    finally:
        easy.make_stick, easy.eject, easy.format_stick, easy.sticks, command.there, sys.platform, easy.MAC = real


def test_real():
    """Only on a Mac: the real diskutil, on a disk image."""
    folder = Path(tempfile.mkdtemp())
    image, tool = folder / 'blank.dmg', lambda *words: subprocess.run(['/usr/bin/hdiutil'] + list(map(str, words)), stdout=subprocess.PIPE, check=True).stdout
    tool('create', '-size', '200m', '-layout', 'NONE', '-type', 'UDIF', image)
    disk = plistlib.loads(tool('attach', '-nomount', '-noautoopen', '-plist', image))['system-entities'][0]['dev-entry'].replace('/dev/', '')
    real, log = mac.why_not, lambda text: print('      ' + text)
    try:
        about = mac.info(disk)
        print('blank image:', json.dumps(about, default=str))
        print('all disks:', [(d.get('DeviceIdentifier'), real(d, mac.start_disks())) for d in map(mac.info, plistlib.loads(mac.tell('list', '-plist')[1])['WholeDisks'])])
        check(mac.start_disks() and real(mac.info('/'), mac.start_disks()) and easy.sticks() == [], 'real mac: this Mac has no USB stick, and says so')
        check('image' in str(real(about, mac.start_disks())), 'real mac: the image is refused')
        check(disk in mac.plug_ids(), 'real mac: the image has a number of its own')
        mac.why_not = lambda one, start: None if one.get('DeviceIdentifier') == disk else real(one, start)
        mac._kept[0] = None
        easy.sticks()
        time.sleep(mac.SETTLE + 1)
        found = easy.sticks()
        check(len(found) == 1 and found[0][0] == '/dev/' + disk and found[0][2] == '?', 'real mac: an empty one has to be formatted %s' % found)
        root = easy.format_stick(found[0], log)
        print('formatted:', json.dumps(mac.info(root), default=str))
        now = easy.sticks()
        check(now[0][0] == root and now[0][2] in mac.FATS and os.path.ismount(root), 'real mac: formatted %s' % (now,))
        check(command.about(now[0])['ready'] and command.about(now[0])['files'] == 0, 'real mac: ready, and empty')
        said = []
        easy.make_stick('nbt-off', root, said.append)
        check(not [s for s in said if 'not FAT32' in s], 'real mac: no wrong warning about the format')
        check(sorted(n for n in os.listdir(root) if n.startswith('._')) == [], 'real mac: no ._ files %s' % os.listdir(root))
        check(easy.eject(root) and not os.path.ismount(root), 'real mac: ejected')
        again = plistlib.loads(tool('attach', '-noautoopen', '-plist', image))['system-entities']
        root = next(e['mount-point'] for e in again if e.get('mount-point'))
        check(hashlib.sha256((Path(root) / 'UPD12345.BIN').read_bytes()).hexdigest() == REMOVAL, 'real mac: plugged in again, the file is as it has to be')
        subprocess.run([mac.DISKUTIL, 'eject', root], stdout=subprocess.DEVNULL)
    finally:
        mac.why_not = real


if __name__ == '__main__':
    for test in [test_which, test_format, test_erase, test_command] + ([test_real] if sys.platform == 'darwin' else []):
        test()
    print('FAILED: %d' % len(FAILED) if FAILED else 'all passed')
    sys.exit(1 if FAILED else 0)
