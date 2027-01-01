#!/usr/bin/env python3
"""Easy AACP: CarPlay and Android Auto for BMW's NBT screen, with a USB stick or a cable (unofficial). Windows and Mac.

    1 Download   the newest official release from GitHub, checked against its SHA-256 sums, kept for use without internet
    2 Connect    finds the head unit on the ENET cable (port 22, or 31 as HU Tool sets it) and says what is wrong if not
    3 Install    nbt_aa_installer.install(), unchanged: into the slot not running, read back, compared
    4 Restart    and waits until the new version has passed its 2-minute check

and under them: cluster / HUD options, back to the previous version, logs, uninstall.

The install goes through nbt_aa_installer.Nbt.run / put and so through its safety check: nothing outside the project's
two folders is changed. One thing is not part of the install and does change something else: "Unlock SSH (first time)"
stores the head unit's own SYS_DEBUG setting (nbt_ssh_unlock.py). The password is only kept in the window while it is
open. It cannot make the unlock file or code the car (app/README.md).

Licence: as app/nbt_aa_installer.py (LICENSE, NOTICE.md): free, noncommercial.
"""
import hashlib
import http.client
import io
import json
import os
import platform
import queue
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from collections import deque
from pathlib import Path, PurePosixPath

import cars
import mac_stick
import nbt_aa_installer as engine
import nbt_ssh_unlock as unlock
import usb_stick
from nbt_aa_installer import RT_DIR, SLOT_FILE, SLOT_INFO, SLOT_MARK, SLOT_PROVEN, InstallError
from roots import ROOTS
from windows_https import Answer

MAC = sys.platform == 'darwin'
TITLE = 'Easy AACP'
VERSION = '1.0-beta9'                  # of this app; a release of it has the tag v<VERSION>
HOME = 'https://github.com/fskop123-lab/easy-aacp-app'
APP_ID = 'fskop123-lab.EasyAACP'        # by this Windows knows its taskbar button and its shortcuts
APP_RELEASES = 'https://api.github.com/repos/fskop123-lab/easy-aacp-app/releases?per_page=30'
STOP_FILE = 'disable_aacp.txt'         # valinet's loader is meant to start nothing when a stick has it: not one to install with
LONG = 180                             # seconds: both waits at a restart are about 2 minutes, then it is worth a word
LATEST = 'https://api.github.com/repos/valinet/nbt-aacp/releases/latest'
RELEASES = 'https://api.github.com/repos/valinet/nbt-aacp/releases?per_page=100'
TAGGED = 'https://api.github.com/repos/valinet/nbt-aacp/releases/tags/'
# The newest release our nbt_aa_installer.py can install. From 2026.12.24.150 on a release is staged and put in place by a
# boot service, and brings files for /var/opt/sys: this installer refuses those, half way. Raise it with that file.
NEWEST = (2026, 12, 14, 48)
STICK_SINCE = (2026, 12, 24)            # a car with a version from before that may not take an update from a stick
OLDEST = (2026, 12, 8)                 # releases before that are packed another way: use_release() refuses them
DOWNLOADS = 'https://github.com/valinet/nbt-aacp/releases/download/'
OFFICIAL = 'valinet/nbt-aacp'            # a pasted link to anything else is asked about first
# the owner of this app, for people without a GitHub account
CONTACT = (('TikTok', 'https://www.tiktok.com/@f10kerm'), ('Instagram', 'https://www.instagram.com/f10kerm/'))
MAX_DOWNLOAD = 100 * 1024 * 1024
MAX_UNPACKED = 300 * 1024 * 1024
PORTS = (22, 31)                       # 31: SSH unlocked with a USB file made by HU Tool (README, Requirements)
MAIN_PLUGIN = 'libNbtAndroidAutoMain.so'

# valinet's nbt_aa_installer.py as it came with the releases since OLDEST (SHA-256 with \n line ends, newest first; the
# first is the copy this app uses, test_easy_aacp.py checks that). A release that comes with one not listed here may need
# installing in a way this app does not know: it says so. After an update from valinet: add the new one at the top.
INSTALLERS = (
    '0fd6eac69e8cfe1ff79e9c603b557a082817881dc6d0c05dadc001b196883923',     # 2026-12-13
    '8288bb967c8fa48a3fb1d330492ed1de23afa5c2354e537a309c1927d84b0480',     # 2026-12-12
    'b165458bc59e83f14232c6c8e6e57fa574ac9c0402335e5e9e0fdd5bb23f0728',     # 2026-12-12
    '08c3ae0a16771c525d45ae925efd4120405875eef6723968c1edf913c779bcbb',     # 2026-12-11
    '48e66c803f5be495936bb9a53b11acc8ba784d11557487ae9eb9f5906e3359b4',     # 2026-12-11
    'bab956224040ef5d456f6e501872708e5df536bdd565edb420ab342e13920297',     # 2026-12-08
)
INSTALLER_MARK = 'installer.sha256'     # next to a release's payload/: which one it came with
ZIP_MARK = 'zip.sha256'                  # and the download it was unpacked from
STICK_MARK = 'stick.sha256'             # and how that one makes USB sticks (usb_stick.stick_code)

# Files boot.sh looks for in the package folder. Only the ones the installed version's boot.sh names are offered.
OPTIONS = [
    ('hud-6wa', 'Show the arrow in the windscreen HUD too (6WA cluster with HUD)'),
    ('hud-6wa-eta', 'HUD top line: arrival time and song instead of the street'),
    ('hud-6wa-media', 'HUD top line: song also without a route'),
]
CLUSTERS = [('', 'Detect by itself (normal)'), ('cluster-6wa', 'Always 6WA'), ('cluster-6wb', 'Always 6WB')]

# (heading, [(what, in bold; the rest)])
NEEDS = [
    ('Once per car', [
        ('The original NBT (iDrive 4).', 'Not NBT Evo, and the CIC is coming soon. "Does it work in my car?" tells you in a '
         'minute.'),
        ('Only for the cable: SSH unlocked.', 'Not sure? Just try step 2, it tells you. If it is locked, use "Unlock SSH (first time)".'),
        ('Coding: REMOTE_HMI on.', 'Many cars have it on already. If it is off, nothing shows up: turn it on once with a coding '
         'tool such as E-Sys, this app cannot. Leave TERMINAL_UI as it is: turning it on gave some owners a black screen.')]),
    ('Every time', [
        ('A USB stick, or a laptop and an ENET cable.', 'Stick: empty, FAT32, 32 GB or less. Cable: from the OBD port to the network port. Bluetooth and Wi-Fi OBD dongles do not '
         'work.'),
        ('Ignition on, battery well charged.', ''),
        ('A good USB cable for the phone.', 'One that carries data, not only power.')]),
    ('Good to know', [
        ('Experimental, at your own risk.', 'This changes your head unit.'),
        ('Two versions fit in the car.', 'A new one that crashes in its first 2 minutes is left out at the next start, and the one '
         'before runs again.')]),
]

# What is proven and what is not: (what, 'yes' tried on a car by us, 'others' owners report it with valinet's own
# installer, 'no' only on the pretend car of the tests). Change a line only for something seen on a real car.
TESTED = [
    ('CarPlay and Android Auto on the original NBT', 'others'),
    ('Download, check and choice of versions, on Windows', 'yes'),
    ('Connect, install, restart and the 2-minute check with this app', 'no'),
    ('Back to previous version, uninstall and save logs with this app', 'no'),
    ('Unlock SSH with this app', 'no'),
    ('Update CarPlay in the car with a USB stick', 'yes'),
    ('First install with a USB stick', 'no'),
    ('A USB stick made on a Mac', 'no'),
]
TESTED_WORDS = {'yes': 'Tested', 'others': 'Reported by owners', 'no': 'Not on a real car yet'}


LICENSE = ('Free for noncommercial use, under the PolyForm Noncommercial License 1.0.0:\n'
           'https://polyformproject.org/licenses/noncommercial/1.0.0\n\n'
           'Required Notice: Copyright (c) 2026 the NBT Android Auto contributors\n\n'
           'Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD\n'
           '(https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)\n\n'
           'This window is an unofficial front end. The car software and the installer in it are by valinet and '
           'contributors: https://github.com/valinet/nbt-aacp\n'
           '\n'
           'In this app: Python, Tcl/Tk, paramiko (LGPL 2.1) and the libraries it needs. BMW, CarPlay and Android Auto are '
           'trademarks of their owners, who have nothing to do with this app.')


def full_texts():
    """LICENSE and the notices: inside the Mac app, next to this file in the Python version, one folder up in the repository
    and in the Windows app. That one has the licenses of Python and the libraries next to them."""
    here, texts = Path(__file__).resolve().parent, []
    for name in ('LICENSE', 'NOTICE.md', 'NOTICE-nbt-aacp.md'):
        found = [p for p in (Path(getattr(sys, '_MEIPASS', here)) / name, here / name, here.parent / name) if p.is_file()]
        texts.append(found[0].read_text(encoding='utf-8') if found else '%s: see %s/blob/main/%s' % (name, HOME, name))
    there = here.name == 'app' and (here.parent / 'pythonw.exe').is_file()      # not a folder of somebody else with this name
    for more in sorted(p for p in (here.parent / 'licenses').glob('*') if there and p.is_file()):
        texts.append('%s\n%s\n%s' % ('=' * 60, more.stem, more.read_text(encoding='utf-8', errors='replace')))
    return '\n\n'.join(texts)


NOT_LOADED = ('The files are on the head unit, but iDrive did not load them. Most likely REMOTE_HMI is not active in the '
              'coding: see "What do I need?". Turn it on, then restart iDrive.')


# --------------------------------------------------------------------------------------------------------------------
# 1 Download
def cache_dir():
    base = os.environ.get('LOCALAPPDATA') if sys.platform == 'win32' else os.environ.get('XDG_CACHE_HOME')
    return Path(base or Path.home() / '.cache') / 'easy-aacp'


class NotDownloaded(InstallError):
    """The internet was in the way, not the release."""


class Damaged(InstallError):
    """A download that is here, but not in one piece any more."""


TROUBLE = (OSError, ValueError, http.client.HTTPException)      # what asking GitHub can end in (URLError is an OSError)


def unsafe(exc):
    """Did the check fail that this is really GitHub?"""
    return isinstance(exc, ssl.SSLError) or isinstance(getattr(exc, 'reason', None), ssl.SSLError)


def why(exc):
    """What went wrong with the internet, in words that help."""
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (403, 429):
            return 'GitHub has had too many requests from this network. Wait up to an hour, or use another network'
        return 'GitHub answered with an error (%d). Try again later' % exc.code
    if getattr(getattr(exc, 'reason', exc), 'verify_code', 0) in (9, 10):         # not valid yet, or not any more
        return 'The date or time of this computer looks wrong. Set it in the settings of the computer, then try again'
    if isinstance(exc, ValueError) or unsafe(exc):
        cause = getattr(exc, 'reason', exc)
        cause = (getattr(cause, 'verify_message', '') or getattr(cause, 'reason', '') or 'no detail') if unsafe(exc) else 'the answer was not from GitHub'
        return ('No safe connection to GitHub (%s). On hotel or guest Wi-Fi: open a web browser and sign in there first. Also '
                'check the date of this computer' % str(cause)[:80])
    return 'No internet. Check the connection of this computer, then try again (%s)' % getattr(exc, 'reason', exc)


def ask_github(url, fetch):
    """GitHub's answer, a dict or a list."""
    answer = json.loads(fetch(url).decode('utf-8'))
    if not isinstance(answer, (dict, list)):
        raise ValueError('not an answer from GitHub')
    return answer


def all_releases(page, fetch):
    """Every release behind this address, which ends in per_page=100: more than that GitHub does not give at a time, and most
    of valinet's are test versions. 10 times is as far as GitHub goes."""
    found = []
    for number in range(1, 11):
        more = ask_github(page + ('&page=%d' % number if number > 1 else ''), fetch)
        found += [r for r in more if isinstance(r, dict) and r not in found]     # one that came out just now moves the others on
        if len(more) < 100:
            break
    return found


def trusted():
    """How to know that it is really GitHub. A Python on a Mac can come without any certificates: then those of macOS."""
    context = ssl.create_default_context()
    context.load_verify_locations(cadata=ROOTS)         # the computer's own list can lack GitHub's: see roots.py
    if MAC and not context.cert_store_stats()['x509_ca'] and os.path.isfile('/etc/ssl/cert.pem'):
        context.load_verify_locations('/etc/ssl/cert.pem')
    return context


def connect(url, headers):
    """GitHub's answer. Where Python cannot tell that it is GitHub, Windows is asked: it checks the certificate itself."""
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30, context=trusted())
    except OSError as exc:
        if not unsafe(exc) or sys.platform != 'win32':
            raise
        try:
            return Answer(url, headers)
        except urllib.error.HTTPError:          # that is an answer of GitHub
            raise
        except OSError:
            raise exc


def receive(url, data, progress, part):
    """What the server sends, added to data (a bytearray) and to the file part. With something in data already only the
    rest is asked for. progress(bytes here, bytes in all or 0)."""
    headers = {'User-Agent': 'easy-aacp'}
    if data:
        headers['Range'] = 'bytes=%d-' % len(data)
    with connect(url, headers) as answer:
        span = re.match(r'bytes (\d+)-\d+/(\d+)', answer.headers.get('Content-Range') or '')
        if data and not (answer.status == 206 and span and int(span.group(1)) == len(data)):
            forget(data, part)
            if answer.status == 206:
                raise ConnectionError('the wrong piece was sent')
        total = int(span.group(2)) if data else int(answer.headers.get('Content-Length') or 0)
        while True:
            if progress:
                progress(len(data), total)
            block = answer.read1(65536)         # what is there, not waiting for all of it: a slow line shows as slow
            if not block:
                break
            data.extend(block)
            if len(data) > MAX_DOWNLOAD:
                forget(data, part)
                raise InstallError('The download is far bigger than a release should be. Stopped.')
            if part:
                try:
                    with open(part, 'ab') as kept:
                        kept.write(block)
                except OSError:                 # only for a later try; a gap would be noticed by the checksum
                    pass
    if total and len(data) != total:
        raise ConnectionError('it stopped halfway')


def forget(data, part):
    data.clear()
    if part:
        part.unlink(missing_ok=True)


def fetch(url, progress=None, part=None, sleep=time.sleep):
    """The bytes at url. part: a file that keeps what has arrived, so that a download cut short goes on from there: by
    itself as long as more keeps coming, else the next time it is asked for."""
    data = bytearray(part.read_bytes()) if part and part.is_file() else bytearray()
    arrived, tries = False, 0
    while True:
        before = len(data)
        try:
            receive(url, data, progress, part)
            return bytes(data)
        except (OSError, http.client.HTTPException) as exc:
            code = getattr(exc, 'code', 500)
            if code == 416 and data:            # there is no "rest" of what is here: from the start
                forget(data, part)
                continue
            more = len(data) > before
            arrived, tries = arrived or more, 1 if more else tries + 1
            if not part or not arrived or code < 500 or tries > 5:
                raise
        sleep(min(2 ** tries, 15))


def length(seconds):
    return '%d:%02d' % divmod(int(seconds), 60)


class Pace:
    """How a download is going, in words: from what arrived in the last 10 seconds."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.seen, self.start = clock, deque(), None
        self.done = self.total = 0

    def add(self, done, total):
        now = self.clock()
        if done < self.done:                    # it had to start over
            self.seen.clear()
        if self.start is None:
            self.start = now
        if not self.seen or done != self.done:
            self.seen.append((now, done))
        self.done, self.total = done, total

    def text(self):
        now = self.clock()
        here = '%.1f of %.1f MB' % (self.done / 1e6, self.total / 1e6) if self.total else '%.1f MB' % (self.done / 1e6)
        if self.total and self.done >= self.total:
            return '%s. Checking it ...' % here
        quiet = now - self.seen[-1][0] if self.seen else 0
        if quiet >= 5:
            return ('%s. Nothing new for %d seconds, still trying.\nWhat is here is kept. Slow Wi-Fi? Move closer, or use '
                    "your phone's hotspot." % (here, quiet))
        while len(self.seen) > 2 and now - self.seen[0][0] > 10:
            self.seen.popleft()
        if self.total and self.start is not None and now - self.start >= 2:
            since, first = self.seen[0]
            if self.done > first and now > since:
                left = (self.total - self.done) * (now - since) / (self.done - first)
                if left <= 55:
                    return '%s, about %d seconds left' % (here, 5 * max(1, -(-left // 5)))
                minutes = int(-(-left // 60))
                return '%s, about %d minute%s left' % (here, minutes, '' if minutes == 1 else 's')
        return here


def version_key(name):
    """v2026.12.14.48-be19f03d -> (2026, 12, 14, 48)"""
    return tuple(int(n) for n in re.findall(r'\d+', name.split('-')[0]))


def fits(tag):
    """Not newer than what this app can install."""
    return version_key(tag)[:len(NEWEST)] <= NEWEST


def downloaded(cache=None):
    """The releases already on this computer, newest first."""
    cache = Path(cache or cache_dir())
    found = [p for p in cache.glob('v*')
             if (p / 'payload' / 'manifest.json').is_file() and p.suffix != '.part' and fits(p.name)]      # .part: an unpacking cut short
    return sorted(found, key=lambda p: version_key(p.name), reverse=True)


def use_release(folder):
    """Point the engine at a downloaded release and check every file of it. Returns its version."""
    engine.payload_dir = lambda: Path(folder) / 'payload'
    try:
        manifest = engine.load_manifest()
    except (InstallError, OSError, ValueError, KeyError, TypeError) as exc:
        what = 'missing: %s' % os.path.basename(exc.filename) if getattr(exc, 'filename', None) else str(exc)
        raise Damaged('The download of %s is damaged. An antivirus program can do that.\nNext: get it again. (%s)' % (
            Path(folder).name.lstrip('v'), what))
    if manifest.get('layout') != 'slots':
        raise InstallError('This release is packed in a way this app does not know. Get a newer Easy AACP, '
                           'or use the official installer.')
    return manifest.get('version', Path(folder).name)


def looked_at_before(folder):
    """True when another version of this app downloaded this release and did not know how it makes sticks. This one may."""
    try:
        made = (Path(folder) / STICK_MARK).read_text().strip()
    except OSError:
        return False
    return made not in usb_stick.STICK_CODES + ('none',) and not made.endswith(' ' + VERSION)


def newer_installer(folder):
    """True when this release came with an installer this app has never seen."""
    try:
        return (Path(folder) / INSTALLER_MARK).read_text().strip() not in INSTALLERS
    except OSError:
        return False                    # downloaded by an earlier version of this app: not known


def safe_manifest(path):
    """Refuses a list of files that points out of its own folder: opening a path such as //server/x would make Windows sign in
    at that server."""
    try:
        files = json.loads(path.read_text(encoding='utf-8'))['files']
        names = [f['source'] for f in files] + [f['target'] for f in files]
        good = all(isinstance(n, str) and n and '\\' not in n and ':' not in n and '..' not in n.split('/') for n in names)
        good = good and not any(f['source'].startswith('/') for f in files)
    except (ValueError, LookupError, TypeError, AttributeError):
        good = False
    if not good:
        raise InstallError('The list of files in this download is not one this app can trust. It was not used.')


def unpack(data, folder):
    """The payload/ folder of the release's -python.zip into folder. The scripts in the zip are left out: only this
    app's own copy of the installer runs. Which one was in there is written down for newer_installer()."""
    folder, mark, stick = Path(folder), 'none', 'none'
    part = folder.with_name(folder.name + '.part')
    shutil.rmtree(part, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_UNPACKED:
            raise InstallError('The download is far too large when unpacked. It was not used.')
        for info in archive.infolist():
            parts = PurePosixPath(info.filename.replace('\\', '/')).parts
            if not info.is_dir() and 'payload' not in parts and parts[-1:] == ('nbt_aa_installer.py',):
                script = archive.read(info)
                mark, stick = hashlib.sha256(script.replace(b'\r\n', b'\n')).hexdigest(), usb_stick.stick_code(script)
            if info.is_dir() or 'payload' not in parts:
                continue
            inside = parts[parts.index('payload'):]
            if any(p == '..' or ':' in p for p in inside):
                raise InstallError('The download has a file with a bad name: %s' % info.filename)
            target = part.joinpath(*inside)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(info))
    if not (part / 'payload' / 'manifest.json').is_file():
        raise InstallError('The download has no install files in it.')
    safe_manifest(part / 'payload' / 'manifest.json')
    (part / ZIP_MARK).write_text(hashlib.sha256(data).hexdigest() + '\n')
    (part / INSTALLER_MARK).write_text(mark + '\n')
    (part / STICK_MARK).write_text((stick if stick in usb_stick.STICK_CODES + ('none',) else '%s %s' % (stick, VERSION)) + '\n')
    shutil.rmtree(folder, ignore_errors=True)
    os.replace(part, folder)


def get_latest(log, progress=None, cache=None, fetch=fetch):
    """Download the newest official release unless it is here already. Returns (folder, version, note)."""
    cache = Path(cache or cache_dir())
    try:
        release = ask_github(LATEST, fetch)
    except TROUBLE as exc:
        for folder in downloaded(cache):
            try:
                version = use_release(folder)
            except InstallError as damaged:
                log(str(damaged))
                continue
            log('%s: using the version already here' % why(exc))
            return folder, version, 'GitHub cannot be reached, using the one already here'
        raise InstallError('%s. No version has been downloaded yet: do step 1 once at home.' % why(exc))
    newest = str(release.get('tag_name', ''))
    if re.fullmatch(r'v\d[0-9A-Za-z.\-]+', newest) and not fits(newest):
        log('%s is out, but this app installs that only with a USB stick. With the cable: the newest one it can.' % newest)
        fitting = list_releases(fetch)
        if not fitting:
            raise InstallError('The newest version needs a newer Easy AACP. Get that first.')
        folder, version, _ = get_release(recommended(fitting), log, progress, cache, fetch)
        return folder, version, 'old, the cable gets nothing newer. A USB stick does'
    return get_release(release, log, progress, cache, fetch)


def get_tagged(tag, log, progress=None, cache=None, fetch=fetch):
    """Like get_latest, for the release with this tag."""
    try:
        release = ask_github(TAGGED + tag, fetch)
    except TROUBLE as exc:
        raise InstallError('%s.' % why(exc))
    return get_release(release, log, progress, cache, fetch)


def list_releases(fetch=fetch):
    """The official releases this app can install, newest first, as GitHub describes them."""
    try:
        found = all_releases(RELEASES, fetch)
    except TROUBLE as exc:
        raise InstallError('The list of versions could not be loaded, it needs internet. %s.' % why(exc))
    usable = [r for r in found if re.fullmatch(r'v[0-9A-Za-z.\-]+', str(r.get('tag_name', '')))
              and version_key(r['tag_name']) >= OLDEST and fits(r['tag_name']) and not r.get('draft')
              and any(str(a.get('name', '')).endswith('-python.zip') for a in r.get('assets', []))]
    return sorted(usable, key=lambda r: version_key(r['tag_name']), reverse=True)


def recommended(releases):
    """The one of list_releases() to take without a wish of one's own: the newest that is not marked as a test version."""
    return next((r for r in releases if not r.get('prerelease')), releases[0])


def stick_releases(fetch=fetch):
    """The releases worth a look for a USB stick, newest first: no test versions, nothing before usb_stick.NBT_TAG."""
    return sorted((r for r in all_releases(RELEASES, fetch) if not r.get('draft') and not r.get('prerelease')
                   and re.fullmatch(r'v\d[0-9A-Za-z.\-]+', str(r.get('tag_name', '')))
                   and version_key(r['tag_name']) >= version_key(usb_stick.NBT_TAG)
                   and any(str(a.get('name', '')).endswith('-python.zip') for a in r.get('assets', []))),
                  key=lambda r: version_key(r['tag_name']), reverse=True)


def stick_ready(folder):
    """True when this downloaded release can go on a stick: its installer makes sticks the way ours does, and we know a
    place for every file. The one of usb_stick.NBT_TAG was looked at by a person."""
    folder = Path(folder)
    try:
        if folder.name != usb_stick.NBT_TAG and (folder / STICK_MARK).read_text().strip() not in usb_stick.STICK_CODES:
            return False
        manifest = json.loads((folder / 'payload' / 'manifest.json').read_text(encoding='utf-8'))
        if manifest.get('layout') != 'slots':
            return False
        usb_stick.fits_stick(manifest)
        return True
    except (InstallError, usb_stick.v150.InstallError, OSError, ValueError, LookupError, TypeError, AttributeError):
        return False


def whole(folder, log):
    """True when every file of this downloaded release is there and undamaged."""
    try:
        use_release(folder)
        return True
    except InstallError as exc:
        log(str(exc))
        return False


def get_stick_release(log, fetch=fetch, cache=None, progress=None, tries=3):
    """The folder of the newest release a USB stick can be made of. valinet changed how that works? Then the one before."""
    cache = Path(cache or cache_dir())
    here = sorted((p.parent.parent for p in cache.glob('v*/payload/manifest.json') if not p.parent.parent.suffix == '.part'
                   and version_key(p.parent.parent.name) >= version_key(usb_stick.NBT_TAG) and stick_ready(p.parent.parent)),
                  key=lambda p: version_key(p.name), reverse=True)
    before = engine.payload_dir
    try:
        try:
            releases = stick_releases(fetch)
            for release in releases[:tries]:
                try:
                    folder = get_release(release, log, progress, cache, fetch)[0]
                except NotDownloaded:
                    raise
                except (InstallError, zipfile.BadZipFile) as exc:
                    log('%s: %s' % (release['tag_name'], exc))
                    continue
                if stick_ready(folder):
                    return folder
                log('%s makes sticks in a way this app does not know yet. Using the one before.' % release['tag_name'])
        except (NotDownloaded,) + TROUBLE as exc:
            here = [p for p in here if whole(p, log)]
            if not here:
                raise exc if isinstance(exc, InstallError) else NotDownloaded('%s.' % why(exc))
            log('%s Using the version already here.' % (exc if isinstance(exc, InstallError) else why(exc) + '.'))
            # GitHub did not answer: any of them. Else not one that valinet has taken back since then
            return here[0]
        here = [p for p in here if p.name in [r['tag_name'] for r in releases] + [usb_stick.NBT_TAG] and whole(p, log)]
        if here:
            return here[0]
        return get_tagged(usb_stick.NBT_TAG, log, progress, cache, fetch)[0]
    finally:
        engine.payload_dir = before         # the steps with the cable go on with the release chosen there


TAG = r'[0-9A-Za-z][\w.+\-]*'
PACKAGE = r'(?i).*(-python\.zip|-python-.*\.zip)'        # the Python version of a release: valinet's name for it, and JayJay3071's


def read_link(text):
    """What a pasted link points to: ('owner/repository', tag, or None for its newest version). No internet needed."""
    text = text.strip().strip('<>"\'')
    try:
        link = urllib.parse.urlsplit(text if '://' in text else 'https://' + text)
        host, parts = (link.hostname or '').lower(), [urllib.parse.unquote(p) for p in link.path.split('/') if p]
    except ValueError:
        host, parts = '', []
    if host not in ('github.com', 'www.github.com'):
        raise InstallError('That is not a link to GitHub. It has to start with https://github.com/')
    if len(parts) < 2 or not re.fullmatch(r'[0-9A-Za-z\-]+', parts[0]) or not re.fullmatch(r'[\w\-][\w.\-]*', parts[1]):
        raise InstallError('That link does not lead to a project. Copy the whole address from the browser.')
    where, rest = '%s/%s' % (parts[0], parts[1][:-4] if parts[1].endswith('.git') else parts[1]), parts[2:]
    if rest in ([], ['releases'], ['releases', 'latest']):
        return where, None
    if len(rest) == 3 and rest[:2] == ['releases', 'tag'] or len(rest) == 4 and rest[:2] == ['releases', 'download']:
        if re.fullmatch(TAG, rest[2]):
            return where, rest[2]
    raise InstallError('There is no finished version behind that link. On the page of the project click "Releases", then the name '
                       'of the version, and copy that address.')


def can_stick(folder):
    """Raises InstallError when this downloaded version cannot be installed with a stick made by this app."""
    folder = Path(folder)
    manifest = json.loads((folder / 'payload' / 'manifest.json').read_text(encoding='utf-8'))
    try:
        usb_stick.fits_stick(manifest)
        loader = next(f['source'] for f in manifest['files'] if f['target'].endswith('/NbtAndroidAuto/libNbtAndroidAuto.so'))
        updates = b'NbtAndroidAutoUpdate' in (folder / 'payload' / loader).read_bytes()
    except (usb_stick.v150.InstallError, LookupError, StopIteration, TypeError, AttributeError) as exc:
        raise InstallError('This version has files this app has no place for (%s).' % exc)
    if not updates:
        raise InstallError('This version cannot be installed with a stick. That needs one that is made for it: valinet\'s from '
                           '2026.12.24 on, or one of another maker that is based on it.')
    made = (folder / STICK_MARK).read_text().strip()
    if made not in usb_stick.STICK_CODES + ('none',):      # none: a test build that comes without an installer
        raise InstallError('This version makes its stick in a way this app does not know yet. Get a newer Easy AACP, or use the '
                           'installer of that project.')


def get_linked(link, log, progress=None, cache=None, fetch=fetch):
    """The folder with the version a pasted link points to, downloaded and checked."""
    where, tag = read_link(link)
    page, before = 'https://api.github.com/repos/%s/releases' % where, engine.payload_dir
    try:
        if tag:
            release = ask_github(page + '/tags/' + urllib.parse.quote(tag), fetch)
        else:
            usable = [r for r in all_releases(page + '?per_page=100', fetch) if not r.get('draft')
                      and any(re.fullmatch(PACKAGE, str(a.get('name', ''))) for a in r.get('assets', []))]
            if not usable:
                raise InstallError('This project has no version for the NBT that this app can use.')
            usable.sort(key=lambda r: str(r.get('published_at') or ''), reverse=True)     # GitHub's own order is not by time
            release = recommended(usable)
        folder = get_release(release, log, progress, cache, fetch, where)[0]
        can_stick(folder)
        return folder
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise InstallError('GitHub does not know that version. Copy the link again, the whole of it.')
        raise InstallError('%s.' % why(exc))
    except zipfile.BadZipFile:
        raise InstallError('The file behind that link is not a package this app can use.')
    except TROUBLE as exc:
        raise InstallError('%s.' % why(exc))
    finally:
        engine.payload_dir = before


def app_key(version):
    """1.0-beta1 < 1.0-beta2 < 1.0 < 1.0.1 < 1.1; None when it is no version of this app."""
    found = re.fullmatch(r'(\d+)\.(\d+)(?:\.(\d+))?(?:-beta(\d+))?', version)
    return found and tuple(int(n or 0) for n in found.groups()[:3]) + (int(found.group(4) or 10 ** 6),)


def newer_app(fetch=fetch):
    """The version of a newer release of this app, or None; None too when that cannot be found out now."""
    try:
        found = ask_github(APP_RELEASES, fetch)
        tags = [str(r.get('tag_name', '')) for r in found if isinstance(r, dict) and not r.get('draft')]
    except Exception:           # only a hint: whatever is wrong with it, the download it comes after goes on
        return None
    known = [(app_key(tag[1:]), tag[1:]) for tag in tags if tag.startswith('v') and app_key(tag[1:])]
    newest = max(known, default=(app_key(VERSION), None))
    return newest[1] if newest[0] > app_key(VERSION) else None


def get_release(release, log, progress=None, cache=None, fetch=fetch, linked=None):
    """Download this release unless it is here already. Returns (folder, version, note). linked: 'owner/repository' of a pasted
    link. Its folder has another kind of name, so that nothing else in this app takes that version by itself."""
    cache = Path(cache or cache_dir())
    tag = str(release.get('tag_name', ''))
    if not re.fullmatch(TAG if linked else r'v[0-9A-Za-z.\-]+', tag):
        raise InstallError('GitHub answered with a release name this app does not understand: %r' % tag)
    folder = cache / ('link--%s--%s' % (linked.replace('/', '--'), tag) if linked else tag)
    downloads = 'https://github.com/%s/releases/download/' % linked if linked else DOWNLOADS
    asset = next((a for a in release.get('assets', [])
                  if re.fullmatch(PACKAGE if linked else r'.*-python\.zip', str(a.get('name', '')))), None)
    if (folder / 'payload' / 'manifest.json').is_file() and (folder / INSTALLER_MARK).is_file() and not looked_at_before(folder):
        now = str(asset.get('digest') or '').split(':')[-1].lower() if linked and asset else ''
        if now and not ((folder / ZIP_MARK).is_file() and (folder / ZIP_MARK).read_text().strip() == now):
            log('The file behind this link is another one than last time: downloading it again')
        else:
            try:
                return folder, use_release(folder), 'already the newest'
            except InstallError as exc:
                log('%s: downloading it again' % exc)
    if not asset:
        raise InstallError('This release has no package this app can use.')
    name = asset['name']
    if linked and not re.fullmatch(r'[\w.+\-]+', name):
        raise InstallError('This release has a file with a name this app does not understand: %r' % name)
    sums, part, told = {}, None, str(asset.get('digest') or '').split(':')[-1].lower()
    try:
        try:
            listed = fetch(downloads + tag + '/SHA256SUMS.txt')
        except urllib.error.HTTPError as exc:
            if not (linked and told and exc.code == 404):       # a test build without the list: GitHub's own checksum is enough
                raise
            listed = b''
        for line in listed.decode('utf-8', 'replace').splitlines():
            words = line.split()
            if len(words) >= 2:
                sums[words[-1].lstrip('*')] = words[0].lower()
        log('Downloading %s' % name)
        cache.mkdir(parents=True, exist_ok=True)
        part = cache / ('%s.%s.download' % (folder.name, re.sub('[^0-9a-f]', '', sums.get(name, told if linked else ''))[:12]))
        data = fetch(downloads + tag + '/' + name, progress, part)
    except TROUBLE as exc:
        kept = part.stat().st_size if part and part.is_file() else 0
        raise NotDownloaded('The download stopped. %s.%s' % (
            why(exc), '\nNext: try again. The %.1f MB that are here are kept, it goes on from there.' % (kept / 1e6)
            if kept else ''))
    digest = hashlib.sha256(data).hexdigest()
    wanted = {sums.get(name, told if linked else None), told or digest}
    if wanted != {digest}:
        part.unlink(missing_ok=True)
        raise InstallError('The download does not match its checksum. Try again.')
    log('Checksum OK: %s' % digest)
    try:
        unpack(data, folder)
    except OSError as exc:
        raise NotDownloaded('The download is fine, but it could not be saved on this computer (%s). Is the disk full, or does an '
                            'antivirus program block it?' % (exc.strerror or exc))
    for kept in cache.glob('*.download'):
        kept.unlink(missing_ok=True)
    return folder, use_release(folder), 'downloaded'


def drive_kind(drive):
    """(Windows' number for the kind of drive: 2 a stick, 3 a drive in the computer, 4 a network drive, 5 a CD; how it is
    formatted, '' when Windows does not say). On a Mac words instead of the other numbers. None where it is neither."""
    if MAC:
        return mac_stick.drive_kind(drive)
    if sys.platform != 'win32':
        return None
    import ctypes
    windows, root, name = ctypes.windll.kernel32, Path(drive).resolve().anchor, ctypes.create_unicode_buffer(64)
    told = windows.GetVolumeInformationW(root, None, 0, None, None, None, name, len(name))
    return windows.GetDriveTypeW(root), name.value.upper() if told else ''


def stick_here():
    """The drive of the USB stick when exactly one is plugged in: the window to choose it opens there. Else None."""
    if MAC:
        there = [s[0] for s in sticks()]
        return there[0] if len(there) == 1 and os.path.isdir(there[0]) and not there[0].startswith('/dev/') else '/Volumes'
    if sys.platform != 'win32':
        return None
    import ctypes
    windows = ctypes.windll.kernel32
    there = windows.GetLogicalDrives()
    found = [letter + ':\\' for i, letter in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
             if there >> i & 1 and windows.GetDriveTypeW(letter + ':\\') == 2]
    found = [root for root in found if os.path.isdir(root)]        # not a card reader without a card
    return found[0] if len(found) == 1 else None


def _ask_drive(root, codes, tries=1, first=None):
    """Sends these commands (IOCTL number, bytes to send, bytes of the answer) to a drive. The last answer, or None when one of
    them failed. The first one is tried again for a while: another program can still be looking at the drive."""
    import ctypes
    windows = ctypes.WinDLL('kernel32', use_last_error=True)
    windows.CreateFileW.restype = ctypes.c_void_p
    windows.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
    windows.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
                                        ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    windows.FlushFileBuffers.argtypes = windows.CloseHandle.argtypes = [ctypes.c_void_p]
    write = any(code != 0x7405C for code, _, _ in codes)
    drive = windows.CreateFileW('\\\\.\\' + root[:2], 0xC0000000 if write else 0x80000000, 3, None, 3, 0, None)     # shared, existing
    if drive in (None, ctypes.c_void_p(-1).value):
        return None
    try:
        if write:
            windows.FlushFileBuffers(drive)
        answer = b''
        for i, (code, sent, size) in enumerate(codes):
            for again in range(tries if not i else 1):
                got, count = ctypes.create_string_buffer(size or 1), ctypes.c_ulong()
                if windows.DeviceIoControl(drive, code, sent or None, len(sent), got if size else None, size, ctypes.byref(count), None):
                    break
                time.sleep(0.4)
            else:
                return None
            answer = got.raw[:count.value]
        return answer
    finally:
        windows.CloseHandle(drive)


def _length(root):
    """The size of a drive that has no format, 0 when Windows does not say."""
    answer = _ask_drive(root, [(0x7405C, b'', 8)])          # IOCTL_DISK_GET_LENGTH_INFO
    return int.from_bytes(answer, 'little') if answer else 0


def eject(root):
    """Like "Eject" in Windows: everything is written, and the stick can be pulled out. False: the computer did not let it go."""
    if MAC:
        return mac_stick.eject(root)
    if sys.platform != 'win32' or drive_kind(root)[0] != 2:
        return False
    # lock it (nobody else uses it), take it off, let it out, eject: the way Microsoft describes it
    return _ask_drive(root, [(0x90018, b'', 0), (0x90020, b'', 0), (0x2D4804, b'\0', 0), (0x2D4808, b'', 0)], tries=12) is not None


def plugged(root):
    """True while Windows still has this drive letter: also after eject(), until somebody pulls the stick out. A Mac forgets
    a stick with the eject()."""
    if MAC:
        return os.path.ismount(root)
    if sys.platform != 'win32':
        return False
    import ctypes
    return bool(ctypes.windll.kernel32.GetLogicalDrives() >> ord(root[0].upper()) - 65 & 1)


PICK_STICK = 'Choose the USB stick, in the list on the left.'
LOCKED = 'This stick is write-protected. Look for a small switch on it, or take another one.'
IN_USE = 'Another program is using this stick. Close its files and windows, then try again.'
FORMAT_LIMIT = 32 * 1024 ** 3               # Windows makes no FAT32 above that
ROOM = 25 * 1024 ** 2                       # what a version needs on the stick, and a bit


def not_to_format(stick, there, kind, system):
    """Why this stick must not be formatted, or None. stick: the one the owner said yes to; there: sticks() now; kind: what
    Windows says about that drive now (2: a stick); system: the drive of Windows. Only answers, touches nothing."""
    now = next((s for s in there if s[0] == stick[0]), None)
    if not now or (now[1], now[2], now[4], now[5]) != (stick[1], stick[2], stick[4], stick[5]):
        return 'That is not the same stick any more. Nothing was deleted. Look which one is plugged in, then try again.'
    if kind != 2 or stick[0][:2].lower() == system[:2].lower() or not 0 < now[4] <= FORMAT_LIMIT:
        return 'This app only formats USB sticks of up to 32 GB. Nothing was deleted.'
    return None


def in_the_way(stick):
    """Why nothing can be written to a stick (an entry of sticks()) that has the right format, although formatting it would
    help: (a few words, a sentence), or None. Only looks."""
    try:
        old = usb_stick.other_updates(stick[0]) + [n for n in os.listdir(stick[0]) if n.lower() == STOP_FILE]
    except OSError:                         # make_stick() says what is wrong with it
        return None
    if old:
        return 'An old file is in the way.', 'There is an old file for the car on it (%s). The car could use that one instead.' % ', '.join(old[:3])
    if stick[3] < ROOM < stick[4]:
        return 'It is too full.', 'There is not enough space left on it.'
    return None


def used(stick):
    """How much is on a stick (an entry of sticks()), as a sentence. Only the size: what the files are called is nobody's
    business, and this app does not show or pass on their names. '' when Windows does not say."""
    kind, free, size = stick[2:5]
    return 'Used: %s.' % (amount(size - free) if size - free >= 10 ** 6 else 'less than 1 MB') if kind and 0 <= free <= size and size else ''


def format_stick(stick, log):
    """Formats the stick the owner has said yes to (an entry of sticks()) as FAT32, which deletes what is on it. Looks again
    first that it is still that very one: another stick can have its letter by now. Returns where it is afterwards."""
    root = stick[0]
    refused = not_to_format(stick, sticks(), drive_kind(root)[0], os.environ.get('SystemDrive', 'C:'))
    if refused:
        raise InstallError(refused)
    if MAC:
        there = mac_stick.stick_at(root)
        if not there or there['number'] != stick[5]:
            raise InstallError(not_to_format(stick, [], 2, ''))
        log('Formatting %s as FAT32' % there['disk'])
        now, wrong = mac_stick.erase(there, log)
        if wrong:
            raise InstallError({'locked': LOCKED, 'busy': IN_USE, 'not allowed': ALLOW}.get(wrong, 'The Mac could not format this stick. Pull it out, plug it in '
                                                                             'and try again, or take another one.'))
        log('Formatted: %s' % there['disk'])
        return now
    import ctypes
    heard_of, told = [], ctypes.WINFUNCTYPE(ctypes.c_ubyte, ctypes.c_int, ctypes.c_ulong, ctypes.c_void_p)

    def heard(what, _, info):
        if what == 11:                      # done, and whether it worked
            what = 'done' if info and ctypes.cast(info, ctypes.POINTER(ctypes.c_ubyte))[0] else 'failed'
        heard_of.append(what)
        return 1
    heard = told(heard)
    windows = ctypes.windll.LoadLibrary('fmifs.dll')        # what the Format window of Windows uses itself
    windows.FormatEx.restype = None
    windows.FormatEx.argtypes = [ctypes.c_wchar_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_ulong, told]
    log('Formatting %s as FAT32' % root)
    for _ in range(10):
        heard_of.clear()
        windows.FormatEx(root, 11, 'FAT32', 'CARPLAY', 1, 0, heard)        # 11: a removable drive. 1: quick
        if 'done' in heard_of or 8 not in heard_of:
            break
        time.sleep(1)                       # 8: in use. Windows itself looks at a stick for a while after it is plugged in
    if 'done' not in heard_of or drive_kind(root) != (2, 'FAT32'):
        log('Format: Windows says %s' % sorted(set(map(str, heard_of))))
        raise InstallError(LOCKED if 7 in heard_of else IN_USE if 8 in heard_of else
                           'Windows could not format this stick. Take another one.')
    log('Formatted: %s' % root)
    return root


def sticks():
    """The USB sticks that are plugged in: (drive, name, format, free bytes, size, number of this format). Size 0: not known."""
    if MAC:
        return mac_stick.sticks()
    if sys.platform != 'win32':
        return []
    import ctypes
    windows, found = ctypes.windll.kernel32, []
    there, before = windows.GetLogicalDrives(), windows.SetErrorMode(1)     # 1: no window about a reader without a card
    try:
        for i in range(26):
            root = chr(65 + i) + ':\\'
            if not there >> i & 1 or windows.GetDriveTypeW(root) != 2:
                continue
            name, kind, number = ctypes.create_unicode_buffer(261), ctypes.create_unicode_buffer(261), ctypes.c_ulong()
            free, size = ctypes.c_ulonglong(), ctypes.c_ulonglong()
            if windows.GetVolumeInformationW(root, name, 261, ctypes.byref(number), None, None, kind, 261):
                windows.GetDiskFreeSpaceExW(root, ctypes.byref(free), ctypes.byref(size), None)
                found.append((root, name.value, kind.value, free.value, size.value, number.value))
            elif windows.GetLastError() == 1005:         # a stick without a format Windows knows
                found.append((root, '', '?', 0, _length(root), 0))
    finally:
        windows.SetErrorMode(before)
    return found


ALLOW = ('The Mac does not let this app use the stick. Open System Settings > Privacy & Security > Files & Folders, find this app (or '
         'Terminal), switch "Removable Volumes" on, then try again.')


def short(root):
    """A drive as people know it: "E:", or the whole place on a Mac."""
    return root[:2] if root[1:2] == ':' else root


def check_stick(drive):
    """The Path of a USB stick a car can read, and the names on it. Everything else is refused."""
    drive = Path(drive)
    if not drive.is_dir():
        raise InstallError('This drive cannot be opened. Is the stick still in?')
    if drive.resolve() != Path(drive.resolve().anchor) and not os.path.ismount(drive):
        raise InstallError('That is a folder. Choose the stick itself%s: the file has to be on the top '
                           'level of the stick.' % ('' if MAC else ' (its drive letter)'))
    system = os.environ.get('SystemDrive')
    if system and drive.resolve().drive.lower() == system.lower() or drive.resolve() == Path('/'):
        raise InstallError('That is the drive of this computer, not a USB stick.')
    kind, formatted = drive_kind(drive) or (2, '')
    if kind != 2:
        raise InstallError('That is not a USB stick, but %s. Choose the stick, or try another one.' % (
            {3: 'a drive of this computer', 4: 'a network drive', 5: 'a CD or DVD'}.get(kind, kind if MAC else 'something else')))
    if MAC and formatted not in ('FAT32', 'FAT'):
        raise InstallError('This stick is formatted as %s, and the car needs FAT32 with a Master Boot Record. This app can format it: go '
                           'back, plug it in and click "Format". That deletes what is on it.' % formatted)
    if formatted not in ('', 'FAT32', 'FAT'):
        raise InstallError('This stick is formatted as %s, and the car needs FAT32. Take a stick of 32 GB or less and '
                           'format it in Windows Explorer: right-click the stick > Format > FAT32. That deletes what is on '
                           'it.' % formatted)
    try:
        names = os.listdir(drive)
    except OSError as exc:
        if MAC and exc.errno == 1:
            raise InstallError(ALLOW)
        raise InstallError('The stick could not be read (%s). Is it still in?' % (exc.strerror or exc))
    return drive, names


def private(text):
    """text without the name of the Windows account and without digits of the VIN: people post what they see here."""
    text = re.sub(r'[A-Z]:[\\/]+Users[\\/]+[^\\/:*?"<>|\r\n]+(?=[\\/])', '~', text, flags=re.IGNORECASE)
    home = str(Path.home())
    if len(home) > 3:
        for way in {home, home.replace('\\', '\\\\'), home.replace('\\', '/')}:
            text = re.sub(re.escape(way) + r'(?!\w)', '~', text, flags=re.IGNORECASE)
    text = re.sub(r'/Volumes/[^/\r\n]+?(?=/|[\'"]|: | is |$)', '/Volumes/(stick)', text, flags=re.MULTILINE)     # can be somebody's name
    text = re.sub(r'\bUPD(?!12345\b)\d{5}(?!\d)', 'UPD.....', text, flags=re.IGNORECASE)     # often the last digits of the VIN
    return re.sub(r'\b(?:WB[ASXY]|WMW|5UX|5YM|4US|3MW)[A-HJ-NPR-Z0-9]{14}\b', '(VIN)', text, flags=re.IGNORECASE)


class SessionLog:
    """What "Show details" shows, kept in a file as well: for when the window is gone. The session before stays too."""

    def __init__(self, folder=None):
        self.path = Path(folder or cache_dir()) / 'session.log'
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.is_file():
                os.replace(self.path, self.path.with_name('session-before.log'))
            self.write('%s %s, %s' % (TITLE, VERSION, time.strftime('%Y-%m-%d %H:%M')))
        except OSError:
            pass

    def write(self, text):
        try:
            with open(self.path, 'a', encoding='utf-8') as file:
                file.write(text + '\n')
        except OSError:                         # a full disk is no reason to stop an install
            pass


# --------------------------------------------------------------------------------------------------------------------
# 2 Connect
def answers(host, port, timeout=1.5):
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


def neighbours():
    """The 169.254.x.x addresses this computer has just talked to (its ARP table): after a restart the head unit
    sometimes takes another address than 169.254.199.99. Reads a table, scans nothing."""
    try:
        text = subprocess.run(['arp', '-an' if MAC else '-a'], capture_output=True, timeout=10,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout.decode('ascii', 'replace')
    except (OSError, subprocess.SubprocessError):
        return []
    own = set(re.findall(r'(169\.254\.\d+\.\d+) ---', text))     # Windows: "Interface: 169.254.3.4 --- 0x5"
    own |= set(re.findall(r'(169\.254\.\d+\.\d+)\) at .* permanent', text))      # a Mac: "? (169.254.3.4) at 1:2:3:4:5:6 on en5 permanent"
    found = []
    for address in re.findall(r'169\.254\.\d+\.\d+', text):
        if address not in own and address not in found and not address.endswith('.255'):
            found.append(address)
    return found


def find_car(log, hosts=None, ports=PORTS):
    """(host, port) of the first address where SSH answers. InstallError says why there is none."""
    tried = list(hosts or [engine.DEFAULT_HOST])
    for host in tried:
        for port in ports:
            log('Trying %s port %d' % (host, port))
            if answers(host, port):
                return host, port
    source = engine._enet_source(engine.DEFAULT_HOST)
    gateway = engine._discover_gateway(source) if source else None      # also fills the ARP table
    for host in neighbours():
        if host in tried or host == gateway:
            continue
        for port in ports:
            log('Trying %s port %d' % (host, port))
            if answers(host, port):
                return host, port
    if gateway:
        log('The car (gateway %s) answers, the head unit does not' % gateway)
        raise InstallError('The cable works, but the head unit does not let this app in:\n'
                           '- iDrive is still starting: wait a minute, try again.\n'
                           '- SSH was never unlocked: use "Unlock SSH (first time)".')
    raise InstallError('No car found. Check these, then try again:\n'
                       '- ENET cable in at both ends.\n'
                       '- Ignition on for a minute.\n'
                       '- VPN off.')


def read_car(nbt):
    """What is on the head unit. Only reads."""
    unlock.require_nbt(nbt)
    running, selected = engine.slot_state(nbt)
    versions, broken = {}, None
    for slot in 'ab':
        if exists(nbt, '%s/slot-%s/%s' % (RT_DIR, slot, MAIN_PLUGIN)):
            text = nbt.run("cat '%s/slot-%s/version'" % (RT_DIR, slot), check=False)[1].decode('ascii', 'replace')
            versions[slot] = text.strip().split('\n')[0] or 'unknown version'
    if selected != running and selected in versions and exists(nbt, '%s/slot-%s/%s' % (RT_DIR, selected, SLOT_MARK)):
        broken = versions.pop(selected)     # half written, or it crashed: iDrive does not start it, so neither offer that
    return {'running': running, 'selected': selected, 'versions': versions, 'broken': broken,
            'off': None if running else switched_off(nbt)}


# Why the loader started nothing on purpose: (what step 2 says, what to do now)
OFF = {
    'file': ('switched off, as after an uninstall that was not finished', 'install again, or uninstall'),
    'over': ('switched off until iDrive starts again', 'restart iDrive'),
}


def switched_off(nbt):
    """A key of OFF, or None: the loader says of this start that it was told to load nothing (aa_loader.c, info())."""
    if 'running=disabled' not in nbt.run("cat '%s'" % SLOT_INFO, check=False)[1].decode('ascii', 'replace'):
        return None
    return 'file' if exists(nbt, '%s/disabled' % RT_DIR) else 'over'


def exists(nbt, path):
    return nbt.run("test -e '%s'" % path, check=False)[0] == 0


def describe(car):
    if not car['versions']:
        return ('Connected. %s is on the car, but iDrive does not start it: it is not complete, or it crashed at its first '
                'start.' % car['broken'] if car['broken'] else 'Connected. Nothing installed yet.')
    now = car['running'] or (car['selected'] if car['selected'] in car['versions'] else next(iter(car['versions'])))
    text = 'Connected. Installed: %s' % car['versions'].get(now, 'nothing')
    if car['off']:
        return '%s, but %s.' % (text, OFF[car['off']][0])
    if car['selected'] != now and car['selected'] in car['versions']:
        text += ' (restart iDrive to start %s)' % car['versions'][car['selected']]
    return text


def install_version(nbt, log):
    """valinet's install, never over the version that is known to run. By itself it writes next to the one that runs NOW;
    when none does (it is switched off, the coding is gone, iDrive is still starting) it writes into the selected
    slot, whatever is there."""
    (running, selected), slot = engine.slot_state(nbt), None
    has = lambda name: exists(nbt, '%s/slot-%s/%s' % (RT_DIR, selected, name))
    if not running and has(MAIN_PLUGIN) and has(SLOT_PROVEN) and not has(SLOT_MARK):
        slot = 'b' if selected == 'a' else 'a'
    engine.install(nbt, log, slot=slot)


# --------------------------------------------------------------------------------------------------------------------
# after the install
def previous_slot(car):
    """The slot "back to the previous version" would use, or None."""
    other = 'b' if car['selected'] == 'a' else 'a'
    return other if other in car['versions'] else None


def go_back(nbt, log):
    """Name the other slot in the slot file, as About > "Reboot and use slot B" does. Never a slot that is marked:
    that one is half written or crashed at its first start."""
    car = read_car(nbt)
    slot = previous_slot(car)
    if not slot:
        raise InstallError('There is no previous version on the head unit.')
    if exists(nbt, '%s/slot-%s/%s' % (RT_DIR, slot, SLOT_MARK)):
        raise InstallError('The previous version (%s) never passed its 2-minute check, so going back to it is not '
                           'safe. Nothing was changed.' % car['versions'][slot])
    nbt.put((slot + '\n').encode('ascii'), SLOT_FILE, '644')
    log('Slot %s (%s) is used from the next start on' % (slot.upper(), car['versions'][slot]))
    return car['versions'][slot]


def read_options(nbt):
    """(the options the version that starts next knows, those that are on)."""
    _, selected = engine.slot_state(nbt)
    boot = nbt.run("cat '%s/slot-%s/boot.sh'" % (RT_DIR, selected), check=False)[1].decode('utf-8', 'replace')
    names = [name for name, _ in OPTIONS] + [name for name, _ in CLUSTERS if name]
    known = {n for n in names if re.search(r'\$P/%s(?![\w-])' % re.escape(n), boot)}
    return known, {n for n in known if exists(nbt, '%s/%s' % (RT_DIR, n))}


def write_options(nbt, log, wanted):
    """Switch the options so that exactly wanted are on. Returns True when something changed."""
    known, on = read_options(nbt)
    for name in sorted((set(wanted) & known) - on):
        nbt.run("touch '%s/%s'" % (RT_DIR, name))
        log('on:  %s' % name)
    for name in sorted(on - set(wanted)):
        path = '%s/%s' % (RT_DIR, name)
        line = nbt.run("cat '%s'" % path, check=False)[1].decode('ascii', 'replace').strip()
        nbt.run("rm -f '%s'" % path)
        log('off: %s%s' % (name, ' (it had this line in it: %s)' % line if line else ''))
    return (set(wanted) & known) != on


class SwitchedOff(RuntimeError):
    """iDrive is back and was told to load nothing. Nothing went wrong."""

    def __init__(self, car):
        self.car, self.title = car, 'Switched off'
        super().__init__('iDrive is back, without CarPlay / Android Auto: %s.\nNext: %s.' % OFF[car['off']])


def wait_until_good(connect, say, clock=time.monotonic, sleep=time.sleep, down_limit=150, limit=600,
                    load_limit=240):
    """After a restart: wait for the head unit to go, come back, and mark the version as proven. connect() returns an
    Nbt or raises InstallError. Returns the version that runs."""
    start = clock()
    gone, back = False, None
    while clock() - start < limit:
        nbt = None
        try:
            nbt = connect()
            if gone:
                back = back or clock()
                car = read_car(nbt)
                running, wanted = car['running'], car['selected']
                if car['off']:
                    raise SwitchedOff(car)
                if running and running != wanted:
                    raise RuntimeError('The new version did not start, so the head unit went back to %s by itself. '
                                       'Save the logs and report it.' % car['versions'].get(running, 'the old one'))
                if running and exists(nbt, '%s/slot-%s/%s' % (RT_DIR, running, SLOT_PROVEN)):
                    return car['versions'].get(running, '?')
                if not running and 'running=none' in nbt.run("cat '%s'" % SLOT_INFO, check=False)[1].decode('ascii', 'replace'):
                    raise RuntimeError('iDrive is back, without CarPlay / Android Auto: %s crashed at its first start or is not '
                                       'complete, so iDrive leaves it out.\nNext: save the logs and report it. Then uninstall, '
                                       'or install another version.' % (car['broken'] or 'the version on it'))
                # the loader writes this file at every start, whatever it then starts: without it iDrive never ran it
                if clock() - back > load_limit and not exists(nbt, SLOT_INFO):
                    raise RuntimeError(NOT_LOADED)
                say('It is back. Checking the new version for 2 minutes: leave the ignition on, do not lock the car.')
            elif clock() - start > down_limit:
                raise RuntimeError('The head unit does not seem to have restarted. Hold the power button for about '
                                   '30 seconds.')
        except (InstallError, OSError, EOFError):
            if not gone:
                say('Restarting. This takes a minute or two.')
            gone = True
        finally:
            if nbt:
                nbt.close()
        sleep(5)
    raise RuntimeError('No answer about the 2-minute check. Look at the iDrive screen: a green box means it is fine.\n'
                       'Next: connect again. Step 2 then shows which version runs.')


# --------------------------------------------------------------------------------------------------------------------
# when something went wrong: what is on the car now. Only what is certain.
LOST, SILENT = 'The connection to the car was lost.', 'The car stopped answering.'


class Trouble(RuntimeError):
    """An error at another step, or with another large line, than the job it happened in."""

    def __init__(self, text, step=None, title=None):
        super().__init__(text)
        self.step, self.title = step, title


def said(exc):
    return str(exc) if isinstance(exc, (InstallError, RuntimeError)) else '%s: %s' % (type(exc).__name__, exc)


class Stages:
    """How far engine.install() got, from what it logs."""
    BEFORE, WRITING, LAST_STEPS, DONE = range(4)

    def __init__(self):
        self.stage, self.running = self.BEFORE, None

    def log(self, text):
        for target in 'AB':
            for running in ('A', 'B', engine.tr('slot_none')):
                if text == engine.tr('slot_target') % (target, running):
                    self.stage, self.running = self.WRITING, running.lower()
        if self.stage == self.WRITING and text.endswith(' files unchanged, not written again'):
            self.stage = self.LAST_STEPS
        elif text == engine.tr('done_install'):
            self.stage = self.DONE

    def left(self, before, now):
        """before, now: what read_car() said before the install and after it failed (None: no answer any more)."""
        if self.stage == self.BEFORE:
            return 'No version on your car was changed.'
        if self.stage == self.DONE:
            raise Trouble('The install is complete, only the connection was lost after it.\n'
                          'Next: connect again, then restart iDrive.', 1, 'Connection lost')
        runs = before['versions'].get(self.running)
        runs = 'Your car still runs %s. ' % runs if runs and (not now or now['running'] == self.running) else ''
        again = 'install again' if now else 'check the cable, then install again'
        if self.stage == self.WRITING:
            return '%sThe unfinished copy next to it will not start.\nNext: %s.' % (runs, again) if runs else (
                'The unfinished copy on the car will not start.\nNext: %s.' % again)
        return '%sThe new files are there, but the last steps are not finished.\nNext: %s, before you restart iDrive.' % (
            runs, again)


def left_unchanged(before, now):
    return 'Nothing was changed on your car.'


def left_options(before, now):
    return 'Some of the settings may be changed already.\nNext: open "Cluster and HUD..." again to see them.'


def left_uninstall(before, now):
    return 'Part of it may be removed already.\nNext: uninstall again.'


def left_back(before, now):
    if not now:
        return ('It is not certain whether the car got it.\nNext: check the cable, then connect again. Step 2 shows which '
                'version starts next.')
    if now['selected'] != before['selected']:
        return 'The car is set to the previous version all the same.\nNext: restart iDrive.'
    return 'Nothing was changed on your car.'


# --------------------------------------------------------------------------------------------------------------------
# the look: one dark scheme, graphite with the red of an F10's instrument lighting at night (measured in
# a photo: 'accent' the needles, 'lit' where they glow most). As red is the accent, what failed is in the yellow of a
# warning light. Colours by what they are for.
UI = {
    'page': '#17191C', 'side': '#1F2226', 'raised': '#2C3035', 'hover': '#3A3F46', 'field': '#131517',
    'line': '#4A5058', 'text': '#F2F3F4', 'soft': '#C9CDD2', 'muted': '#9FA5AC', 'off': '#7D848C',
    'accent': '#C73123', 'accent_hover': '#D93425', 'on_accent': '#FFFFFF', 'lit': '#DE3425', 'now': '#351D1B',
    'ok': '#74D3A0', 'on_ok': '#08220F', 'bad': '#F2C14E', 'on_bad': '#241A02', 'glass': '#0C0D0F', 'unlit': '#22262B',
}
TILES = ('#DE3425', '#74D3A0', '#6DB7E8', '#C9CDD2', '#6DB7E8', '#C9CDD2', '#DE3425', '#74D3A0')


def sharp_text():
    """Windows: draw at the display's own resolution, not enlarged (blurry). Before the first window."""
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def picture(root, width, height, back, boxes):
    """An image of round-cornered boxes with smooth edges (Tk draws curves jagged). A box: (x, y, w, h, radius, fill,
    line colour or None, line width); later boxes on top. A circle is a box with radius w / 2."""
    def rgb(colour):
        return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))

    pixels = [[rgb(back)] * width for _ in range(height)]
    for x, y, w, h, radius, fill, line, thick in boxes:
        fill, line = rgb(fill), rgb(line or fill)
        for row in range(max(0, int(y)), min(height, int(y + h) + 1)):
            for column in range(max(0, int(x)), min(width, int(x + w) + 1)):
                dx = abs(column + 0.5 - x - w / 2.0) - w / 2.0 + radius
                dy = abs(row + 0.5 - y - h / 2.0) - h / 2.0 + radius
                edge = (max(dx, 0) ** 2 + max(dy, 0) ** 2) ** 0.5 + min(max(dx, dy), 0) - radius
                part = min(1.0, max(0.0, 0.5 - edge))
                if part:
                    inner = min(1.0, max(0.0, 0.5 - edge - thick))
                    old = pixels[row][column]
                    pixels[row][column] = tuple(
                        int(round(old[i] * (1 - part) + (line[i] * (1 - inner) + fill[i] * inner) * part))
                        for i in range(3))
    import tkinter as tk
    image = tk.PhotoImage(master=root, width=width, height=height)
    image.put(' '.join('{%s}' % ' '.join('#%02x%02x%02x' % p for p in row) for row in pixels))
    return image


HAND = 'pointinghand' if MAC else 'hand2'


def set_style(root, ttk):
    """The ttk styles. Returns (px, fonts, images); px() scales a length to the display (Tk does that for fonts
    only); the images must be kept, Tk forgets them otherwise."""
    from tkinter import font as tkfont
    scale = max(1.0, root.winfo_fpixels('1i') / 96.0)
    small = root.winfo_screenheight() / scale / 690.0       # 690: the window with its title bar and the taskbar
    if small < 1:                                           # a small screen, or a large scaling: all of it a bit smaller
        scale *= small
        root.tk.call('tk', 'scaling', float(root.tk.call('tk', 'scaling')) * small)

    def px(n):
        return int(round(n * scale))

    base = tkfont.nametofont('TkDefaultFont')
    size = 13 if sys.platform == 'darwin' else 10        # macOS counts 72 points to the inch, the others 96
    family, have = base.actual('family'), set(tkfont.families(root))
    large = next((f for f in ('Segoe UI Variable Display', 'Segoe UI') if f in have), family)
    fixed = next((f for f in ('Consolas', 'Menlo', 'DejaVu Sans Mono') if f in have),
                 tkfont.nametofont('TkFixedFont').actual('family'))
    base.configure(size=size)
    fonts = {
        'base': base,
        'state': tkfont.Font(root, family=large, size=size + 18, weight='bold'),
        'title': tkfont.Font(root, family=large, size=size + 5, weight='bold'),
        'lead': tkfont.Font(root, family=family, size=size + 1),
        'step': tkfont.Font(root, family=family, size=size + 1, weight='bold'),
        'bold': tkfont.Font(root, family=family, size=size, weight='bold'),
        'small': tkfont.Font(root, family=family, size=size - 1),
        'log': tkfont.Font(root, family=fixed, size=size - 1),
    }
    c, images = UI, []
    style = ttk.Style(root)
    style.theme_use('clam')     # the one theme that takes colours on Windows, macOS and Linux
    style.configure('.', background=c['side'], foreground=c['text'], font=base, focuscolor=c['accent'])
    style.configure('Head.TLabel', font=fonts['title'])
    style.configure('Step.TLabel', font=fonts['step'])
    style.configure('Mute.TLabel', foreground=c['muted'], font=fonts['small'])
    style.configure('TSeparator', background=c['line'])

    def box(back, fill, line, radius=6, thick=1, wide=None):
        side = px(wide or 2 * radius + 12)
        images.append(picture(root, side, side, back, [(0, 0, side, side, px(radius), fill, line, px(thick))]))
        return images[-1]

    def skin(name, normal, *states, border=7):
        style.element_create(name, 'image', normal, *states, border=px(border), padding=0, sticky='nswe')

    # the steps: a plain row, and the tinted one of the step to do now
    skin('Now.row', box(c['side'], c['now'], None, 9))
    style.layout('Now.Row.TFrame', [('Now.row', {'sticky': 'nswe'})])
    style.configure('Now.TFrame', background=c['now'])
    style.configure('Now.TLabel', background=c['now'])
    style.configure('Now.Step.TLabel', background=c['now'])
    style.configure('Now.Mute.TLabel', background=c['now'], foreground=c['text'])
    style.configure('Failed.Now.Mute.TLabel', foreground=c['bad'])

    def button(name, back, fill, text, line, hover, pad, font, off_line):
        """back: the colour the button stands on, for its corners."""
        skin(name + '.skin', box(back, fill, line), ('disabled', box(back, back, off_line)),
             ('pressed', box(back, hover, line)), ('active', box(back, hover, line)),
             ('focus', box(back, fill, c['text'], thick=2)))
        style.layout(name, [(name + '.skin', {'sticky': 'nswe', 'children': [
            ('Button.padding', {'sticky': 'nswe', 'children': [('Button.label', {'sticky': 'nswe'})]})]})])
        style.configure(name, background=fill, foreground=text, padding=pad, font=font, anchor='center')
        style.map(name, background=[('disabled', back), ('pressed', hover), ('active', hover)],
                  foreground=[('disabled', c['off'])])

    pad, slim = (px(14), px(8)), (px(6), px(4))
    side, page, now = c['side'], c['page'], c['now']
    button('TButton', side, c['raised'], c['text'], None, c['hover'], pad, base, side)
    button('Accent.TButton', side, c['accent'], c['on_accent'], None, c['accent_hover'], pad, fonts['bold'], side)
    button('Now.Accent.TButton', now, c['accent'], c['on_accent'], None, c['accent_hover'], pad, fonts['bold'], now)
    button('Quiet.TButton', side, side, c['soft'], None, c['raised'], slim, base, side)
    button('Danger.TButton', side, side, c['muted'], None, c['raised'], slim, base, side)
    button('Page.TButton', page, c['raised'], c['text'], None, c['hover'], pad, base, page)
    button('Foot.TButton', page, page, c['soft'], c['line'], c['raised'], (px(14), px(7)), base, c['raised'])       # there, but quiet
    button('Card.Foot.TButton', side, side, c['soft'], c['line'], c['raised'], (px(14), px(7)), base, c['raised'])

    def hand(event):
        event.widget.configure(cursor='arrow' if event.widget.instate(['disabled']) else HAND)
    for kind in ('TButton', 'TCheckbutton', 'TRadiobutton', 'TCombobox'):
        root.bind_class(kind, '<Enter>', hand, add='+')
    button('Page.Accent.TButton', page, c['accent'], c['on_accent'], None, c['accent_hover'], pad, fonts['bold'], page)
    button('Here.Quiet.TButton', side, side, c['text'], None, c['raised'], slim, fonts['bold'], side)
    # the pages for the stick: large buttons, a panel, and a panel to choose
    wide = (px(24), px(12))
    for name, back in (('Big.TButton', page), ('Card.Big.TButton', side)):
        button(name, back, c['raised'], c['text'], None, c['hover'], (px(20), px(12)), fonts['step'], back)
    for name, back in (('Big.Accent.TButton', page), ('Card.Big.Accent.TButton', side)):
        button(name, back, c['accent'], c['on_accent'], None, c['accent_hover'], wide, fonts['step'], c['line'])
    button('Card.Accent.TButton', side, c['accent'], c['on_accent'], None, c['accent_hover'], (px(16), px(9)), fonts['bold'], side)
    button('Card.TButton', side, c['raised'], c['text'], None, c['hover'], (px(16), px(9)), base, side)
    card = lambda line, thick=1: box(page, side, line, 12, thick, 40)
    skin('Card.box', card(side), border=14)
    style.layout('Card.TFrame', [('Card.box', {'sticky': 'nswe'})])
    skin('Pick.box', card(c['line']), ('focus', card(c['text'], 2)), ('selected', card(c['lit'], 2)),
         ('active', card(c['muted'])), border=14)
    style.layout('Pick.TFrame', [('Pick.box', {'sticky': 'nswe'})])
    for name, back in (('TEntry', side), ('Now.TEntry', now), ('Page.TEntry', page)):
        skin(name + '.skin', box(back, c['field'], c['line']), ('focus', box(back, c['field'], c['lit'], thick=2)))
        style.layout(name, [(name + '.skin', {'sticky': 'nswe', 'children': [
            ('Entry.padding', {'sticky': 'nswe', 'children': [('Entry.textarea', {'sticky': 'nswe'})]})]})])
        style.configure(name, padding=(px(9), px(6)), insertcolor=c['text'], foreground=c['text'],
                        selectbackground=c['accent'], selectforeground=c['on_accent'])
    # the round and the square boxes to choose with: drawn here, ttk's own do not grow with the display
    def tick_box(back, round_one, on, fill, line, inner):
        size = px(18)
        boxes = [(0, 0, size, size, size / 2.0 if round_one else px(4), fill, line, max(1, px(1.5)))]
        if on and round_one:
            dot = px(8) + (size - px(8)) % 2            # in the very middle
            boxes.append(((size - dot) / 2.0, (size - dot) / 2.0, dot, dot, dot / 2.0, inner, None, 0))
        elif on:                                        # a tick: small dots along its two lines
            wide, corners = size * 0.13, [(0.26, 0.52), (0.43, 0.69), (0.75, 0.33)]
            for (x1, y1), (x2, y2) in zip(corners, corners[1:]):
                for i in range(size + 1):
                    x, y = x1 + (x2 - x1) * i / size, y1 + (y2 - y1) * i / size
                    boxes.append((x * size - wide / 2, y * size - wide / 2, wide, wide, wide / 2, inner, None, 0))
        images.append(picture(root, size + px(9), size, back, boxes))       # with the gap to the words
        return images[-1]

    for kind in ('Radiobutton', 'Checkbutton'):
        for prefix, back in (('', side), ('Page.', page)):
            name, one = prefix + 'T' + kind, kind == 'Radiobutton'
            style.element_create(name + '.box', 'image', tick_box(back, one, False, c['field'], c['muted'], None),
                                 ('disabled', 'selected', tick_box(back, one, True, c['line'], None, c['muted'])),
                                 ('disabled', tick_box(back, one, False, back, c['line'], None)),
                                 ('selected', tick_box(back, one, True, c['accent'], None, c['on_accent'])),
                                 ('active', tick_box(back, one, False, c['raised'], c['text'], None)), sticky='')
            style.layout(name, [(kind + '.padding', {'sticky': 'nswe', 'children': [
                (name + '.box', {'side': 'left', 'sticky': ''}),
                (kind + '.focus', {'side': 'left', 'sticky': 'w', 'children': [(kind + '.label', {'sticky': 'nswe'})]})]})])
            style.configure(name, background=back, foreground=c['text'], padding=(0, px(3)), font=base, focuscolor=back)
            style.map(name, background=[('active', back)], foreground=[('disabled', c['off'])], focuscolor=[('focus', c['muted'])])
    for name, back in (('Page.Vertical.TScrollbar', page), ('Vertical.TScrollbar', side)):
        thumb = c['line']
        style.layout(name, [('Vertical.Scrollbar.trough', {'sticky': 'ns', 'children': [
            ('Vertical.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})]})])
        style.configure(name, background=thumb, troughcolor=back, bordercolor=back, lightcolor=thumb,
                        darkcolor=thumb, gripcount=0, width=px(10))
        fills = [('disabled', back), ('active', c['off'])]      # nothing to scroll: no thumb
        style.map(name, background=fills, lightcolor=fills, darkcolor=fills)
    # the choice of a version, and its list (no ttk widget)
    style.configure('TCombobox', padding=(px(9), px(5)), arrowsize=px(14), relief='flat')
    for option in ('fieldbackground', 'background', 'bordercolor', 'lightcolor', 'darkcolor'):
        style.map('TCombobox', **{option: [('disabled', side), ('active', c['hover']), ('', c['raised'])]})
    style.map('TCombobox', foreground=[('disabled', c['off']), ('', c['text'])],
              arrowcolor=[('disabled', c['off']), ('', c['soft'])], selectbackground=[('', c['raised'])],
              selectforeground=[('', c['text'])], bordercolor=[('focus', c['text']), ('', c['raised'])])
    for option, value in (('background', c['raised']), ('foreground', c['text']), ('selectBackground', c['accent']),
                          ('selectForeground', c['on_accent']), ('font', base), ('borderWidth', 0),
                          ('highlightThickness', 0)):
        root.option_add('*TCombobox*Listbox.' + option, value)
    return px, fonts, images


def dark_title(window):
    """The title bar in dark too (Windows 10 20H1 and later, macOS 10.14 and later; others keep theirs)."""
    if MAC:
        try:
            window.update_idletasks()
            window.tk.call('tk::unsupported::MacWindowStyle', 'appearance', window._w, 'darkaqua')
        except Exception:
            pass
    if sys.platform == 'win32':
        try:
            import ctypes
            window.update_idletasks()
            on = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.windll.user32.GetParent(window.winfo_id()), 20,
                                                       ctypes.byref(on), ctypes.sizeof(on))
        except Exception:
            pass


def app_icon(root):
    """Windows: the app's own icon, from easy.ico next to this file."""
    if sys.platform == 'win32':
        try:
            root.iconbitmap(default=str(Path(__file__).with_name('easy.ico')))
        except Exception:
            pass


def own_button():
    """Windows: a taskbar button of its own, with the name and the icon of the app, not one together with other Python programs.
    The shortcuts of the installed app have the same id (build_msi.py). Before the first window."""
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


def free_screen(window):
    """Windows: (left, top, right, bottom) of its screen without the taskbar, and how much wider and higher the frame makes it."""
    if sys.platform == 'win32':
        try:
            import ctypes
            from ctypes import wintypes

            class Screen(ctypes.Structure):
                _fields_ = [('size', wintypes.DWORD), ('all', wintypes.RECT), ('free', wintypes.RECT), ('flags', wintypes.DWORD)]
            user, screen = ctypes.WinDLL('user32'), Screen(ctypes.sizeof(Screen))
            user.GetParent.restype = user.MonitorFromWindow.restype = wintypes.HANDLE
            user.GetParent.argtypes, user.MonitorFromWindow.argtypes = [wintypes.HANDLE], [wintypes.HANDLE, wintypes.DWORD]
            user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Screen)]
            if user.GetMonitorInfoW(user.MonitorFromWindow(user.GetParent(window.winfo_id()), 2), ctypes.byref(screen)):
                edge = 2 * (user.GetSystemMetrics(32) + user.GetSystemMetrics(92))
                return (screen.free.left, screen.free.top, screen.free.right, screen.free.bottom), edge, edge + user.GetSystemMetrics(4)
        except Exception:
            pass
    return None


def in_front(root):
    """Once over the other windows: opened by the installer, it would come up behind the browser."""
    root.attributes('-topmost', True)
    root.after(400, lambda: root.attributes('-topmost', False))
    root.focus_force()


def call_back(window):
    """Windows: the taskbar button flashes until the window is looked at, unless it is in front already."""
    if sys.platform == 'win32':
        try:
            import ctypes
            from ctypes import wintypes

            class Flash(ctypes.Structure):
                _fields_ = [('size', wintypes.UINT), ('window', wintypes.HWND), ('how', wintypes.DWORD),
                            ('count', wintypes.UINT), ('pause', wintypes.DWORD)]
            user = ctypes.windll.user32
            user.GetParent.restype = user.GetForegroundWindow.restype = wintypes.HWND
            user.GetParent.argtypes = [wintypes.HWND]
            top, front = user.GetParent(window.winfo_id()), user.GetForegroundWindow()
            ours = wintypes.DWORD()
            user.GetWindowThreadProcessId(wintypes.HWND(front), ctypes.byref(ours))
            if ours.value != os.getpid():       # in front: this window, or a pop-up of it
                user.FlashWindowEx(ctypes.byref(Flash(ctypes.sizeof(Flash), top, 3 | 12, 0, 0)))
        except Exception:
            pass


# What stands out in the large message: for people who only glance at it.
BOLD = re.compile('|'.join((
    'iDrive is still starting', 'SSH was never unlocked', 'wait a minute', 'ENET cable in', 'Ignition on',
    '(?:leave the )?ignition on', r'Next: [^\n]+', r'ts&SK412', 'FAT32', 'It ends with an error', '[Ll]eave the stick in',
    'can brick the unit', 'Eject (?:it first|the stick)', r'HU Tool(?: \([^)\n]+\))?', 'Settings > Software update > Update software',
    'Wait a few minutes', 'wait 30-40 minutes', 'Take the stick out', 'That is normal', 'Wait 60 seconds', 'Park outside, engine running', 'First install', 'CarPlay was in the car before', 'box at the bottom is green', 'Serial port', 'FeatureInstaller',
    'OBD / ENET cable', 'get a newer Easy AACP first', 'The stick is ready', 'Only one version is on the car',
    'VPN off', 'REMOTE_HMI', 'do not lock the car', 'Leave the cable in', 'type its password',
    'hold BACK', 'Hold the power button', 'Now restart iDrive', 'Restart iDrive', 'needs internet', 'No internet',
    'wrong user or password', 'Your car still runs', 'No version on your car was changed', 'Nothing was changed on your car',
    'This try changed nothing on your car', 'will not start', 'still trying', 'longer than usual', 'install is complete', r'\b20\d\d\.\d+\.\d+[\w.+-]*\w', r'"[^"\n]+"')))


class Message:
    """The text under the large line: read only, as high as it needs, with the words of BOLD in bold."""

    def __init__(self, parent, tk, fonts):
        self.text, self.more = '', 0            # more: lines of height for the space between its paragraphs
        self.box = tk.Text(parent, height=5, width=20, wrap='word', state='disabled', font=fonts['lead'], relief='flat',
                           borderwidth=0, highlightthickness=0, padx=0, pady=0, background=UI['page'], takefocus=0,
                           foreground=UI['soft'], selectbackground=UI['accent'], selectforeground=UI['on_accent'],
                           cursor='arrow')
        self.box.tag_configure('bold', font=fonts['step'], foreground=UI['text'])
        self.box.bind('<Configure>', lambda event: self.fit())

    def configure(self, text):
        self.text = text
        self.box.configure(state='normal')
        self.box.delete('1.0', 'end')
        end = 0
        for found in BOLD.finditer(text):
            self.box.insert('end', text[end:found.start()], '', found.group(), 'bold')
            end = found.end()
        self.box.insert('end', text[end:])
        self.box.configure(state='disabled')
        self.fit()

    def fit(self):
        lines = self.box.tk.call(self.box, 'count', '-displaylines', '1.0', 'end')
        lines = int(lines[0] if isinstance(lines, tuple) else lines or 1) + self.more
        if int(self.box.cget('height')) != max(5, lines):
            self.box.configure(height=max(5, lines))


def next_picture(moving, job):
    """The next picture of something that moves: 60 a second, fewer when this computer comes late with them. Else a slow one does
    nothing but draw, and the rest of the window waits."""
    now = time.monotonic()
    late = now - getattr(moving, 'due', now)
    wait = 0.016 + min(0.15, max(0.0, 2 * late - 0.02)) if late < 1 else 0.016        # more than a second: it stood still before
    moving.due = now + wait
    return moving.canvas.after(int(wait * 1000), job)


class Bar:
    """How far it is: a line that fills up to part (0 to 1), or, when nobody can tell (start), a piece that runs along it."""
    ROUND = 1.6                             # seconds for one run

    def __init__(self, parent, tk, px):
        self.high, self.part, self.shown, self.next, self.since = max(4, px(6)), None, 0.0, None, 0.0
        self.canvas = tk.Canvas(parent, background=UI['page'], highlightthickness=0, height=self.high, width=px(100))
        high, self.images = self.high, {}
        for name, back, fill in (('track', UI['page'], UI['raised']), ('edge', UI['page'], UI['lit']), ('in', UI['raised'], UI['lit'])):
            self.images[name] = picture(parent, high, high, back, [(0, 0, high, high, high / 2.0, fill, None, 0)])
        self.track = [self.canvas.create_image(0, 0, anchor='nw', image=self.images['track']) for _ in 'ab']
        self.track.append(self.canvas.create_rectangle(0, 0, 0, 0, width=0, fill=UI['raised']))
        self.fill = [self.canvas.create_image(0, 0, anchor='nw', image=self.images['in']) for _ in 'ab']
        self.fill.append(self.canvas.create_rectangle(0, 0, 0, 0, width=0, fill=UI['lit']))
        self.canvas.bind('<Configure>', lambda event: self.draw())
        self.canvas.bind('<Destroy>', lambda event: self.stop())

    def start(self):
        self.stop()
        self.part, self.shown, self.since = None, 0.0, time.monotonic()
        self.run()

    def set(self, part):
        if self.part is None:
            self.shown = 0.0
        self.part = min(1.0, max(0.0, part))
        if self.next is None:
            self.run()

    def stop(self):
        if self.next is not None:
            self.canvas.after_cancel(self.next)
            self.next = None

    def run(self):
        if self.part is not None:
            self.shown += (self.part - self.shown) * 0.2        # glides there, the pieces of a download come in jumps
        self.draw()
        self.next = next_picture(self, self.run)

    def ends(self):
        """Where the lit part begins and ends, 0 to 1."""
        if self.part is not None:
            return 0.0, self.shown
        at = (time.monotonic() - self.since) / self.ROUND % 1.0
        smooth = lambda x: x * x * (3 - 2 * x)
        return smooth(max(0.0, (at - 0.3) / 0.7)), smooth(min(1.0, at / 0.7))

    def draw(self):
        wide, high = self.canvas.winfo_width(), self.high

        def place(items, left, right):
            self.canvas.coords(items[0], left, 0)
            self.canvas.coords(items[1], right - high, 0)
            self.canvas.coords(items[2], left + high // 2, 0, max(left + high // 2, right - high + high // 2), high)
        place(self.track, 0, wide)
        begin, end = self.ends()
        left = int(round(begin * (wide - high)))
        right = max(left + high, int(round(end * wide)))
        for item, edge in ((self.fill[0], left == 0), (self.fill[1], right >= wide)):
            self.canvas.itemconfigure(item, image=self.images['edge' if edge else 'in'])
        place(self.fill, left, min(wide, right))


class Link:
    """The picture on the screen: this laptop, the cable and the head unit, as the app last saw them."""

    def __init__(self, parent, tk, px, fonts):
        self.px, self.fonts, self.next, self.dots, self.way = px, fonts, None, [], (0, 0, 0)
        self.version = self.car = self.car_version = ''
        self.state, self.running, self.moving = 'off', False, False
        self.canvas = tk.Canvas(parent, background=UI['page'], highlightthickness=0, height=px(150), width=px(300))
        self.canvas.bind('<Configure>', lambda event: self.draw())
        line, dark, thick = UI['muted'], UI['glass'], px(2)

        def draw(width, height, boxes):
            return picture(parent, px(width), px(height), UI['page'],
                           [tuple(px(v) for v in b[:5]) + (b[5], b[6], thick) for b in boxes])

        def tiles(on):
            return [(20 + 38 * (i % 4), 17 + 32 * (i // 4), 24, 24, 6, TILES[i] if on else UI['unlit'], None)
                    for i in range(8)]

        package = [(47, 24, 26, 26, 6, UI['lit'], None)]
        laptop = [(10, 2, 100, 70, 7, dark, line), (0, 76, 120, 8, 4, line, None)]
        unit = [(0, 2, 178, 82, 9, dark, line)]
        self.images = {('laptop', False): draw(120, 86, laptop), ('laptop', True): draw(120, 86, laptop + package),
                       ('unit', False): draw(178, 86, unit + tiles(False)),
                       ('unit', True): draw(178, 86, unit + tiles(True))}
        # what goes over the cable: small at both ends, so that nothing pops up or vanishes
        self.beads = [picture(parent, size, size, UI['page'], [(0, 0, size, size, size / 2.0, UI['lit'], None, 0)])
                      for size in range(px(3), px(9) + 1)]
        self.canvas.bind('<Destroy>', lambda event: self.halt())

    def show(self, **now):
        """version: downloaded here; state: 'off', 'on', 'lost'; car, car_version: the lines under the head unit;
        running: that version runs; moving: something is going over the cable."""
        vars(self).update(now)
        self.draw()

    def draw(self):
        canvas, px = self.canvas, self.px
        width, height = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete('all')
        self.dots = []
        if width < px(330) or height < px(130):
            return
        margin = max(0, (width - px(520)) // 2)
        left, right, top = margin, width - margin, max(0, (height - px(134)) // 2)
        middle = top + px(43)
        canvas.create_image(left, top, anchor='nw', image=self.images['laptop', bool(self.version)])
        canvas.create_image(right, top, anchor='ne', image=self.images['unit', self.running])
        start, end = left + px(122), right - px(180)
        colour = {'on': UI['ok'], 'lost': UI['bad']}.get(self.state, UI['line'])
        if self.state == 'on' or self.moving:
            canvas.create_line(start, middle, end, middle, fill=UI['line'] if self.moving else colour, width=px(3))
        else:                       # not connected: a gap in the cable
            gap = px(9)
            centre = (start + end) // 2
            for a, b, plug in ((start, centre - gap, centre - gap), (centre + gap, end, centre + gap)):
                canvas.create_line(a, middle, b, middle, fill=colour, width=px(3))
                canvas.create_line(plug, middle - px(7), plug, middle + px(7), fill=colour, width=px(3))
        if self.moving:
            self.way = start + px(5), end - px(5), middle
            self.dots = [canvas.create_image(start, middle, image=self.beads[0]) for _ in range(4)]
            self.move()
        for x, name, below in ((left + px(60), 'This laptop', self.version or 'Nothing downloaded'),
                               (right - px(89), 'Your BMW', self.car_version or self.car)):
            canvas.create_text(x, top + px(98), text=name, fill=UI['text'], font=self.fonts['bold'], anchor='n')
            canvas.create_text(x, top + px(116), text=below, fill=UI['muted'], font=self.fonts['small'], anchor='n')

    def move(self):
        """The dots, a little further, as long as something is going over the cable."""
        self.halt()
        if not (self.moving and self.dots):
            return
        start, end, middle = self.way
        for i, dot in enumerate(self.dots):
            part = (time.monotonic() / 2.4 + i / len(self.dots)) % 1.0
            size = min(1.0, 6 * part, 6 * (1 - part))
            self.canvas.itemconfigure(dot, image=self.beads[int(round(size * (len(self.beads) - 1)))])
            self.canvas.coords(dot, start + (end - start) * part, middle)
        self.next = next_picture(self, self.move)

    def halt(self):
        if self.next is not None:
            self.canvas.after_cancel(self.next)
            self.next = None


# --------------------------------------------------------------------------------------------------------------------
# the window
class Unlock:
    """The window that opens SSH on a stock NBT, one page at a time. Nothing is locked: every page can be opened from the
    marks at the top. The work is nbt_ssh_unlock's; the unlock file is the user's own, this app never makes it."""
    PAGES = [
        ('File', 'Get your unlock file',
         'A small file named UPDxxxxx.bin. This app does not make it.\n'
         '- Free: make it with HU Tool (Patching > NBT-SSH > Generate).\n'
         '- Only use a file you trust. A wrong one can brick the unit, and this app cannot tell if it is the right one '
         'for your car.'),
        ('Stick', 'Put it on a USB stick',
         'Use an empty stick, formatted as FAT32. This app copies the file, names it right and checks the copy.\n'
         '- Eject the stick before you pull it out: a half-written file can brick the unit.'),
        ('Update', 'Run it in the car',
         '- Ignition on, stick in.\n'
         '- iDrive: Settings > Software update > Update software.\n'
         '- It ends with an error. That is normal, it does not mean it failed.'),
        ('Restart', 'Restart iDrive',
         'Leave the stick in, connect the ENET cable, then restart. A few minutes after that SSH should be open.'),
        ('Keep', 'Keep SSH open',
         'One last thing: without this, SSH can close again when the stick comes out.'),
    ]
    OTHER = ('This window uses the USB stick way. Others, not in this app:\n'
             '- Serial port: free, but you have to open the unit.\n'
             '- FeatureInstaller: paid.\n'
             '- OBD / ENET cable: experimental. Better wait until valinet supports it.')

    def __init__(self, app):
        self.app, self.page, self.busy = app, 0, False
        self.source = self.stick = self.written = self.found = self.over = None
        self.seen = self.restarted = False      # past the update in the car; the restart was sent
        tk, ttk, px, fonts = app.tk, app.ttk, app.px, app.fonts
        self.window = app.popup('Unlock SSH (first time)')
        self.window.columnconfigure(0, weight=1)

        # --- the marks of the pages
        top = ttk.Frame(self.window, padding=(px(18), px(12)))
        top.grid(row=0, column=0, sticky='ew')
        self.marks = []
        for i, (name, _, _) in enumerate(self.PAGES):
            top.columnconfigure(i, weight=1)
            cell = ttk.Frame(top)
            cell.grid(row=0, column=i)
            mark = ttk.Label(cell, compound='center', font=fonts['bold'])
            mark.pack(side='left', padx=(0, px(2)))
            mark.bind('<Button-1>', lambda event, i=i: self.busy or self.show(i))
            button = ttk.Button(cell, text=name, width=0, style='Quiet.TButton', command=lambda i=i: self.show(i))
            button.pack(side='left')
            self.marks.append((mark, button))

        # --- the page
        page = tk.Frame(self.window, background=UI['page'], padx=px(32), pady=px(20))
        page.grid(row=1, column=0, sticky='nsew')
        page.columnconfigure(0, weight=1, minsize=px(580))
        page.rowconfigure(2, minsize=px(118))
        page.rowconfigure(3, minsize=px(92))
        page.rowconfigure(4, minsize=px(16))

        def text(parent, font, colour, **more):
            return tk.Label(parent, background=UI['page'], foreground=UI[colour], font=fonts[font], anchor='w',
                            justify='left', padx=0, **more)
        self.where = text(page, 'bold', 'soft')
        self.where.grid(row=0, column=0, sticky='w')
        self.title = text(page, 'state', 'text')
        self.title.grid(row=1, column=0, sticky='w', pady=(px(2), px(2)))
        self.message = Message(page, tk, fonts)
        self.message.box.grid(row=2, column=0, sticky='new')
        fields = tk.Frame(page, background=UI['page'])
        fields.grid(row=3, column=0, sticky='new')
        fields.columnconfigure(1, weight=1)
        self.digits, self.lines = tk.StringVar(), {}
        for row, (key, name) in enumerate((('file', 'Unlock file'), ('stick', 'USB stick'),
                                           ('vin', 'Last 5 of the VIN (optional)'), ('password', 'Head unit password'))):
            label = text(fields, 'base', 'soft', text=name)
            label.grid(row=row, column=0, sticky='w', padx=(0, px(14)), pady=px(3))
            if key in ('file', 'stick'):
                value = text(fields, 'bold', 'text')
            else:
                value = ttk.Entry(fields, font=fonts['base'], width=24, style='Page.TEntry',
                                  textvariable=self.digits if key == 'vin' else app.password,
                                  show='' if key == 'vin' else '\u2022')
                value.bind('<Return>', lambda event: self.primary.invoke())
            value.grid(row=row, column=1, sticky='w', pady=px(3))
            self.lines[key] = (label, value)
        self.hint = text(fields, 'small', 'muted', text='Often it is ts&SK412. It is never saved.')
        self.hint.grid(row=4, column=1, sticky='w')
        self.bar = Bar(page, tk, px)
        self.bar.canvas.grid(row=4, column=0, sticky='ew')
        self.bar.canvas.grid_remove()
        foot = tk.Frame(page, background=UI['page'])
        foot.grid(row=5, column=0, sticky='ew', pady=(px(8), 0))
        self.back = ttk.Button(foot, text='Back', style='Page.TButton', command=lambda: self.show(self.page - 1))
        self.primary = ttk.Button(foot, style='Page.Accent.TButton')
        self.primary.pack(side='right')
        self.second = ttk.Button(foot, style='Page.TButton')
        self.skip = ttk.Button(foot, text='Skip', style='Page.TButton', command=lambda: self.show(self.page + 1))
        self.show(0)
        app.place(self.window)
        self.look()

    def alive(self):
        return bool(self.window.winfo_exists())

    def show(self, page, message=None, title=None, colour='text'):
        """This page; with another title and message when something happened on it."""
        self.page, self.over = page, None
        self.seen = self.seen or page > 2
        self.where.configure(text='Unlock SSH, %d of %d' % (page + 1, len(self.PAGES)))
        self.title.configure(text=title or self.PAGES[page][1], foreground=UI[colour])
        self.message.configure(text=message or self.PAGES[page][2])
        self.refresh()
        if page == 4 and not self.busy:
            self.lines['password'][1].focus_set()

    def finish(self, title, message):
        """Nothing left to do here."""
        self.show(4, message, title, 'ok')
        self.over = True
        self.where.configure(text='Unlock SSH')
        self.refresh()

    def refresh(self):
        app, page = self.app, self.page
        done = [self.over or self.source, self.over or self.written, self.over or self.seen, self.over or self.found,
                self.over]
        for i, (mark, button) in enumerate(self.marks):
            state = 'done' if done[i] else 'now' if i == page else 'later'
            mark.configure(image=app.marks[state, False], text='\u2713' if done[i] else str(i + 1), foreground=UI[
                {'done': 'on_ok', 'now': 'on_accent', 'later': 'muted'}[state]])
            button.configure(style='Here.Quiet.TButton' if i == page and not self.over else 'Quiet.TButton')
        shown = () if self.over else {0: ('file',) if self.source else (), 1: ('file', 'stick', 'vin'),
                                      4: ('password',)}.get(page, ())
        for key, widgets in self.lines.items():
            for widget in widgets:
                widget.grid() if key in shown else widget.grid_remove()
        self.hint.grid() if 'password' in shown else self.hint.grid_remove()
        self.lines['file'][1].configure(text=self.short(os.path.basename(self.source or '') or 'not chosen yet'))
        self.lines['stick'][1].configure(text=self.short(self.stick or 'not chosen yet'))

        # one filled button: what to do now. Next to it what else there is.
        second = None
        if self.over:
            first = ('Close', self.window.destroy) if app.car else ('Connect to my car', self.connect)
        elif page == 0:
            first = ('Next', lambda: self.show(1)) if self.source else ('Choose the file...', self.choose_file)
            second = ('Other file...', self.choose_file) if self.source else (
                'Other ways', lambda: self.show(0, self.OTHER, 'Other ways to unlock'))
        elif page == 1:
            first = ('Write the stick', self.write) if self.stick else ('Choose the stick...', self.choose_stick)
            second = ('Other stick...', self.choose_stick) if self.stick else None
        elif page == 2:
            first = ('I saw the error', lambda: self.show(3))
        elif page == 3:
            first, second = ('Restart iDrive', self.restart), ('Find SSH', self.find)
            if self.restarted:
                first, second = second, ('Restart again', self.restart)
        else:
            first = ('Keep SSH open', self.keep)
            second = ('Connect to my car', self.connect) if self.found and not app.car else None
        self.primary.configure(text=first[0], command=first[1])
        for button, on in ((self.second, second), (self.skip, page in (0, 1, 3) and not self.over
                                                   and first[0] != 'Next'), (self.back, page and not self.over)):
            button.pack_forget()
            if on:
                button.pack(side='left' if button is self.back else 'right', padx=(0, self.app.px(8)))
        if second:
            self.second.configure(text=second[0], command=second[1])
        for button in [b for _, b in self.marks] + [self.primary, self.second, self.skip, self.back]:
            button.configure(state='disabled' if self.busy else 'normal')

    @staticmethod
    def short(text):
        return text if len(text) <= 46 else '...' + text[-43:]

    def run(self, title, message, job, done, failed):
        """job() in the background; failed: the large line when it went wrong. The window can be closed meanwhile."""
        if self.app.busy:
            self.message.configure(text='The other window is still working. Wait until it is done, then try again.')
            return
        self.busy = True
        self.show(self.page, message, title)
        self.bar.canvas.grid()
        self.bar.start()

        def ended(show):
            def end(result):
                self.busy = False
                if self.alive():
                    self.bar.stop()
                    self.bar.canvas.grid_remove()
                    show(result)
            return end
        self.app.background(job, ended(done), ended(
            failed if callable(failed) else lambda error: self.show(self.page, error, failed, 'bad')))

    def look(self):
        """Some cars are open already: then say so, unless the user has started. Not a job: nothing waits for it."""
        app = self.app
        host = (app.hosts or [engine.DEFAULT_HOST])[0]
        if app.car:
            self.finish('Already unlocked', 'You are connected to your car. There is nothing to unlock.')
            return

        def tell(port):
            if not port or not self.alive() or self.busy or self.page or self.source:
                return
            if port == unlock.UNLOCK_PORT:
                self.found = (host, port)
                self.show(4, 'Your car already lets this app in, on port %d. Only this is left: without it, SSH can close '
                             'again when the stick comes out.' % port)
            else:
                self.finish('Already unlocked', 'Your car already answers. You do not need to unlock it.\n'
                                                'Next: connect, then install.')
        threading.Thread(target=lambda: app.events.put(lambda port=unlock.ssh_port(host, app.ports): tell(port)),
                         daemon=True).start()

    # --- the pages' actions
    def choose_file(self):
        path = self.app.files.askopenfilename(parent=self.window, title='Your UPDxxxxx.bin from HU Tool',
                                              filetypes=[('NBT unlock file', '*.bin'), ('All files', '*.*')])
        if path and self.alive():
            self.source, self.written = path, None
            self.show(0)

    def choose_stick(self):
        path = self.app.files.askdirectory(parent=self.window, message=PICK_STICK) if MAC else \
            self.app.files.askdirectory(parent=self.window, title='The USB stick (its drive)')
        if path and self.alive():
            self.stick, self.written = path, None
            self.show(1)

    def write(self):
        if not self.source:
            self.show(0, 'Choose the unlock file first, then the stick.')
            return
        source, stick, digits = self.source, self.stick, self.digits.get()      # not in the thread: Tk

        def done(written):
            self.written = written
            self.show(2, 'The stick is ready (%s). Eject it first, then take it to the car.\n%s' % (
                os.path.basename(str(written)), self.PAGES[2][2]))
        self.run('Writing the stick', 'Copying the file and checking the copy.',
                 lambda: unlock.prepare_stick(source, stick, digits), done, 'Stick not ready')

    def restart(self):
        host = (self.app.hosts or [engine.DEFAULT_HOST])[0]

        def done(_):
            self.restarted = True
            self.show(3, '- Leave the stick in and the ignition on.\n- Wait a few minutes, until iDrive is back.\n'
                         '- Then click "Find SSH".', 'iDrive is restarting')
        self.run('Restarting iDrive', 'Sending the restart over the cable. Leave the stick in.',
                 lambda: engine.reboot(None, self.app.log, host=host), done, 'Restart not sent')

    def find(self):
        def done(found):
            self.found = found
            self.show(4, 'It worked, SSH is open (%s, port %d).\n%s' % (found + (self.PAGES[4][2],)))

        def failed(error):
            self.restarted = True
            self.show(3, '- Just restarted? Wait a few minutes, then "Find SSH" again.\n'
                         '- Still nothing? Leave the stick in and the ignition on, wait 30-40 minutes without touching '
                         'anything, then "Find SSH" again.' if 'never unlocked' in error else error, 'Not open yet'
                      if 'never unlocked' in error else 'Car not found', 'bad')
        self.run('Looking for SSH', 'Leave the stick in.',
                 lambda: find_car(self.app.log, self.app.hosts, self.app.ports), done, failed)

    def keep(self):
        app, password, found = self.app, self.app.password.get(), self.found
        if not password:
            self.show(4, 'Type the head unit password first.')
            return

        def job():
            host, port = found or find_car(lambda text: None, app.hosts, app.ports)
            nbt = engine.Nbt(host, port, 'root', password=password, log=app.log)
            try:
                return unlock.make_permanent(nbt, app.log)
            finally:
                nbt.close()
        self.run('Keeping SSH open', 'Storing the setting on the head unit. Leave the cable in.', job,
                 lambda _: self.finish('SSH stays open', 'The head unit confirmed that it is stored.\n- Take the stick out.\n'
                                                         '- Next: connect, then install.\n- Keep the stick until '
                                                         'you have connected once after a restart.'), 'Not stored')

    def connect(self):
        if self.app.busy:
            return
        self.window.destroy()
        self.app.do_connect()


def amount(size):
    return '%d MB' % (size // 10 ** 6) if size < 10 ** 9 else '%.0f GB' % (size / 1e9)


class Copying:
    """The picture of this laptop and the stick in it: while files go over (start), and how the stick comes out (out)."""
    ROUND, BEADS = 2.4, 5                   # seconds from one end to the other, and how many are on the way

    def __init__(self, parent, tk, px, out=False):
        self.px, self.out, self.next, self.since = px, out, None, time.monotonic()
        line, dark, thick = UI['muted'], UI['glass'], px(2)
        draw = lambda w, h, boxes: picture(parent, px(w), px(h), UI['page'], [
            tuple(px(v) for v in box[:5]) + (box[5], box[6], thick) for box in boxes])
        self.laptop = draw(190, 124, [(16, 2, 158, 104, 9, dark, line), (0, 112, 190, 10, 5, line, None),
                                      (79, 38, 32, 32, 7, UI['lit'], None)])
        # the plug of the stick is on its left: it goes into the side of the laptop
        self.stick = draw(118, 46, [(2, 10, 32, 26, 3, UI['page'], line), (28, 1, 88, 44, 9, UI['raised'], line),
                                    (60, 11, 24, 24, 6, UI['lit'], None)])
        self.sizes = [picture(parent, size, size, UI['page'], [(0, 0, size, size, size / 2.0, UI['lit'], None, 0)])
                      for size in range(px(3), px(9) + 1)]
        self.canvas = tk.Canvas(parent, background=UI['page'], highlightthickness=0, width=px(560), height=px(130))
        self.beads = [] if out else [self.canvas.create_image(0, px(56), image=self.sizes[0]) for _ in range(self.BEADS)]
        self.item = self.canvas.create_image(px(442), px(56), anchor='w', image=self.stick)
        self.canvas.create_image(0, px(3), anchor='nw', image=self.laptop)
        self.canvas.bind('<Destroy>', lambda event: self.stop())
        self.run()

    def run(self):
        gone = time.monotonic() - self.since
        if self.out:                        # in the laptop for a moment, then out of it, and again
            at = gone % 3.2
            part = min(1.0, max(0.0, (at - 0.7) / 0.9))
            self.canvas.coords(self.item, self.px(148 + 190 * part * part * (3 - 2 * part)), self.px(56))
        begin, end = self.px(196), self.px(430)
        for i, bead in enumerate(self.beads):
            at = (gone / self.ROUND + i / float(self.BEADS)) % 1.0
            self.canvas.coords(bead, begin + at * (end - begin), self.px(56))
            size = min(1.0, 4 * at, 4 * (1 - at))           # small at both ends, so that nothing pops up or vanishes
            self.canvas.itemconfigure(bead, image=self.sizes[int(round(size * (len(self.sizes) - 1)))])
        self.next = next_picture(self, self.run)

    def stop(self):
        if self.next is not None:
            self.canvas.after_cancel(self.next)
            self.next = None


WHY_FORMAT = ('The car needs FAT32 with a Master Boot Record, and this stick is set up in another way.' if MAC else
              'The car can only read a stick in the FAT32 format, and this one has another.')
WHY_WIPE = 'The app can use this stick as it is. You only need this if you want it empty.'
NOT_OUT = 'Eject it in %s first: another program is using it.' % ('the Finder' if MAC else 'Windows')


class UsbStick:
    """What people see first: which screen, make the stick, what to do in the car. It fills the main window; the steps for the
    cable are behind the small button at the bottom."""
    IN_CAR = [
        ('Start the engine', 'Park outside. Wait until iDrive is fully on.'),
        ('Plug the stick into the car', 'The USB port you use for your phone.'),
        ('Settings > Software update', 'Click "Update software". An error comes up. That is normal.'),
        ('Wait 60 seconds', 'Then take the stick out. "No software found" is normal too: close it.'),
    ]
    # iDrive has to start anew: the first time only sleep does that, later there is a button for it
    RESTART = {True: ('Lock the car and leave it', 'Engine off, key away, 10 to 30 minutes, until the Start/Stop light is off.'),
               False: ('Hold BACK, then press OPTION', 'Settings, then Reboot. It is under System or Advanced.')}
    # what is made: (what to know before, what to do in the car after the restart). Each one a few words, and a line about it
    WHAT = {
        'nbt': ([
            ('Is your car coded for it?', 'REMOTE_HMI has to be on, or nothing shows up. Many cars have it on already. A coding '
                                          'tool such as E-Sys can turn it on. Leave TERMINAL_UI as it is.'),
            ('Old CarPlay in the car?', 'Hold BACK, press OPTION, then Settings > About shows its version. Is it from before '
                                        '2026.12.24? This stick may do nothing. Click "Get help" first.'),
            ('At your own risk', 'This is a beta. A stick from this app has updated one car so far. A first install is not tried '
                                 'yet. If the screen does not start after it, we know of no sure repair.'),
        ], [
            ('Ignition on, wait 3 minutes', 'A red box counts down, then it turns green. Do not switch off before that. No box after '
                                            '3 minutes? Go on.'),
            ('Plug in your phone. Done!', 'Nothing opens? Hold BACK, press OPTION, Settings > Connections > Wired, tick your phone.'),
        ]),
        'nbt-off': ([
            ('Only want a newer version?', 'Then you do not need this. Install it over the old one.'),
            ('Which version is in the car?', 'This works from 2026.12.24 on. With an older one it does nothing.'),
            ('SSH unlocked with a HU Tool file?', 'This stick deletes that file from the car too. Port 31 can stay closed after '
                                                  'it.'),
        ], [('Done!', 'CarPlay and Android Auto are gone, with their settings.')]),
    }
    WORDS = {'nbt': ('Make your USB stick', 'Make the stick', 'Making your stick', 'Your stick is ready'),
             'nbt-off': ('Make a stick that removes CarPlay', 'Make the removal stick', 'Making the removal stick',
                         'Your removal stick is ready')}
    # key, name, which cars, works or not. The second one is shown, but nobody can choose it yet
    SCREENS = [('nbt', 'NBT', 'About 2012 to 2016'), ('cic', 'CIC', 'About 2009 to 2013')]
    # own link or not: name, line, and the button to the other one. The newest is what nearly everybody wants
    VERSIONS = {False: ('Newest version', 'Recommended', 'Use my own link'),
                True: ('My own link', 'Paste the GitHub page of the version you want.', 'Use the newest')}
    WIDE = 880

    def __init__(self, app):
        self.app, self.busy, self.at = app, False, None
        tk, ttk, px = app.tk, app.ttk, app.px
        self.kind, self.own, self.link = 'nbt', False, tk.StringVar(app.root)
        self.found, self.drive, self.by_hand, self.look, self.asked_app = [], None, None, None, False
        self.wrong = None                   # the stick that has to be formatted first
        self.can_wipe = None                # the stick that can be formatted: that one, or one that is ready
        self.fresh = None                   # the stick this app has just formatted: the page says so
        self.old = {}                       # sticks with the right format, but something in the way: drive -> in_the_way()
        self.frame = tk.Frame(app.root, background=UI['page'], padx=px(40), pady=px(18))
        self.frame.columnconfigure((0, 2), weight=1)
        self.frame.columnconfigure(1, minsize=px(self.WIDE))
        self.frame.rowconfigure(0, weight=1)
        self.body, dark, line = None, UI['glass'], UI['muted']
        draw = lambda w, h, back, boxes: picture(app.root, px(w), px(h), back, [
            tuple(px(v) for v in box[:5]) + (box[5], box[6], max(1, px(2))) for box in boxes])
        tiles = lambda on: [(20 + 40 * (i % 4), 19 + 35 * (i // 4), 26, 26, 6, TILES[i] if on else UI['unlit'], None)
                            for i in range(8)]
        self.images = {on: draw(186, 98, UI['side'], [(0, 1, 186, 96, 10, dark, line if on else UI['line'], None)] + tiles(on))
                       for on in (True, False)}
        self.images['stick'] = draw(46, 24, UI['side'], [(30, 5, 15, 14, 2, UI['side'], line), (0, 0, 34, 24, 5, UI['raised'], line)])
        self.images['number'] = draw(30, 30, UI['page'], [(0, 0, 30, 30, 15, UI['raised'], None)])
        foot = tk.Frame(self.frame, background=UI['page'])
        foot.grid(row=1, column=1, sticky='ew')
        self.foot = [ttk.Button(foot, text=text, style='Foot.TButton', command=command) for text, command in (
            ('Use an ENET cable instead', app.show_cable), ('Remove CarPlay from a car', lambda: self.make('nbt-off')),
            ('License and credits', app.show_license), ('Get help', app.get_help))]
        self.cable = self.foot[0]
        for i, part in enumerate(self.foot):
            part.pack(side='left' if i < 2 else 'right', padx=(0, px(10)) if i < 2 else (px(10), 0))
        self.frame.bind('<Destroy>', lambda event: self.halt())
        self.home()

    # --- the parts of a page
    def halt(self):
        """No looking for sticks any more."""
        if self.look:
            self.app.root.after_cancel(self.look)
            self.look = None

    def words(self, parent, text, font='lead', colour='soft', back='page', wide=None, gap=0, **more):
        label = self.app.tk.Label(parent, text=text, font=self.app.fonts[font], background=UI[back], foreground=UI[colour],
                                  anchor='w', justify='left', padx=0, pady=0, **more)
        if wide:
            label.configure(wraplength=self.app.px(wide))
        label.pack(fill='x', pady=(self.app.px(gap), 0))
        return label

    def page(self, at, title, line='', colour='text'):
        """An empty page with its large line, and one under it."""
        self.halt()
        if self.body:
            self.body.destroy()
        self.at = at
        self.body = self.app.tk.Frame(self.frame, background=UI['page'])
        self.body.grid(row=0, column=1, sticky='nsew')
        self.body.lower()                   # the Tab key goes through the page first, then to the small buttons below it
        self.title = self.words(self.body, title, 'state', colour)
        self.line = self.words(self.body, line, wide=self.WIDE, gap=2) if line else None
        return self.body

    def pickable(self, card, choose):
        """The whole panel is a button, for the mouse and for the keyboard."""
        parts, i = [card], 0
        while i < len(parts):
            parts += [p for p in parts[i].winfo_children()]
            i += 1
        for part in parts:
            if part.winfo_class() != 'TButton':
                part.configure(cursor=HAND)
                part.bind('<Button-1>', lambda event: choose())
        card.configure(takefocus=1)
        card.bind('<Enter>', lambda event: card.state(['active']))
        card.bind('<Leave>', lambda event: card.state(['!active']))
        card.bind('<FocusIn>', lambda event: card.state(['focus']))
        card.bind('<FocusOut>', lambda event: card.state(['!focus']))
        for key in ('<Return>', '<space>'):
            card.bind(key, lambda event: choose())

    # --- 1: which screen
    def home(self):
        app = self.app
        tk, ttk, px = app.tk, app.ttk, app.px
        body = self.page('home', 'CarPlay and Android Auto in your BMW')
        self.words(body, 'Which screen is in your car?', 'title', 'text', gap=24)
        self.words(body, 'It is free. You need a USB stick. No special cable.', gap=2)
        row = tk.Frame(body, background=UI['page'])
        row.pack(fill='x', pady=(px(22), 0))
        self.cards = {}
        for column, (kind, name, years) in enumerate(self.SCREENS):
            works = kind == 'nbt'
            row.columnconfigure(column, weight=1, uniform='cards')
            card = self.cards[kind] = ttk.Frame(row, style='Pick.TFrame' if works else 'Card.TFrame', padding=px(28))
            card.grid(row=0, column=column, sticky='nsew', padx=(px(8) if column else 0, 0 if column else px(8)))
            tk.Label(card, image=self.images[works], background=UI['side'], borderwidth=0).pack(side='left', anchor='n')
            text = tk.Frame(card, background=UI['side'])
            text.pack(side='left', fill='both', expand=True, padx=(px(22), 0))
            self.words(text, name, 'state', 'text' if works else 'off', 'side')
            self.words(text, years, 'lead', 'soft' if works else 'off', 'side')
            if works:
                self.start = ttk.Button(text, text='Start', style='Card.Big.Accent.TButton', command=self.make)
                self.start.pack(anchor='w', pady=(px(16), 0))
                self.pickable(card, self.make)
                card.configure(takefocus=0)             # its button is there for the keyboard
            else:
                self.words(text, 'Coming soon', 'step', 'off', 'side', gap=24)
        low = ttk.Frame(body, style='Card.TFrame', padding=(px(28), px(20)))
        low.pack(fill='x', pady=(px(16), 0))
        self.check = ttk.Button(low, text='Check your car', style='Card.Big.TButton', command=app.show_check)
        self.check.pack(side='right', padx=(px(20), 0))
        self.words(low, 'Not sure which one you have?', 'step', 'text', 'side')
        self.words(low, 'Look in the car: %s. An NBT shows a line that starts with NBT_. NBTevo_ is another screen: this app does not work with it.' % cars.WHERE, 'base', 'soft', 'side',
                   wide=600, gap=3)

    # --- 2: the stick
    def make(self, kind='nbt'):
        """Which version, which stick, and what to know before."""
        app = self.app
        tk, ttk, px = app.tk, app.ttk, app.px
        self.kind, self.by_hand = kind, None
        body = self.page('make', self.WORDS[kind][0])
        columns = tk.Frame(body, background=UI['page'])
        columns.pack(fill='both', expand=True, pady=(px(16), 0))
        left, right = (tk.Frame(columns, background=UI['page'], width=px(w)) for w in (540, 290))
        right.pack(side='right', fill='y')
        left.pack(side='left', fill='both', expand=True, padx=(0, px(50)))
        self.field = None
        if kind == 'nbt':
            self.words(left, 'Version', 'step', 'text')
            card = ttk.Frame(left, style='Card.TFrame', padding=(px(18), px(14)))
            card.pack(fill='x', pady=(px(8), 0))
            row = tk.Frame(card, background=UI['side'])
            row.pack(fill='x')
            self.other = ttk.Button(row, style='Card.Foot.TButton', command=lambda: self.pick(not self.own))
            self.other.pack(side='right', padx=(px(12), 0))
            words = tk.Frame(row, background=UI['side'])
            words.pack(side='left', fill='x', expand=True)
            self.version = [self.words(words, ' ', 'title', 'text', 'side'), self.words(words, ' ', 'base', 'soft', 'side', wide=330, gap=2)]
            self.under = tk.Frame(card, background=UI['side'])
            self.under.pack(fill='x')
        self.words(left, 'USB stick', 'step', 'text', gap=20 if kind == 'nbt' else 0)
        self.stick = ttk.Frame(left, style='Card.TFrame', padding=(px(18), px(14)))
        self.stick.pack(fill='x', pady=(px(8), 0))
        tk.Label(self.stick, image=self.images['stick'], background=UI['side'], borderwidth=0).pack(side='left', padx=(0, px(16)))
        self.choose = ttk.Button(self.stick, text='Change', style='Card.TButton', command=self.browse)
        self.choose.pack(side='right', padx=(px(12), 0))
        self.wipe = ttk.Button(self.stick, text='Format', style='Card.Foot.TButton', command=self.ask_format)
        words = tk.Frame(self.stick, background=UI['side'])
        words.pack(side='left', fill='x', expand=True)
        self.name = self.words(words, ' ', 'step', 'text', 'side')
        self.state = self.words(words, ' ', 'base', 'soft', 'side', wide=310, gap=2)
        row = tk.Frame(left, background=UI['page'])
        row.pack(fill='x', pady=(px(22), 0))
        self.main = ttk.Button(row, text=self.WORDS[kind][1], style='Big.Accent.TButton', command=self.write)
        self.main.pack(side='left')
        self.back = ttk.Button(row, text='Back', style='Big.TButton', command=self.home)
        self.back.pack(side='left', padx=(px(12), 0))
        self.words(right, 'Before you start', 'step', 'text')
        for i, (name, line) in enumerate(self.WHAT[kind][0]):
            self.words(right, name, 'base', 'text', gap=10 if not i else 14)
            self.words(right, line, 'base', 'muted', wide=290, gap=2)
        if kind == 'nbt':
            self.pick(self.own)
        self.newer = self.words(right, '', 'base', 'ok', wide=290, gap=14)
        self.newer.bind('<Button-1>', lambda event: app.app_out and app.browse(HOME + '/releases'))
        self.tell_app()
        self.watch()

    def tell_app(self):
        """A newer release of this app: asked for once, in the background, and shown when it is there."""
        app = self.app
        if app.app_out and self.at == 'make':
            self.newer.configure(text='There is a newer Easy AACP: %s. Click here to get it.' % app.app_out, cursor=HAND)
        if not self.asked_app:
            self.asked_app = True

            def ask():
                version = newer_app()

                def show():
                    app.app_out = version or app.app_out
                    self.tell_app()
                app.events.put(show)
            threading.Thread(target=ask, daemon=True).start()

    def pick(self, own):
        """The newest version, or a link: then there is a field for it."""
        app = self.app
        self.own = own
        for part, text in zip(self.version + [self.other], self.VERSIONS[own]):
            part.configure(text=text)
        self.version[1].configure(foreground=UI['soft' if own else 'ok'])
        for part in self.under.winfo_children():
            part.destroy()
        self.field = None
        if not own:
            app.tk.Frame(self.under, background=UI['side'], height=1).pack()       # else it keeps the height it had
            return
        row = app.tk.Frame(self.under, background=UI['side'])
        row.pack(fill='x', pady=(app.px(12), 0))
        app.ttk.Button(row, text='Paste', style='Card.TButton', command=self.paste).pack(side='right', padx=(app.px(12), 0))
        self.field = app.ttk.Entry(row, textvariable=self.link, font=app.fonts['base'])
        self.field.pack(side='left', fill='x', expand=True)
        self.field.focus_set()
        self.field.icursor('end')

    def paste(self):
        try:
            self.link.set(self.app.root.clipboard_get().strip()[:500])
        except self.app.tk.TclError:            # nothing copied, or a picture
            pass
        self.field.icursor('end')
        self.field.xview('end')

    def watch(self):
        """Looks which sticks are plugged in, again and again while the page is open. Not in the window's own thread: a slow
        card reader would stop it."""
        here = self.body

        def ask():
            try:
                found = sticks()
            except OSError:
                found = []
            old = {s[0]: in_the_way(s) for s in found if s[2] in ('FAT32', 'FAT')} if self.at == 'make' else {}

            def show():
                if self.body is here and self.at in ('make', 'out'):
                    self.old = old
                    self.look = self.app.root.after(1000, self.watch)
                    (self.show_sticks if self.at == 'make' else self.pulled)(found)
            self.app.events.put(show)
        threading.Thread(target=ask, daemon=True).start()

    def show_sticks(self, found):
        """The stick that will be used, and what is wrong with it."""
        if self.by_hand in [s[0] for s in self.found] and self.by_hand not in [s[0] for s in found]:
            self.by_hand = None                     # it was pulled out
        self.found, self.wrong, self.can_wipe = found, None, None
        good = [s for s in found if s[2] in ('FAT32', 'FAT')]
        one = next((s for s in found if s[0] == self.by_hand), None)
        if not one and len(found) == 1:
            one = found[0]
        elif not one and len(good) == 1:
            one = good[0]
        if one:
            root, name, kind, free, size = one[:5]
            old = self.old.get(root)
            ready = kind in ('FAT32', 'FAT') and not old
            fits = 0 < size <= FORMAT_LIMIT
            self.name.configure(text='%s (%s)' % (name or 'USB stick', short(root)))
            self.state.configure(foreground=UI['ok' if ready else 'bad'], text=(
                'Formatted and ready' if ready and root == self.fresh else 'Ready to use, %s free' % amount(free) if ready else
                (old[0] + (' It has to be formatted.' if fits else ' Take an empty one.')) if old else
                'The car cannot read it yet. It has to be formatted.' if fits else 'Too large. Take a stick of 32 GB or less.'))
            self.wrong = None if ready or not fits else one
            self.can_wipe = one if fits else None
        elif found:
            ready = False
            self.name.configure(text='%d USB sticks are plugged in' % len(found))
            self.state.configure(text='Choose the one you want to use.', foreground=UI['bad'])
        elif self.by_hand:
            ready = True                    # not one Windows lists: check_stick() says what is wrong with it
            self.name.configure(text=self.by_hand)
            self.state.configure(text='Chosen by hand', foreground=UI['soft'])
        else:
            ready = False
            self.name.configure(text='Plug in a USB stick')
            self.state.configure(text='An empty one, 32 GB or less.' + (' The Mac asks about an accessory? Click Allow. About a disk it cannot '
                                                                        'read? Click Ignore.' if MAC else ''), foreground=UI['soft'])
        if self.fresh not in [s[0] for s in found]:
            self.fresh = None                       # pulled out: the next one can be another stick
        self.choose.configure(text='Change' if one else 'Choose')
        if not self.can_wipe or self.wrong:                 # then the big button does it, or there is nothing to format
            self.wipe.pack_forget()
        elif not self.wipe.winfo_manager():
            self.wipe.pack(side='right', padx=(self.app.px(12), 0), after=self.choose)
        self.drive = (one[0] if one else self.by_hand) if ready else None
        self.main.configure(text='Format and make the stick' if self.wrong else self.WORDS[self.kind][1])
        self.main.state(['!disabled' if self.drive or self.wrong else 'disabled'])

    def may_format(self, one, yes):
        """A clear yes of the owner to losing what is on this stick."""
        why = WHY_FORMAT if one[2] not in ('FAT32', 'FAT') else (self.old.get(one[0]) or ('', WHY_WIPE))[1]
        return self.app.ask('Delete everything on this stick?', '%s (%s), %s. %s\n\nFormatting deletes everything on it, and you cannot get it back.\n\n%s' % (
            one[1] or 'USB stick', short(one[0]), amount(one[4]), used(one), why), yes, careful=True)

    def ask_format(self):
        """Only format the stick, after a clear yes."""
        app, one = self.app, self.can_wipe
        if app.busy or not one or not self.may_format(one, 'Delete and format'):
            return
        self.busy = True
        self.page('work', 'Formatting the stick', 'Leave it plugged in.')
        self.bar = Bar(self.body, app.tk, app.px)
        self.bar.canvas.pack(fill='x', pady=(app.px(56), app.px(12)))
        self.bar.start()
        self.lock(True)

        def end(error=None):
            self.busy = False
            self.bar.stop()
            self.lock(False)
            if error:
                self.stop('The stick is not formatted', error)
            else:
                self.make(self.kind)

        def done(root):
            self.fresh = root
            end()
        app.background(lambda: format_stick(one, app.log), done, end)

    def lock(self, on):
        """The ways out of this page, while something runs."""
        for part in self.foot[:2]:
            part.state(['disabled' if on else '!disabled'])

    def browse(self):
        path = self.app.files.askdirectory(parent=self.app.root, initialdir=stick_here(), **({'message': PICK_STICK} if MAC else {'title': 'The USB stick (its drive)'}))
        if path and self.at == 'make':
            top = re.match(r'[A-Za-z]:|/Volumes/[^/]+', path)       # the whole stick, not a folder on it
            self.by_hand = path if not top else top.group() + '\\' if path[1:2] == ':' else top.group()
            self.show_sticks(self.found)

    def stop(self, title, text, again=None, name='Try again'):
        """It did not work: what it means, and back to where it can be changed."""
        self.page('stop', title, colour='bad')
        self.text = self.words(self.body, text, wide=720, gap=12)
        self.main = self.app.ttk.Button(self.body, text=name, style='Big.Accent.TButton', command=again or (lambda: self.make(self.kind)))
        self.main.pack(anchor='w', pady=(self.app.px(24), 0))

    def write(self):
        app, kind, path, wrong = self.app, self.kind, self.drive, self.wrong
        if app.busy or not (path or wrong):
            return
        link = self.link.get().strip() if kind == 'nbt' and self.own else None
        if link is not None:
            try:
                where = read_link(link)[0]
            except InstallError as exc:
                return self.stop('This link does not work', str(exc))
            if where.lower() != OFFICIAL and not app.ask(
                    'Not the official version', 'This link is from %s, not from valinet, who makes the official one. It can be a test '
                    'build that nobody has tried in a car like yours.\n\nThis app checks that the download is complete, not what it '
                    'does. Use it only if you trust who made it.' % where, 'Use it', careful=True):
                return
        if wrong and not self.may_format(wrong, 'Delete and continue'):
            return
        self.busy = True
        body = self.page('work', self.WORDS[kind][2], 'Leave it plugged in.')
        self.copying = Copying(body, app.tk, app.px)
        self.copying.canvas.pack(pady=(app.px(56), 0))
        self.bar = Bar(body, app.tk, app.px)
        self.bar.canvas.pack(fill='x', pady=(app.px(56), app.px(12)))
        self.bar.start()
        self.text = self.words(body, 'Writing and checking' if kind == 'nbt-off' else 'Looking for the version')
        self.lock(True)

        def far(done, total):
            """From the thread: how much of the download is here. All of it: then comes the stick."""
            def show():
                if self.busy and total:
                    ready = done >= total
                    self.text.configure(text='Writing and checking' if ready else
                                        'Downloading: %.1f of %.1f MB' % (done / 1e6, total / 1e6))
                    if not ready:
                        self.bar.set(done / total)
                    elif self.bar.part is not None:
                        self.bar.start()
            app.events.put(show)

        def end():
            self.busy = False
            self.bar.stop()
            self.lock(False)

        def job():
            root = path
            if wrong:
                if kind == 'nbt':           # the download first: without internet nothing on the stick is deleted
                    fetch_version(link, app.log, far)
                app.events.put(lambda: self.text.configure(text='Formatting the stick'))
                root = self.drive = format_stick(wrong, app.log)
            version = make_stick(kind, root, app.log, progress=far, link=link)
            out = eject(root)
            app.log('The stick is ejected' if out else 'The computer did not let the stick go: it has to be ejected by hand')
            return version, out

        def done(result):
            end()
            self.ready(*result)

        def failed(error):
            end()
            self.stop('The stick is not ready', error)
        app.background(job, done, failed)

    # --- 3: out of the laptop, and into the car
    def ready(self, version, ejected=False):
        """The stick is made. Pulled out: then come the steps for the car, by themselves."""
        app, px = self.app, self.app.px
        body = self.page('out', self.WORDS[self.kind][3], 'Version %s is on it.' % version if version else '', 'ok')
        self.copying = Copying(body, app.tk, px, out=True)
        self.copying.canvas.pack(pady=(px(44), 0))
        self.words(body, 'Now pull it out of the computer', 'title', 'text', gap=40)
        self.words(body, 'It is ejected already. You can take it out.' if ejected else NOT_OUT, gap=4)
        self.main = app.ttk.Button(body, text='Next', style='Big.Accent.TButton', command=self.in_car)
        self.main.pack(anchor='w', pady=(px(22), 0))
        self.was_in = False
        self.watch()

    def pulled(self, found):
        if plugged(self.drive) if self.drive else False:
            self.was_in = True
        elif self.was_in:                   # not when it was never seen: then there is the button
            self.in_car()

    def in_car(self, first=True):
        """What to do in the car, for a first install or when CarPlay is in there already."""
        app = self.app
        tk, ttk, px = app.tk, app.ttk, app.px
        removes = self.kind == 'nbt-off'
        first = first and not removes
        body = self.page('done', 'Now go to your car')
        self.first = first
        self.switch = None
        if not removes:
            row = tk.Frame(body, background=UI['page'])
            row.pack(fill='x', pady=(px(4), 0))
            tk.Label(row, text='Your first install.' if first else 'An update of the CarPlay that is in the car.', font=app.fonts['lead'],
                     background=UI['page'], foreground=UI['soft'], padx=0).pack(side='left')
            self.switch = ttk.Button(row, text='CarPlay is already in the car?' if first else 'Back to the first install',
                                     style='Foot.TButton', command=lambda: self.in_car(not first))
            self.switch.pack(side='right')
        table = tk.Frame(body, background=UI['page'])
        table.pack(fill='x', pady=(px(8), 0))
        table.columnconfigure(2, weight=1)
        self.steps = self.IN_CAR + [self.RESTART[first]] + self.WHAT[self.kind][1]
        for i, (name, line) in enumerate(self.steps):
            gap = (px(11), 0)
            tk.Label(table, image=self.images['number'], text=str(i + 1), compound='center', borderwidth=0, padx=0, pady=0,
                     font=app.fonts['step'], background=UI['page'], foreground=UI['text']).grid(row=i, column=0, sticky='n', pady=gap)
            for column, words, font, colour, wide in ((1, name, 'step', 'text', 270), (2, line, 'lead', 'soft', 520)):
                tk.Label(table, text=words, font=app.fonts[font], background=UI['page'], foreground=UI[colour], anchor='w', justify='left',
                         padx=0, pady=0, wraplength=px(wide)).grid(row=i, column=column, sticky='nw', padx=(px(14 if column == 1 else 24), 0),
                                                                  pady=(px(15), 0))
        low = ttk.Frame(body, style='Card.TFrame', padding=(px(24), px(12)))
        low.pack(side='bottom', fill='x', pady=(px(12), px(10)))
        self.main = ttk.Button(low, text='Make another stick', style='Card.Big.TButton', command=self.home)
        self.main.pack(side='right', padx=(px(20), 0))
        self.words(low, 'Take a photo of this page with your phone', 'step', 'text', 'side', gap=3)
        self.words(low, 'You need these steps in the car.', 'base', 'soft', 'side', gap=2)


def fetch_version(link, log, progress=None):
    """The version for the stick is on this computer after it."""
    return get_linked(link, log, progress) if link else get_stick_release(log, progress=progress)


def make_stick(kind, path, log, fetch=fetch, cache=None, progress=None, link=None):
    """Write the stick for one of UsbStick.WHAT. link: that version instead of the newest one. Returns the version on an NBT
    stick, else ''."""
    drive, names = check_stick(path)
    if STOP_FILE in [name.lower() for name in names]:
        raise InstallError('There is a file %s on this stick. It is there to switch CarPlay off. Use an empty stick.' % STOP_FILE)
    cache = Path(cache or cache_dir())
    say = log
    if MAC:                             # valinet's part asks only Windows how a stick is formatted. check_stick() knows
        log = lambda text: None if 'is ?, not FAT32' in text else say(text)
    try:
        if kind == 'nbt-off':
            usb_stick.nbt_stick(drive, None, log)
            if MAC:
                mac_stick.tidy(drive, [usb_stick.v150.USB_BIN])
            return ''
        if kind == 'nbt':
            folder = get_linked(link, log, progress, cache, fetch) if link else get_stick_release(log, fetch, cache, progress)
            if progress:
                progress(1, 1)          # it was here already: now the stick
            log('Version for the stick: %s' % folder.name)
            try:
                usb_stick.nbt_stick(drive, folder, log)
                if MAC:
                    mac_stick.tidy(drive, [usb_stick.v150.USB_BIN])
                return json.loads((folder / 'payload' / 'manifest.json').read_text(encoding='utf-8'))['version'].split('-')[0]
            except (InstallError, usb_stick.v150.InstallError, ValueError, KeyError, FileNotFoundError) as exc:
                if whole(folder, log):
                    raise
                shutil.rmtree(folder, ignore_errors=True)
                raise InstallError('The download was damaged and is gone now. Try again to get it once more.')
        source = {'cic-carplay': usb_stick.CIC_CARPLAY, 'cic-android': usb_stick.CIC_ANDROID,
                  'cic-android-off': usb_stick.CIC_ANDROID_OFF}[kind]
        log('Getting %s' % source[0])
        try:
            data = usb_stick.get_zip(source, fetch, cache, progress)
            if progress:
                progress(1, 1)
        except TROUBLE as exc:
            raise InstallError('The download stopped. %s.' % why(exc))
        usb_stick.cic_stick(drive, data)
        log('Written and checked: %s' % drive)
        return ''
    except (InstallError, usb_stick.v150.InstallError) as exc:
        raise InstallError(str(exc))
    except OSError as exc:
        if MAC and exc.errno == 1:
            raise InstallError(ALLOW)
        raise InstallError('The stick could not be written (%s). Is it write-protected, or pulled out?' % (exc.strerror or exc))


class App:
    STEPS = [('Download', 'Get version'), ('Connect', 'Find my car'),
             ('Install', 'Install / Update'), ('Restart', 'Restart iDrive')]
    # the large line: before a step, while it runs, after it, when it went wrong
    BEFORE = ['Get a version first', 'Connect to your car', 'Ready to install', 'Restart iDrive']
    TITLES = [('Downloading', 'Downloaded', 'Download failed'), ('Connecting', 'Connected', 'Not connected'),
              ('Installing', 'Installed', 'Install failed'), ('Restarting', 'Ready to use', 'Restart not confirmed')]

    def __init__(self, hosts=None, ports=PORTS):
        import tkinter as tk
        from tkinter import filedialog, ttk
        self.tk, self.ttk, self.files = tk, ttk, filedialog
        self.hosts, self.ports = hosts, ports
        self.events = queue.Queue()
        self.busy = self.closing = False
        self.live, self.live_shown, self.pace = None, 0, Pace()
        self.release = self.address = self.car = self.login = None
        sharp_text()
        self.root = root = tk.Tk()
        if not MAC:
            root.withdraw()         # until all of it is there: see show()
        root.title('%s %s' % (TITLE, VERSION))
        root.configure(background=UI['side'])
        dark_title(root)
        app_icon(root)
        self.px, self.fonts, self.images = px, fonts, _ = set_style(root, ttk)
        self.online = None          # the releases on GitHub, once the list was asked for
        self.failed = None          # the step that went wrong last
        self.broken = None          # the tag of a damaged download: step 1 then gets that one again
        self.went_back = False      # the user went back to an older version: do not push the newer one
        self.picked = False         # the version was chosen by hand: then also an older one is the next step
        self.unlocking = self.needs = self.checking = self.sticking = None      # those windows, while open
        self.app_out = None         # the version of a newer release of this app, once seen
        self.kept, self.faults = SessionLog(), set()
        root.report_callback_exception = self.unexpected
        self.opened = False         # the details were opened by an error, not by hand
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        # --- left: the four steps, the other actions below them
        self.side = side = ttk.Frame(root, padding=(px(12), px(14)))
        side.grid(row=0, column=0, sticky='ns')
        side.columnconfigure(0, weight=1, minsize=px(386))
        ttk.Label(side, text='CarPlay and Android Auto', style='Head.TLabel').grid(
            row=0, column=0, sticky='w', padx=px(10))
        self.usb = ttk.Button(side, text='Back to the USB stick', style='TButton', command=self.show_home)
        self.usb.grid(row=1, column=0, sticky='ew', padx=px(10), pady=(px(8), px(8)))
        ttk.Label(side, text='With an ENET cable: older versions only', style='Mute.TLabel').grid(row=2, column=0, sticky='w',
                                                                                    padx=px(10), pady=(0, px(2)))
        self.marks = self.draw_marks()
        self.buttons, self.status, self.rows, self.full = [], [], [], [''] * 4
        commands = [self.do_download, self.do_connect, self.do_install, self.do_restart]
        for i, (name, action) in enumerate(self.STEPS):
            step = ttk.Frame(side, padding=(px(10), px(4), px(8), px(5)))
            step.grid(row=3 + i, column=0, sticky='ew')
            step.columnconfigure(1, weight=1)
            mark = ttk.Label(step)
            mark.grid(row=0, column=0, sticky='w', padx=(0, px(10)))
            title = ttk.Label(step, text=name, style='Step.TLabel')
            title.grid(row=0, column=1, sticky='w')
            button = ttk.Button(step, text=action, command=commands[i], width=18)
            button.grid(row=0, column=2, sticky='e')
            line = ttk.Label(step, style='Mute.TLabel', wraplength=px(328), justify='left')
            line.grid(row=1, column=1, columnspan=2, sticky='w', pady=(px(2), 0))
            self.status.append(line)
            self.buttons.append(button)
            row = {'row': step, 'mark': mark, 'title': title}
            if i == 1:
                login = ttk.Frame(step)
                login.grid(row=2, column=1, columnspan=2, sticky='ew', pady=(px(5), 0))
                login.columnconfigure(1, weight=1)
                label = ttk.Label(login, text='Password (never saved)')
                label.grid(row=0, column=0, padx=(0, px(8)))
                self.password = tk.StringVar()
                entry = ttk.Entry(login, textvariable=self.password, show='\u2022', width=14, font=fonts['base'])
                entry.grid(row=0, column=1, sticky='ew')
                entry.bind('<Return>', lambda event: self.do_connect())
                row.update(login=login, label=label, entry=entry)
            if i == 2:              # which version: those on this computer, and on request all on GitHub
                self.choice = ttk.Combobox(step, state='readonly', font=fonts['base'])
                self.choice.grid(row=2, column=1, columnspan=2, sticky='ew', pady=(px(5), 0))
                self.choice.bind('<<ComboboxSelected>>', lambda event: self.pick_version())
            self.rows.append(row)
        ttk.Separator(side, orient='horizontal').grid(row=7, column=0, sticky='ew', padx=px(10), pady=(px(6), px(4)))
        extra = ttk.Frame(side)
        extra.grid(row=8, column=0, sticky='ew', padx=px(4))
        extra.columnconfigure((0, 1), weight=1, uniform='extra')
        self.extras = []
        for text, command, row, column in [
                ('Cluster and HUD...', self.do_options, 0, 1), ('Back to previous version', self.do_back, 1, 0),
                ('Save logs', self.do_logs, 1, 1), ('Uninstall', self.do_uninstall, 2, 0),
                ('Unlock SSH (first time)...', self.do_unlock, 0, 0)]:
            button = ttk.Button(extra, text=text, command=command, width=0,
                                style='Danger.TButton' if text == 'Uninstall' else 'Quiet.TButton')
            button.grid(row=row, column=column, sticky='w')
            self.extras.append(button)

        # --- right: the step, its state in large type, one message; below it the picture, or the details instead
        self.screen = screen = tk.Frame(root, background=UI['page'], padx=px(32), pady=px(22))
        screen.grid(row=0, column=1, sticky='nsew')
        screen.columnconfigure(0, weight=1)
        screen.rowconfigure(2, minsize=px(92))       # room for the long messages: what is below stays in place
        screen.rowconfigure(3, minsize=px(24))       # and when the bar comes and goes
        screen.rowconfigure(4, weight=1)

        def text(font, colour, **more):
            return tk.Label(screen, background=UI['page'], foreground=UI[colour], font=fonts[font], anchor='w',
                            justify='left', padx=0, **more)

        self.where = text('bold', 'soft')
        self.where.grid(row=0, column=0, sticky='w')
        top = tk.Frame(screen, background=UI['page'])
        top.grid(row=0, column=1, sticky='e')
        ttk.Button(top, text='Does it work in my car?', command=self.show_check, style='Page.TButton').pack(side='left')
        ttk.Button(top, text='What do I need?', command=self.show_needs, style='Page.TButton').pack(
            side='left', padx=(px(8), 0))
        self.state = text('state', 'text')
        self.state.grid(row=1, column=0, columnspan=2, sticky='w', pady=(px(4), px(2)))
        self.message = Message(screen, tk, fonts)
        self.message.box.grid(row=2, column=0, columnspan=2, sticky='new')
        self.bar = Bar(screen, tk, px)
        self.bar.canvas.grid(row=3, column=0, columnspan=2, sticky='ew')
        self.bar.canvas.grid_remove()
        self.help = ttk.Button(screen, style='Page.TButton')            # offer(): when there is one thing that helps now
        self.help.grid(row=3, column=0, columnspan=2, sticky='w')
        self.help.grid_remove()
        self.link = Link(screen, tk, px, fonts)
        self.link.canvas.grid(row=4, column=0, columnspan=2, sticky='nsew')
        self.details = tk.Frame(screen, background=UI['page'])
        self.details.grid(row=4, column=0, columnspan=2, sticky='nsew', pady=(px(8), 0))
        self.details.columnconfigure(0, weight=1)
        self.details.rowconfigure(0, weight=1)
        self.output = tk.Text(self.details, height=4, width=20, state='disabled', wrap='word', font=fonts['log'],
                              relief='flat', borderwidth=0, highlightthickness=0, background=UI['page'],
                              foreground=UI['soft'], selectbackground=UI['accent'],
                              selectforeground=UI['on_accent'], spacing1=px(2))
        self.output.grid(row=0, column=0, sticky='nsew')
        self.output.tag_configure('bad', foreground=UI['bad'])
        scroll = ttk.Scrollbar(self.details, style='Page.Vertical.TScrollbar', command=self.output.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.output.configure(yscrollcommand=scroll.set)
        self.details.grid_remove()
        foot = tk.Frame(screen, background=UI['page'])
        foot.grid(row=5, column=0, columnspan=2, sticky='w', pady=(px(10), 0))
        self.toggle = ttk.Button(foot, text='Show details', style='Page.TButton',
                                 command=lambda: self.show_details(not self.details.winfo_ismapped()))
        self.toggle.pack(side='left')
        self.ask_us = ttk.Button(foot, text='Get help', style='Page.TButton', command=self.get_help)
        self.ask_us.pack(side='left', padx=(px(8), 0))
        self.copy = ttk.Button(foot, text='Copy details', style='Page.TButton', command=self.copy_details)
        self.set_status(0, 'Needs internet. You can do this at home.')
        self.set_status(1, 'ENET cable in, ignition on. Type the password, then click.')
        self.set_status(2, 'You can choose another version here.')
        self.set_status(3, 'After an install, or any time you want.')
        have, damaged = downloaded(), None
        if have:
            try:
                self.release = (have[0], use_release(have[0]))
                self.set_status(0, 'Ready: %s. Click to look for a newer one.' % self.release[1])
            except Damaged as exc:
                damaged = exc
            except InstallError as exc:
                self.write(str(exc))
        self.refresh()
        self.show_next()
        if damaged:
            self.need_again(have[0], damaged)
        if not damaged:
            self.show_state('CarPlay in your BMW', message='- The four steps on the left are for the ENET cable. It needs SSH unlocked, and installs only versions up '
                            'to 2026.12.14.48.\n- For anything newer use the USB stick: "Back to the USB stick".\n'
                            'New here? Start with "Does it work in my car?".')
        # never lower than the left side needs (with two lines at three of the steps): its last buttons would be cut off
        root.update_idletasks()
        lines = sum(line.winfo_reqheight() for line in self.status)
        least_h = side.winfo_reqheight() + 7 * fonts['small'].metrics('linespace') + 4 * px(2) - lines
        least_w = side.winfo_reqwidth() + px(430)
        self.cable_size = least_w, least_h
        self.size = (max(least_w, min(px(1040), root.winfo_screenwidth() - px(80))),
                     max(least_h, min(px(600), root.winfo_screenheight() - px(80))))
        root.geometry('%dx%d' % self.size)
        root.protocol('WM_DELETE_WINDOW', self.close)
        if MAC:                             # Cmd+Q would end it without a question, also half way through
            root.createcommand('::tk::mac::Quit', lambda: self.root.grab_current() or self.close())
        self.sticking = UsbStick(self)
        self.show_home()
        self.show()
        self.pump()

    # --- helpers; everything the worker thread says goes through the queue
    def log(self, text):
        self.events.put(lambda: self.write(str(text)))

    def say(self, step, text):
        self.events.put(lambda: self.set_status(step, text))

    def progress(self, part):
        self.events.put(lambda: self.show_part(part))

    def receiving(self, done, total):
        """A download: called for every piece."""
        def show():
            self.pace.add(done, total)
            self.live = lambda: (0, self.pace.text())
            if total:
                self.show_part(done / total)
        self.events.put(show)

    def waiting(self, step, text):
        """A wait that cannot be measured: what is going on, and how long it already takes."""
        def show():
            if self.waits_for == text:
                return
            self.waits_for, since = text, time.monotonic()

            def words():
                gone = time.monotonic() - since
                return step, '%s\n%s' % (text, '%s so far.' % length(gone) if gone < LONG else
                                         'It takes longer than usual (%s). Leave the cable in and the ignition on. This '
                                         'window stops waiting by itself after about 10 minutes.' % length(gone))
            self.live, self.live_shown = words, 0
        self.events.put(show)

    def show_live(self):
        if self.live and time.monotonic() - self.live_shown >= 0.5:
            self.live_shown = time.monotonic()
            step, text = self.live()
            if text != self.message.text:
                self.set_status(step, text)

    def show_part(self, part):
        self.bar.set(part)

    def draw_marks(self):
        """The round marks of the steps, by (state, on the tinted row)."""
        px, c, marks = self.px, UI, {}
        for state, fill, line in (('done', c['ok'], None), ('now', c['accent'], None), ('failed', c['bad'], None),
                                  ('later', c['side'], c['line'])):
            for tinted in (False, True):
                marks[state, tinted] = picture(self.root, px(26), px(26), c['now'] if tinted else c['side'],
                                               [(0, 0, px(26), px(26), px(13), fill, line, px(1.5))])
        return marks

    def show_state(self, text, colour='text', message=None, step=None):
        """The large line on the screen, the step above it and the text under it (None: as it is)."""
        self.where.configure(text='' if step is None else 'Step %d of %d' % (step + 1, len(self.STEPS)))
        self.state.configure(text=text, foreground=UI[colour])
        self.help.grid_remove()
        if message is not None:
            self.message.configure(text=message)

    def show_next(self):
        """Nothing going on: the step to do now."""
        step = self.next_step()
        if step is None:
            self.show_state('Ready to use', 'ok', 'Your car runs %s. You can still install again or restart iDrive '
                            'whenever you like.' % self.car['versions'][self.car['running']])
        else:
            self.show_state(self.BEFORE[step], message=self.full[step], step=step)

    def then(self):
        """The line that says what comes next, for after a step."""
        step = self.next_step()
        if self.car and self.car['off'] and self.car['versions'] and step == (2 if self.car['off'] == 'file' else 3):
            return 'Next: %s.' % OFF[self.car['off']][1]
        return ('Nothing left to do.' if step is None else
                ('Next: get the newest version.', 'Next: plug the ENET cable into the car and connect.',
                 'Next: install %s.' % (self.release[1] if self.release else ''), 'Next: restart iDrive.')[step])

    def offer(self, text, command):
        """One button under the message, until the next thing happens."""
        self.help.configure(text=text, command=command)
        self.help.grid()

    def unexpected(self, *what):
        """An error nobody thought of, in something the window did: without this nobody would see it."""
        text = ''.join(traceback.format_exception(*what)).strip()
        if text in self.faults:                 # the same one again and again, from the clock of the window
            return
        self.faults.add(text)
        self.write('Error: a fault in the window of this app, not in your car.\n' + text)
        said = 'Something in the window of this app went wrong. That is not a fault in your car.\nNext: click "Get help" and paste the details there.'
        self.message.configure(text=said)
        if self.sticking and self.sticking.frame.winfo_ismapped() and not self.sticking.busy:
            self.sticking.stop('A fault in this app', said, self.sticking.home, 'Back to the start')

    def browse(self, address):
        self.write('Opening %s' % address)
        if not webbrowser.open(address):
            self.message.configure(text='No web browser opened. The address is: %s' % address)
            if self.sticking.frame.winfo_ismapped() and not self.sticking.busy:
                self.sticking.stop('No web browser opened', 'The address is: %s' % address, self.sticking.home, 'Back to the start')

    def get_help(self):
        """The help of this project, with the details ready to be pasted."""
        self.copy_details()
        if self.ask('Get help', 'Your web browser opens the help of this project on GitHub. Asking there needs a free '
                    'GitHub account.\n\nThe details of this session are copied: paste them into your question. They have no '
                    'password in them. Look through them first, everybody can read what you post.\n\nNo GitHub account? Write '
                    'to me on TikTok or Instagram: @f10kerm.', 'Open GitHub', more=CONTACT):
            self.browse(HOME + '#help')

    def show_details(self, on, by_error=False):
        self.opened = on and by_error
        if on:
            self.link.canvas.grid_remove()
            self.details.grid()
            self.copy.configure(text='Copy details')
            self.copy.pack(side='left', padx=(self.px(8), 0))
            self.output.see('end')
        else:
            self.details.grid_remove()
            self.copy.pack_forget()
            self.link.canvas.grid()
        self.toggle.configure(text='Hide details' if on else 'Show details')

    def copy_details(self):
        system = 'Windows build %d' % sys.getwindowsversion().build if sys.platform == 'win32' else 'macOS ' + platform.mac_ver()[0] if MAC else sys.platform
        text = '%s %s, %s\n%s\n' % (TITLE, VERSION, system, self.output.get('1.0', 'end').strip())
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.copy.configure(text='Copied')

    def write(self, text):
        text = private(text)
        self.output.configure(state='normal')
        colour = 'bad' if text.startswith('Error: ') else ''
        for line in text.split('\n'):
            line = re.sub(r' +(\d+ bytes)$', r'  \1', line)      # the size column is for a terminal's width
            self.output.insert('end', line + '\n', colour)
        self.output.see('end')
        self.output.configure(state='disabled')
        self.kept.write(text)

    def set_status(self, step, text):
        self.full[step] = text
        self.message.configure(text=text)        # in full on the screen, its first line at the step
        text = text.split('\n')[0].rstrip(':')
        self.status[step].configure(text=text if len(text) <= 88 else text[:86].rsplit(' ', 1)[0] + ' ...')

    def refresh(self):
        # nothing is locked for a step not done yet: the action then says what it needs. Only while a job runs.
        for widget in self.buttons + self.extras + [self.usb]:
            widget.configure(state='disabled' if self.busy else 'normal')
        self.choice.configure(state='disabled' if self.busy else 'readonly')
        self.show_steps()

    def show_steps(self):
        """The look of the steps (done, now, later, failed) and the picture, from what is known."""
        following, car = self.next_step(), self.car
        current = self.up_to_date()
        starts = bool(car and car['versions'] and car['running'] == car['selected'])
        same = bool(car and self.release and self.release[1] in car['versions'].values())
        done = [bool(self.release), bool(car), current, current and starts]
        self.show_versions()
        for i, row in enumerate(self.rows):
            failed = i == self.failed
            now = failed or (i == following and self.failed is None)
            state = 'failed' if failed else 'now' if now else 'done' if done[i] else 'later'
            tint = 'Now.' if now else ''
            row['row'].configure(style='Now.Row.TFrame' if now else 'TFrame')
            row['mark'].configure(image=self.marks[state, now], compound='center', style=tint + 'TLabel',
                                  font=self.fonts['bold'],
                                  text={'done': '\u2713', 'failed': '!'}.get(state, str(i + 1)),
                                  foreground=UI[{'done': 'on_ok', 'failed': 'on_bad', 'now': 'on_accent',
                                                 'later': 'muted'}[state]])
            row['title'].configure(style=tint + 'Step.TLabel', text=self.STEPS[i][0] + (' failed' if failed else ''))
            self.status[i].configure(style='Failed.Now.Mute.TLabel' if failed else tint + 'Mute.TLabel')
            # "Try again" not at the restart: that would restart the car once more, and says so
            self.buttons[i].configure(style='Now.Accent.TButton' if now else 'TButton',
                                      text='Try again' if failed and i < 3 else
                                      'Install again' if i == 2 and same else self.STEPS[i][1])
            if 'login' in row:
                row['login'].configure(style=tint + 'TFrame')
                row['label'].configure(style=tint + 'TLabel')
                row['entry'].configure(style=tint + 'TEntry')
        installed = car['versions'].get(car['running'] or car['selected'], '') if car else ''
        self.link.show(version=self.release[1].split('-')[0] if self.release else '',
                       state='on' if car else 'lost' if self.failed == 1 else 'off',
                       car='Nothing installed yet' if car else 'Not connected', car_version=installed.split('-')[0],
                       running=starts)

    def next_step(self):
        """The step to do now, whose button is filled (only a hint, every button works; None: nothing left to do)."""
        if not self.release:
            return 0
        if not self.car:
            return 1
        if self.car['off'] and self.car['versions']:
            return 2 if self.car['off'] == 'file' or (self.picked and not self.up_to_date()) else 3
        if not self.up_to_date():
            return 2
        return 3 if self.car['running'] != self.car['selected'] else None

    def up_to_date(self):
        """The car has the version chosen here; or a newer one, unless this one was chosen by hand."""
        there = self.car['versions'].get(self.car['selected']) if self.car and self.release else None
        if not there or there == self.release[1] or self.went_back:
            return bool(there)
        return not self.picked and version_key(there) >= version_key(self.release[1])

    def show_versions(self):
        """The versions to choose from: (what to do, with what, the line in the list)."""
        there = {v.split('+')[0] for v in self.car['versions'].values()} if self.car else set()
        here = downloaded()
        self.choices = [('use', p, p.name) for p in here]
        if self.online is None:
            self.choices.append(('list', None, 'Show all versions on GitHub ...'))
        else:
            names = {p.name for p in here}
            self.choices += [('get', r, r['tag_name']) for r in self.online if r['tag_name'] not in names]
            self.choices.sort(key=lambda c: version_key(c[2]), reverse=True)
        lines, online = [], {r['tag_name']: r for r in self.online or []}
        best = recommended(self.online)['tag_name'] if self.online else None
        for action, _, name in self.choices:
            test = online.get(name, {}).get('prerelease')
            notes = ['recommended'] if name == best else ['test version'] if test else []
            name = name if action == 'list' else name[1:]
            notes += (['on the car'] if name in there else []) + (['not downloaded'] if action == 'get' else [])
            lines.append(name + (' (%s)' % ', '.join(notes) if notes else ''))
        self.choice.configure(values=lines, height=min(12, len(lines)))
        now = [i for i, c in enumerate(self.choices) if self.release and c[1] == self.release[0]]
        if now:
            self.choice.current(now[0])
        else:
            self.choice.set('Choose a version')

    def pick_version(self):
        action, what, _ = self.choices[self.choice.current()]
        self.choice.selection_clear()
        if action == 'list':
            self.load_versions()
        elif action == 'get':
            self.message.configure(text='Getting %s from GitHub.' % what['tag_name'][1:])
            self.work(0, lambda: get_release(what, self.log, self.receiving), self.picked_version,
                      ('Downloading', 'Downloaded', 'Download failed'))
        else:
            try:
                self.picked_version((what, use_release(what)))
            except Damaged as exc:
                self.picked = True
                self.need_again(what, exc)
            except InstallError as exc:
                if self.release:
                    use_release(self.release[0])        # back to the one before
                self.refresh()
                self.show_state('Version not usable', 'bad', '%s. Use "Get version".' % exc)

    def picked_version(self, result):
        self.release, self.picked, self.failed = result[:2], True, None
        self.broken, self.went_back = None, False
        self.set_status(0, 'Ready: %s. Click to look for a newer one.' % self.release[1])
        self.set_status(2, 'Ready to install %s.' % self.release[1])
        self.refresh()
        self.show_next()
        self.message.configure(text=self.full[2] + self.too_new())

    def load_versions(self):
        def done(releases):
            self.online = releases
            self.message.configure(text='Choose one from the list at step 3. Older ones can have faults that are fixed '
                                        'in the newest.')
            self.root.after(150, self.open_list)
        self.message.configure(text='Asking GitHub which versions there are.')
        self.work(0, list_releases, done, ('Loading versions', 'Pick a version', 'No list of versions'))

    def open_list(self):
        if not self.busy:
            self.choice.focus_set()
            self.choice.event_generate('<Down>')

    def need(self, step, text):
        """An action that needs a step first: say so and point there."""
        self.failed = None
        if self.opened:
            self.show_details(False)
        self.refresh()
        self.show_state(self.BEFORE[step], message=text, step=step)
        if step == 1 and not self.password.get():
            self.rows[1]['entry'].focus_set()

    def need_again(self, folder, why):
        """This download is damaged: step 1 gets the same one again."""
        self.write('Error: %s' % why)
        self.release, self.broken, self.failed = None, Path(folder).name, 0
        self.set_status(0, str(why))
        self.refresh()
        self.show_state('Download damaged', 'bad', step=0)

    def too_new(self):
        """A line for the message when the chosen version came with an installer this app does not know, or ''."""
        return ('\nThis version is newer than this app: get a newer Easy AACP first.'
                if self.release and newer_installer(self.release[0]) else '')

    def tell_app(self):
        """A newer release of this app: say so, with a button to its page."""
        if self.app_out:
            self.message.configure(text='%s\nThere is a newer version of this app: %s.' % (self.message.text, self.app_out))
            self.offer('Get the new app', lambda: self.browse(HOME + '/releases'))

    def lacks_version(self, text):
        """True, and said so, when an action on the installed version has none: not connected, or nothing installed."""
        if not self.car:
            self.need(1, text)
        elif not self.car['versions']:
            self.show_state('Nothing installed yet', message='There is no version on the car. Install one first.')
        return not (self.car and self.car['versions'])

    def pump(self):
        try:
            while not self.events.empty():
                self.events.get()()
            self.show_live()
        finally:                    # whatever went wrong in one of them: without this the window would hang for good
            self.next_pump = self.root.after(40, self.pump)

    def show(self):
        """For the first time, in the middle of the screen: Windows would put it anywhere, also half under the taskbar."""
        root, screen = self.root, free_screen(self.root)
        if screen:
            (left, top, right, bottom), more_w, more_h = screen
            wide, high = self.size
            root.geometry('+%d+%d' % (left + max(0, right - left - wide - more_w) // 2, top + max(0, bottom - top - high - more_h) // 2))
        if not MAC:
            root.update_idletasks()
            root.deiconify()

    # --- the other windows
    def popup(self, title):
        """A new window, hidden until place(). Escape closes it."""
        window = self.tk.Toplevel(self.root)
        window.withdraw()
        window.title(title)
        window.configure(background=UI['side'])
        window.resizable(False, False)
        window.transient(self.root)
        window.bind('<Escape>', lambda event: window.destroy())
        dark_title(window)
        return window

    def place(self, window):
        """Show it over the middle of the main window, all of it on the screen."""
        window.update_idletasks()
        at = []
        for size, own, start, screen in (
                (self.root.winfo_width(), window.winfo_reqwidth(), self.root.winfo_rootx(), window.winfo_screenwidth()),
                (self.root.winfo_height(), window.winfo_reqheight(), self.root.winfo_rooty(),
                 window.winfo_screenheight() - self.px(40))):
            at.append(max(0, min(start + (size - own) // 2, screen - own)))
        window.geometry('+%d+%d' % tuple(at))
        window.deiconify()
        window.lift()
        window.focus_set()

    def ask(self, title, text, yes, careful=False, more=()):
        """True when the button named by yes was clicked. careful: Enter does not do it. more: (name, address) of
        further buttons, each opens a page."""
        px, answer = self.px, []
        window = self.popup(TITLE)
        page = self.tk.Frame(window, background=UI['page'], padx=px(28), pady=px(22))
        page.pack()
        for line, font, colour in ((title, 'title', 'text'), (text, 'lead', 'soft')):
            self.tk.Label(page, text=line, font=self.fonts[font], background=UI['page'], foreground=UI[colour],
                          wraplength=px(430), justify='left', anchor='w', padx=0).pack(fill='x', pady=(0, px(8)))
        self.tk.Frame(page, background=UI['page'], width=px(430)).pack()

        def choose():
            answer.append(True)
            window.destroy()
        go = self.ttk.Button(page, text=yes, style='Page.Accent.TButton', command=choose)
        go.pack(side='right', pady=(px(10), 0))
        no = self.ttk.Button(page, text='Cancel', style='Page.TButton', command=window.destroy)
        no.pack(side='right', padx=(0, px(8)), pady=(px(10), 0))
        for name, address in more:
            self.ttk.Button(page, text=name, style='Page.TButton', command=lambda address=address: self.browse(address)).pack(
                side='left', padx=(0, px(8)), pady=(px(10), 0))
        for button in (go, no):
            button.bind('<Return>', lambda event, button=button: button.invoke())
        self.place(window)
        (no if careful else go).focus_set()
        if not window.winfo_viewable():     # shown already: waiting for it would never end
            window.wait_visibility()
        window.grab_set()
        window.wait_window()
        return bool(answer)

    def close(self):
        if self.closing:            # asked already, and the installer of a newer version knocks again
            return
        self.closing = True
        sure = not self.busy or self.ask('Still working', 'Closing now stops it half way. Better wait until it is done.',
                                         'Close anyway', careful=True)
        self.closing = False
        if sure:
            self.root.after_cancel(self.next_pump)
            self.root.destroy()

    def work(self, step, job, done=None, titles=None):
        """job() in a thread; done(its result) in the window. An error goes to the step's line. titles: the large line
        (while it runs, after it, when it went wrong) of a job that is not the step itself."""
        if self.busy:
            return
        self.busy, started = True, time.monotonic()
        self.live, self.waits_for, self.pace = None, None, Pace()
        self.bar.start()
        self.bar.canvas.grid()
        own = titles is None                    # the step itself, not something under "More" that reports there
        titles, shown = titles or self.TITLES[step], step if own else None
        self.failed = None
        if self.opened:
            self.show_details(False)
        self.show_state(titles[0], step=shown)
        self.refresh()
        self.link.show(moving=step > 0)         # the download does not go over the cable

        def finish(result, exc):
            self.busy, self.live = False, None
            error = said(exc) if exc else None
            if time.monotonic() - started > 5:
                call_back(self.root)
            self.bar.stop()
            self.bar.canvas.grid_remove()
            self.link.show(moving=False)
            if error and error.startswith('Found the head unit'):       # no password typed yet: nothing went wrong
                self.show_state('Type the password', step=shown)
                self.set_status(step, error)
                self.message.configure(text=error + '\nOften it is ts&SK412. This app never saves it.')
                self.rows[1]['entry'].focus_set()
            elif error:
                at = getattr(exc, 'step', None)
                at = step if at is None else at
                self.failed = at if own else None
                self.show_state(getattr(exc, 'title', None) or titles[2], 'bad', step=at if own else None)
                if own:
                    self.set_status(at, error)
                else:
                    self.message.configure(text=error)
                if 'never unlocked' in error:
                    self.offer('Unlock SSH...', self.do_unlock)
                self.write('Error: ' + error)
                self.show_details(True, by_error=True)
            else:
                self.show_state(titles[1], 'ok', step=shown)
                if done:
                    done(result)
            self.refresh()

        def run():
            result = error = None
            try:
                result = job()
            except Exception as exc:      # also what nobody expected: show it instead of dying silently
                error = exc
            self.events.put(lambda: finish(result, error))

        threading.Thread(target=run, daemon=True).start()

    def background(self, job, done=None, fail=None):
        """Like work(), but for the unlock window: errors go to fail() (its own status line), not a step line."""
        if self.busy:
            return
        self.busy, started = True, time.monotonic()
        self.refresh()

        def finish(result, error):
            self.busy = False
            if time.monotonic() - started > 5:
                call_back(self.root)
            if error:
                self.write('Error: ' + error)
                if fail:
                    fail(error)
            elif done:
                done(result)
            self.refresh()

        def run():
            result = error = None
            try:
                result = job()
            except Exception as exc:
                error = said(exc)
            self.events.put(lambda: finish(result, error))

        threading.Thread(target=run, daemon=True).start()

    def open(self):
        """A new SSH connection with the login that worked in step 2."""
        host, port, password = self.login
        return engine.Nbt(host, port, 'root', password=password, log=lambda text: None)

    def with_car(self, job, left=left_unchanged):
        """job(nbt) on a connection, then read the car again. When it goes wrong, left(before, now) says what that means
        for the car; now is a second look at it, None when it does not answer any more."""
        def run():
            before = self.car
            try:
                nbt = self.open()
            except Exception as exc:
                raise RuntimeError('%s\nThis try changed nothing on your car.' % said(exc))
            try:
                result = job(nbt)
                car = read_car(nbt)
            except Exception as exc:
                transport, words = nbt.client.get_transport(), said(exc)
                if not (transport and transport.is_active()):
                    self.log(words)
                    words = LOST
                elif words.startswith('Timeout: '):
                    self.log(words)
                    words = SILENT
                nbt.close()
                now = self.look_again()
                state = left(before, now)
                text = words if state in words or 'Nothing was changed.' in words else words + '\n' + state
                raise RuntimeError(text + ('\nNext: check the cable, then try again.' if 'Next: ' not in text and
                                           words in (LOST, SILENT) else ''))
            finally:
                nbt.close()
            self.events.put(lambda: setattr(self, 'car', car))
            return result
        return run

    def look_again(self):
        """What is on the car after something went wrong, or None. Only reads."""
        if not answers(*self.login[:2]):
            return None
        try:
            nbt = self.open()
            try:
                car = read_car(nbt)
            finally:
                nbt.close()
        except Exception:
            return None
        self.events.put(lambda: setattr(self, 'car', car))
        return car

    # --- the steps
    def show_needs(self):
        if self.needs and self.needs.winfo_exists():
            self.needs.lift()
            return
        px, fonts = self.px, self.fonts
        self.needs = window = self.popup('What do I need?')
        page = self.tk.Frame(window, background=UI['page'], padx=px(28), pady=px(16))
        page.pack()
        page.columnconfigure(1, minsize=px(560))

        def text(line, font, colour, **more):
            return self.tk.Label(page, text=line, font=fonts[font], background=UI['page'], foreground=UI[colour],
                                 anchor='w', justify='left', padx=0, pady=0, wraplength=px(560), **more)
        row = 0
        for heading, items in NEEDS:
            text(heading, 'title', 'text').grid(row=row, column=0, columnspan=2, sticky='w', pady=(px(8), px(4)))
            row += 1
            for what, more in items:
                self.tk.Frame(page, background=UI['lit'], width=px(6), height=px(6)).grid(
                    row=row, column=0, sticky='nw', padx=(px(2), px(12)), pady=(px(7), 0))
                text(what, 'bold', 'text').grid(row=row, column=1, sticky='w')
                if more:
                    text(more, 'base', 'soft').grid(row=row + 1, column=1, sticky='w')
                self.tk.Frame(page, background=UI['page'], height=px(6)).grid(row=row + 2, column=1)
                row += 3
        low = self.tk.Frame(page, background=UI['page'])
        low.grid(row=row, column=1, sticky='w')
        self.ttk.Button(low, text='What is tested?', style='Page.TButton', command=self.show_tested).pack(side='left')
        self.ttk.Button(low, text='License and credits', style='Page.TButton', command=self.show_license).pack(
            side='left', padx=(px(8), 0))
        self.ttk.Button(page, text='Close', style='Page.TButton', command=window.destroy).grid(
            row=row, column=1, sticky='e')
        self.place(window)

    def show_tested(self):
        window, px = self.popup('What is tested?'), self.px
        page = self.tk.Frame(window, background=UI['page'], padx=px(28), pady=px(20))
        page.pack()

        def text(row, column, line, font, colour, **more):
            self.tk.Label(page, text=line, font=self.fonts[font], background=UI['page'], foreground=UI[colour], anchor='w',
                          justify='left', padx=0).grid(row=row, column=column, sticky='w', pady=px(3), **more)
        text(0, 0, '%s %s' % (TITLE, VERSION), 'title', 'text', columnspan=2)
        for row, (what, state) in enumerate(TESTED, 1):
            text(row, 0, what, 'base', 'soft')
            text(row, 1, TESTED_WORDS[state], 'bold', {'yes': 'ok', 'others': 'soft', 'no': 'bad'}[state], padx=(px(24), 0))
        text(len(TESTED) + 1, 0, 'Everything is also tried on a pretend car before each version of this app.', 'small',
             'muted', columnspan=2)
        self.ttk.Button(page, text='Close', style='Page.TButton', command=window.destroy).grid(
            row=len(TESTED) + 2, column=1, sticky='e', pady=(px(12), 0))
        self.place(window)

    def show_check(self):
        """Which screen has the car, and does it work: the owner reads a line off iDrive, cars.look_up() answers."""
        if self.checking and self.checking.winfo_exists():
            self.checking.lift()
            return
        tk, px, fonts = self.tk, self.px, self.fonts
        self.checking = window = self.popup('Does it work in my car?')
        page = tk.Frame(window, background=UI['page'], padx=px(28), pady=px(20))
        page.pack()

        def text(line, font, colour, gap=0, **more):
            label = tk.Label(page, text=line, font=fonts[font], background=UI['page'], foreground=UI[colour], anchor='w',
                             justify='left', padx=0, wraplength=px(560), **more)
            label.pack(fill='x', pady=(px(gap), 0))
            return label
        text('Look it up in the car', 'title', 'text')
        text('Ignition on, then on the iDrive screen:', 'base', 'soft', 4)
        text(cars.WHERE, 'bold', 'text', 2)
        text('Type the last line of that page here, or the map name:', 'base', 'soft', 10)
        said = tk.StringVar(window)
        entry = self.ttk.Entry(page, textvariable=said, font=fonts['lead'], style='Page.TEntry')
        entry.pack(fill='x', pady=(px(6), 0))
        title = text(' ', 'title', 'text', 12)
        more = text(' ', 'base', 'soft', 2, height=4)
        more.configure(anchor='nw')

        def show(*_):
            answer = cars.look_up(said.get())
            colour = {True: 'ok', False: 'bad', None: 'text'}[answer.good]
            title.configure(text=answer.title or 'For example: NBT_O16255A', foreground=UI[colour if answer.title else 'muted'])
            more.configure(text=answer.text)
        said.trace_add('write', show)
        show()
        tk.Frame(page, background=UI['line'], height=1).pack(fill='x', pady=(px(8), px(4)))
        text('Which screen is it?', 'step', 'text', 4)
        for key, name, years, look, there, _ in cars.FAMILIES:
            row = tk.Frame(page, background=UI['page'])
            row.pack(fill='x', pady=(px(8), 0))
            row.columnconfigure(1, weight=1)
            for column, line, font, colour in ((0, name, 'bold', 'ok' if key == 'nbt' else 'text'), (1, years, 'base', 'muted')):
                tk.Label(row, text=line, font=fonts[font], background=UI['page'], foreground=UI[colour], anchor='w',
                         padx=0).grid(row=0, column=column, sticky='w', padx=(0, px(10)))
            tk.Label(row, text='%s %s' % (look, there), font=fonts['base'], background=UI['page'], foreground=UI['soft'],
                     anchor='w', justify='left', padx=0, wraplength=px(560)).grid(row=1, column=0, columnspan=2, sticky='w')
        low = tk.Frame(page, background=UI['page'])
        low.pack(fill='x', pady=(px(16), 0))
        self.ttk.Button(low, text='More about each kind', style='Page.TButton',
                        command=lambda: self.browse(HOME + '/blob/main/docs/COMPATIBILITY.md')).pack(side='left')
        self.ttk.Button(low, text='Close', style='Page.TButton', command=window.destroy).pack(side='right')
        self.place(window)
        entry.focus_set()

    def show_home(self):
        """The USB stick, what the app starts with."""
        self.side.grid_remove()
        self.screen.grid_remove()
        self.sticking.frame.grid(row=0, column=0, columnspan=2, sticky='nsew')
        self.least(self.px(self.sticking.WIDE + 80), self.px(600))

    def show_cable(self):
        self.sticking.frame.grid_remove()
        self.side.grid()
        self.screen.grid()
        self.least(*self.cable_size)

    def least(self, wide, high):
        """The smallest size of the window, never more than the screen has."""
        root = self.root
        wide, high = min(wide, root.winfo_screenwidth()), min(high, root.winfo_screenheight() - self.px(80))
        root.minsize(wide, high)
        root.update_idletasks()
        seen = root.winfo_viewable()
        now = (root.winfo_width(), root.winfo_height()) if seen else self.size      # not shown yet: Tk does not know it
        if now[0] < wide or now[1] < high:
            self.size = wide, high = max(wide, now[0]), max(high, now[1])
            root.geometry('%dx%d' % self.size)
            screen = seen and free_screen(root)
            if screen:                      # larger than before: not out of the screen
                (left, top, right, bottom), more_w, more_h = screen
                x, y = min(root.winfo_x(), right - wide - more_w), min(root.winfo_y(), bottom - high - more_h)
                if (x, y) != (root.winfo_x(), root.winfo_y()):
                    root.geometry('+%d+%d' % (max(left, x), max(top, y)))

    def show_license(self):
        window, px = self.popup('License and credits'), self.px
        page = self.tk.Frame(window, background=UI['page'], padx=px(28), pady=px(22))
        page.pack()
        self.tk.Label(page, text=LICENSE, font=self.fonts['base'], background=UI['page'], foreground=UI['soft'],
                      wraplength=px(500), justify='left', anchor='w', padx=0).pack(fill='x', pady=(0, px(14)))
        self.ttk.Button(page, text='Full texts', style='Page.TButton', command=self.show_texts).pack(side='left')
        self.ttk.Button(page, text='Close', style='Page.TButton', command=window.destroy).pack(side='right')
        self.place(window)

    def show_texts(self):
        """The license and the notices, which come with the app."""
        window, px = self.popup('License and notices'), self.px
        window.columnconfigure(0, weight=1)
        page = self.tk.Text(window, width=100, height=26, wrap='word', font=self.fonts['log'], relief='flat', borderwidth=0,
                            highlightthickness=0, padx=px(16), pady=px(12), background=UI['page'], foreground=UI['soft'],
                            selectbackground=UI['accent'], selectforeground=UI['on_accent'])
        page.grid(row=0, column=0, sticky='nsew')
        page.insert('1.0', full_texts())
        page.configure(state='disabled')
        scroll = self.ttk.Scrollbar(window, style='Page.Vertical.TScrollbar', command=page.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        page.configure(yscrollcommand=scroll.set)
        self.place(window)

    def do_download(self):
        again = self.broken

        def done(result):
            self.release, self.broken = result[:2], None
            if not again:                       # else it is the one chosen before
                self.picked = self.went_back = False
            self.set_status(0, 'Ready: %s (%s)' % (result[1], 'downloaded again' if again else result[2]))
            if self.car:
                self.set_status(2, 'Ready to install.')
            self.message.configure(text='%s is on this laptop.\n%s%s' % (result[1], self.then(), self.too_new()))
            self.tell_app()

        def job():
            result = get_tagged(again, self.log, self.receiving) if again else get_latest(self.log, self.receiving)
            self.app_out = newer_app()
            return result
        self.set_status(0, 'Getting %s again ...' % again.lstrip('v') if again else 'Looking for the version ...')
        self.work(0, job, done)

    def do_connect(self):
        if self.busy:           # Enter in the password box while a job runs: it still needs the login
            return
        password = self.password.get()
        self.car = self.login = None

        def job():
            self.say(1, 'Looking for the car ...')
            host, port = find_car(self.log, self.hosts, self.ports)
            if not password:
                raise InstallError('Found the head unit at %s. Now type its password and click again.' % host)
            self.say(1, 'Found it at %s. Logging in ...' % host)
            try:
                nbt = engine.Nbt(host, port, 'root', password=password, log=self.log)
            except InstallError as exc:
                if 'Login failed' in str(exc) or 'Anmeldung' in str(exc):
                    raise InstallError('%s\nOften it is ts&SK412.' % exc)
                raise
            try:
                return (host, port, password), read_car(nbt)
            finally:
                nbt.close()

        def done(result):
            self.login, self.car = result
            self.set_status(1, describe(self.car))
            self.set_status(2, 'Do step 1 first.' if not self.release else
                            'Ready to install.' if not self.up_to_date() else 'Your car is up to date.')
            self.message.configure(text='%s\n%s' % (describe(self.car), self.then()))
        self.work(1, job, done)

    def do_install(self):
        if not self.release:
            self.need(0, 'There is no version on this computer to install yet. Download one first.')
            return
        if not self.car:
            self.need(1, 'Connect to your car first, then install. ENET cable in, ignition on, password typed.')
            return
        try:
            use_release(self.release[0])        # still in one piece, and the one the engine installs
        except Damaged as exc:
            self.need_again(self.release[0], exc)
            return
        car, version = self.car, self.release[1]
        again, new = version in car['versions'].values(), newer_installer(self.release[0])
        waiting = car['versions'].get(car['selected']) if car['running'] not in (None, car['selected']) else None
        old = version_key(version) < STICK_SINCE
        if not self.ask('Install %s%s?' % (version, ' again' if again else ''),
                        ('This is an old version, the cable gets nothing newer. After it, a USB stick may not be able to update '
                         'this car. Better: cancel, and use a USB stick. That gets the newest version.\n\n' if old else '') +
                        '- Battery charged, ignition on.\n'
                        '- This is an original NBT (the map name has NEXT in it).\n'
                        '- You accept that this is experimental and at your own risk.' + (
                            '\n- It replaces %s, which is waiting for a restart.' % waiting
                            if waiting and waiting != version else '') + (
                            '\n\nThis version is newer than this app, which may not install it right. Safer: cancel and '
                            'get a newer Easy AACP, or use valinet\'s own installer.' if new else ''),
                        'Install anyway' if new else 'Install the old version' if old else 'Install', careful=new or old):
            return
        total = len(engine.load_manifest()['files'])
        count, stages = [0], Stages()

        def log(text):
            self.log(text)
            stages.log(str(text))
            if str(text).startswith(('  write ', '  same  ')):
                count[0] += 1
                self.progress(min(1.0, count[0] / total))
                self.say(2, 'Copying file %d of %d. Leave the cable in.' % (min(count[0], total), total))

        def done(result):
            self.bar.set(1.0)
            self.went_back = False
            self.set_status(1, describe(self.car))
            self.set_status(2, 'Done. The old version is still there if you want it back.'
                            if previous_slot(self.car) else 'Done.')
            self.set_status(3, 'Now restart iDrive.')
            self.message.configure(text='%s is on the car, but does not run yet.\n%s' % (
                self.release[1], self.then() if self.car['off'] else 'Next: restart iDrive.'))
        self.set_status(2, 'Starting ...')
        self.work(2, self.with_car(lambda nbt: install_version(nbt, log), stages.left), done)

    def restart_only(self):
        """A restart with no version of this project to wait for: not connected (then through the car's gateway, without
        a password), or nothing installed."""
        login = self.login if self.car else None
        if not self.ask('Restart iDrive?', 'It is gone for a minute or two.' + (
                '' if login else '\n\nYou are not connected. If you installed a version in the last few minutes, cancel '
                'and connect first (step 2): a restart during its 2-minute check can make the car go back to the version '
                'before.'), 'Restart'):
            return

        def job():
            nbt = self.open() if login else None
            try:
                engine.reboot(nbt, self.log, host=login[0] if login else (self.hosts or [engine.DEFAULT_HOST])[0])
            finally:
                if nbt:
                    nbt.close()
        self.message.configure(text='Sending the restart. Leave the cable in.')
        self.work(3, job, lambda result: self.set_status(3, 'Restart sent. iDrive is back in a minute or two.'),
                  ('Restarting', 'Restart sent', 'Restart not sent'))

    def do_restart(self):
        if not (self.car and self.car['versions']):
            self.restart_only()
            return
        if not self.ask('Restart iDrive?', '- The new version checks itself for 2 minutes after that.\n'
                        '- Leave the ignition on and do not lock the car until this window says it is done.', 'Restart'):
            return
        password = self.login[2]

        def connect():
            host, port = find_car(lambda text: None, self.hosts, self.ports)
            return engine.Nbt(host, port, 'root', password=password, log=lambda text: None)

        def job():
            try:
                nbt = self.open()
            except Exception as exc:
                raise RuntimeError('%s\nThe restart was not sent.' % said(exc))
            try:
                engine.reboot(nbt, self.log, host=self.login[0])
            finally:
                nbt.close()
            self.waiting(3, 'Restart sent. Leave the cable in and the ignition on.')
            try:
                version = wait_until_good(connect, lambda text: self.waiting(3, text))
            except SwitchedOff as exc:
                return exc, exc.car
            except RuntimeError:
                self.look_again()               # what is on the car now, for the next step
                raise
            car = self.look_again()
            if not car:
                raise Trouble('%s runs and passed its check, only the connection was lost after it.\nNext: connect again '
                              'if you want to change something.' % version, 1, 'Connection lost')
            return version, car

        def done(result):
            version, self.car = result
            self.set_status(1, describe(self.car))
            if isinstance(version, SwitchedOff):
                self.show_state(version.title, step=3)
                self.set_status(3, str(version))
                return
            self.set_status(3, 'All good, %s is running. Plug in the phone; hold BACK to open CarPlay / Android Auto. '
                               'The first connection can take 3 minutes.' % version)
        self.set_status(3, 'Restarting ...')
        self.work(3, job, done)

    # --- under the steps
    def do_options(self):
        if self.lacks_version('Connect to your car first, then change the cluster and HUD settings.'):
            return
        self.message.configure(text='Reading what the installed version can do.')
        self.work(3, self.with_car(read_options), self.show_options,
                  ('Reading settings', 'Settings', 'Settings not read'))

    def show_options(self, result):
        known, on = result
        self.show_next()
        window, px = self.popup('Cluster and HUD'), self.px
        frame = self.ttk.Frame(window, padding=px(20))
        frame.pack()
        self.ttk.Label(frame, text='Which instrument cluster?', style='Step.TLabel').pack(anchor='w')
        cluster = self.tk.StringVar(value=next((n for n, _ in CLUSTERS if n and n in on), ''))
        for name, text in CLUSTERS:
            if not name or name in known:
                self.ttk.Radiobutton(frame, text=text, value=name, variable=cluster).pack(anchor='w')
        self.ttk.Label(frame, text='Head-up display', style='Step.TLabel').pack(anchor='w', pady=(px(14), 0))
        ticks = {}
        for name, text in OPTIONS:
            if name in known:
                ticks[name] = self.tk.BooleanVar(value=name in on)
                self.ttk.Checkbutton(frame, text=text, variable=ticks[name]).pack(anchor='w')
        if not ticks:
            self.ttk.Label(frame, text='The installed version has no HUD options here.').pack(anchor='w')
        self.ttk.Label(frame, style='Mute.TLabel', wraplength=px(420), justify='left',
                       text='Only what the installed version supports is listed. Everything else is in iDrive under '
                            'CarPlay / Android Auto > OPTION > Settings.').pack(anchor='w', pady=(px(12), px(10)))

        def save():
            wanted = {name for name, tick in ticks.items() if tick.get()} | ({cluster.get()} - {''})
            window.destroy()
            self.work(3, self.with_car(lambda nbt: write_options(nbt, self.log, wanted), left_options),
                      lambda changed: self.set_status(3, 'Saved. Restart iDrive to use it.' if changed
                                                      else 'Nothing changed.'),
                      ('Saving settings', 'Settings saved', 'Settings not saved'))
        self.ttk.Button(frame, text='Save', command=save, style='Accent.TButton').pack(anchor='e')
        self.place(window)

    def do_back(self):
        if self.lacks_version('Connect to your car first, then go back to the previous version.'):
            return
        slot = previous_slot(self.car)
        if not slot:
            self.show_state('No previous version', message='Only one version is on the car. After the next update you can '
                                                           'go back to this one.')
            return
        if self.ask('Go back to %s?' % self.car['versions'][slot],
                    'The version you have now stays on the head unit too.', 'Go back'):
            def done(version):
                self.went_back = True
                self.set_status(1, describe(self.car))
                self.set_status(2, 'You went back. Install the newer one again whenever you like.')
                self.set_status(3, 'Restart iDrive to go back to %s.' % version)
            self.work(3, self.with_car(lambda nbt: go_back(nbt, self.log), left_back), done,
                      ('Going back', 'Ready to go back', 'Not changed'))

    def do_logs(self):
        if not self.car:
            self.need(1, 'Connect to your car first, then save its logs.')
            return
        target = self.files.asksaveasfilename(defaultextension='.zip',
                                              initialfile='nbt-aa-logs-%s.zip' % time.strftime('%Y%m%d-%H%M%S'))
        if target:
            self.work(3, self.with_car(lambda nbt: engine.save_logs(nbt, self.log, target)),
                      lambda result: self.message.configure(text='They can hold private things (street names, phone '
                                                                'names): look before you post them.'),
                      ('Saving logs', 'Logs saved', 'Logs not saved'))

    def do_uninstall(self):
        if not (self.car and self.car['broken']) and self.lacks_version('Connect to your car first, then uninstall.'):
            return
        if self.ask('Uninstall?', 'This removes CarPlay / Android Auto and all its settings from the head unit.',
                    'Uninstall', careful=True):
            def done(result):
                self.set_status(1, describe(self.car))
                self.set_status(3, 'Removed. Now click "Restart iDrive": it is gone from the screen after that.')
            self.work(3, self.with_car(lambda nbt: engine.uninstall(nbt, self.log), left_uninstall), done,
                      ('Removing', 'Removed', 'Not removed'))

    def do_unlock(self):
        if self.unlocking and self.unlocking.alive():
            self.unlocking.window.lift()
        else:
            self.unlocking = Unlock(self)


def main():
    if engine.paramiko is None:
        sys.exit(engine.tr('no_paramiko'))
    own_button()
    app = App()
    if '--installed' in sys.argv:       # the installer of the Windows app has just finished
        in_front(app.root)
    app.root.mainloop()


if __name__ == '__main__':
    main()
