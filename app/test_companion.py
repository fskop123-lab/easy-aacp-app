"""What the Easy AACP knows and makes without a car: python app/test_companion.py   (needs paramiko)

The compatibility answers (cars.py), a newer version of the app, what a USB stick has to be, the session log, and the check for
new releases of valinet (check_upstream.py).
"""
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path, PureWindowsPath

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cars  # noqa: E402
import check_upstream  # noqa: E402
import easy_aacp as easy  # noqa: E402
from test_easy_aacp import BOOT_OLD, FAILED, check, fails, made_up_release, offline  # noqa: E402

HERE = Path(__file__).resolve().parent


def test_cars():
    wanted = {
        'NBT_O16255A': ('nbt', True, 'Yes'), ' nbt_l15184a ': ('nbt', True, 'Yes'), 'NBT L15184A': ('nbt', True, 'Yes'),
        'NBT\\_O16255A': ('nbt', True, 'Yes'), 'Road Map EUROPE Next 2022-1 NBT_O16255A': ('nbt', True, 'Yes'),
        'NBT_J14275A': ('nbt', True, 'Most likely'), 'NBT_C12341I': ('nbt', True, 'Partly'), 'NBT_E12999I': ('nbt', True, 'Partly'),
        'Road Map EUROPE EAST Next 2022-1': ('nbt', True, 'Right screen'), 'HU_NBT': ('nbt', None, 'Most likely an NBT'),
        'NBT Evolution': ('evo', False, ''), 'NBT EVOLUTION 2017': ('evo', False, ''), 'NBT 2': ('evo', False, ''), 'NBT-2': ('evo', False, ''),
        'NBT2': ('evo', False, ''), 'HU_NBT2': ('evo', False, ''), 'NBT i-Drive 6': ('evo', False, ''), 'NBT iDrive v6': ('evo', False, ''),
        'NBT 2016': ('nbt', None, ''), 'NBT_016255A': ('nbt', True, 'Yes, this works'), '016255A': ('nbt', None, 'Does the line'),
        'NBT_Z19001A': ('', None, 'Not rec'), 'hello': ('', None, 'Not rec'), 'F10': ('', None, 'Not rec'), '': ('', None, ''),
        # the same number without what stands before it: could be another head unit
        'O16255A': ('nbt', None, 'Does the line'), 'Z19001A': ('nbt', None, 'Does the line'),
        # everything else is never a yes
        'NBTevo_P17502I': ('evo', False, ''), 'NBTEVO_O16255A': ('evo', False, ''), 'Road Map Europe EVO 2022-1': ('evo', False, ''),
        'Road Map Europe PREMIUM 2020': ('cic', False, ''), 'CIC': ('cic', False, ''), 'Road Map Europe MOTION 2019': ('other', False, 'This looks like the small CIC'),
        'iDrive 4': ('nbt', None, 'Most likely an NBT'), 'ID4': ('nbt', None, ''), 'NBTevo ID4': ('evo', False, ''),
        'ID3': ('cic', False, ''), 'iDrive 3': ('cic', False, ''), 'CIC MID': ('other', False, ''), 'iDrive 7': ('other', False, ''),
        'Road Map Europe WAY 2024-1': ('other', False, 'This looks like an EntryNav2'), 'NBTevo_Y21432J': ('evo', False, ''),
        'Road Map Europe LIVE 2023': ('other', False, ''), 'CCC': ('other', False, ''), 'M-ASK': ('other', False, ''),
        'Road Map Europe ROUTE 2020': ('other', False, 'This looks like an EntryNav'), 'EntryNav2': ('other', False, ''), 'ID6': ('evo', False, ''),
    }
    wrong = [(said, cars.look_up(said)) for said, (key, good, title) in wanted.items()
             if cars.look_up(said)[:2] != (key, good) or not cars.look_up(said).title.startswith(title)]
    check(not wrong, 'cars: %d answers %s' % (len(wanted), wrong))
    check('Legacy (F6)' in cars.look_up('NBT_B13322A').text and 'Legacy' not in cars.look_up('NBT_O16255A').text,
          'cars: the sound setting only where owners needed it')
    check(all(re.fullmatch(r'[A-Z]\d{5}[A-Z]', v) for v in cars.NBT) and [f[0] for f in cars.FAMILIES] == ['nbt', 'cic', 'evo', 'other'],
          'cars: the table is in order')


def test_app_versions():
    keys = [easy.app_key(v) for v in ('1.0-beta1', '1.0-beta2', '1.0-beta10', '1.0', '1.0.1', '1.1-beta1', '1.1', '2.0')]
    check(None not in keys and keys == sorted(keys) and easy.app_key('nonsense') is None, 'app: versions in order')
    check(easy.app_key(easy.VERSION) is not None, 'app: its own version is one of them')
    import build_msi
    keys = [tuple(map(int, build_msi.numbers(v).split('.'))) for v in ('1.0-beta8', '1.0-beta9', '1.0-beta10', '1.0', '1.0.1-beta1', '1.0.1', '1.1-beta1', '2.0')]
    check(keys == sorted(set(keys)) and build_msi.numbers(build_msi.version()), 'windows: the versions are in order for Windows too')
    check(build_msi.APP_ID == easy.APP_ID, 'windows: the shortcuts and the window have the same id')
    start = (Path(easy.__file__).parent / 'windows_start.py').read_text(encoding='utf-8')       # it runs on Windows only
    check("STILL_OPEN = r'%s'" % build_msi.STILL_OPEN in start, 'windows: the installer looks where the app says that it is still open')

    def page(*tags, **more):
        return lambda url, *a: json.dumps([dict({'tag_name': t}, **more) for t in tags]).encode()
    check(easy.newer_app(page('v9.0', 'v9.1-beta1', 'v2026.12.24.150-aaaa', 'vX')) == '9.1-beta1', 'app: a newer one is seen')
    check(easy.newer_app(page('v' + easy.VERSION, 'v0.9')) is None and easy.newer_app(page()) is None, 'app: this one is the newest')
    check(easy.newer_app(page('v9.0', draft=True)) is None, 'app: a draft is not out')
    check(easy.newer_app(offline) is None and easy.newer_app(lambda url: b'<html>') is None, 'app: no internet, no word about it')
    check(easy.recommended([{'tag_name': 'b', 'prerelease': True}, {'tag_name': 'a'}])['tag_name'] == 'a'
          and easy.recommended([{'tag_name': 'b', 'prerelease': True}])['tag_name'] == 'b', 'versions: a test version only when there is no other')


def test_stick():
    stick = Path(tempfile.mkdtemp(prefix='easy-stick-'))
    (stick / 'holiday.jpg').write_bytes(b'x')
    check(fails(lambda: easy.check_stick(stick), 'That is a folder'), 'stick: a folder is refused')
    check(fails(lambda: easy.check_stick(stick / 'gone'), 'cannot be opened'), 'stick: pulled out')
    check(fails(lambda: easy.check_stick(Path(stick.anchor) if os.name != 'nt' else os.environ['SystemDrive'] + '\\'),
                'drive of this computer'), 'stick: the drive of this computer is refused')
    if os.name == 'nt':
        check(easy.drive_kind(os.environ['SystemDrive'] + '\\') == (3, 'NTFS'), 'stick: Windows tells what a drive is')
    real, system, kind = os.path.ismount, os.environ.get('SystemDrive'), easy.drive_kind
    os.path.ismount, os.environ['SystemDrive'] = lambda path: True, 'Q:'        # as if it were another drive
    try:
        for told, word in (((3, 'NTFS'), 'drive of this computer'), ((4, ''), 'network drive'), ((2, 'EXFAT'), 'needs FAT32'), ((2, 'NTFS'), 'needs FAT32')):
            easy.drive_kind = lambda drive, told=told: told
            check(fails(lambda: easy.check_stick(stick), word), 'stick: refused, %s %s' % told)
        easy.drive_kind = lambda drive: (2, 'FAT32')
        listdir, os.listdir = os.listdir, lambda path: (_ for _ in ()).throw(PermissionError(13, 'no'))
        try:
            check(fails(lambda: easy.check_stick(stick), 'could not be read'), 'stick: cannot be read')
        finally:
            os.listdir = listdir
        check(easy.check_stick(stick) == (stick, ['holiday.jpg']), 'stick: a FAT32 one is good, nothing on it is touched')
    finally:
        os.path.ismount, easy.drive_kind = real, kind
        if system:
            os.environ['SystemDrive'] = system
        else:
            del os.environ['SystemDrive']


def test_log():
    folder = Path(tempfile.mkdtemp(prefix='easy-log-'))
    easy.SessionLog(folder).write('first')
    second = easy.SessionLog(folder)
    second.write('second')
    check('second' in second.path.read_text() and 'first' in (folder / 'session-before.log').read_text(), 'log: this session and the one before')
    (folder / 'a file').write_text('')
    easy.SessionLog(folder / 'a file').write('nowhere')
    check(True, 'log: no place for it is no error')
    check('PolyForm Noncommercial' in easy.full_texts() and '# Notices' in easy.full_texts(), 'license: the full texts are there')


def test_upstream():
    def valinet(tag, script=None, extra=None, prerelease=False, manifest=True):
        data = made_up_release(None, tag, BOOT_OLD, script)
        if extra or not manifest:
            old, out = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
            with zipfile.ZipFile(out, 'w') as new:
                for name in old.namelist():
                    content = old.read(name)
                    if name.endswith('manifest.json'):
                        if not manifest:
                            continue
                        told = json.loads(content)
                        told['files'].append({'source': 'x', 'target': extra, 'mode': '644', 'sha256': ''})
                        content = json.dumps(told)
                    new.writestr(name, content)
            data = out.getvalue()
        before = made_up_release(None, 'v2026.12.13.1-aaaa', BOOT_OLD)
        page = [{'tag_name': t, 'prerelease': prerelease and t == tag, 'published_at': '2026-12-24T00:00:00Z',
                 'assets': [{'name': 'NBT-%s-python.zip' % t}]} for t in (tag, 'v2026.12.13.1-aaaa')]
        return lambda url, *a: json.dumps(page).encode() if url == easy.RELEASES else data if tag in url else before
    title, report = check_upstream.look(valinet('v2026.12.14.48-bbbb'))
    check(title is None and 'Nothing to do' in report, 'upstream: a release the app can install')
    title, report = check_upstream.look(valinet('v2027.1.5.1-cccc', script=b'new'))
    check('stops at 2026.12.14.48' in title and 'v2027.1.5.1' in report and '**new**' in report and 'v2026.12.13.1' in report, 'upstream: a new installer needs a look')
    check(check_upstream.look(valinet('v2027.1.6.1-cccc', script=b'newer'))[0] == title, 'upstream: the next release makes no second issue')
    title, report = check_upstream.look(valinet('v2027.1.5.1-cccc', script=b'new', prerelease=True))
    check(title is None and 'v2027.1.5.1' not in report and 'v2026.12.13.1' in report, 'upstream: a test version is no reason for an issue')
    title, report = check_upstream.look(valinet('v2027.1.5.1-cccc'))
    check(title and 'raising `NEWEST`' in report, 'upstream: only the number has to be raised')
    title, report = check_upstream.look(valinet('v2026.12.14.48-bbbb', extra='/var/opt/sys/srm.cfg'))
    check(title and '/var/opt/sys/srm.cfg' in report, 'upstream: files for other places are named')

    title, report = check_upstream.look(valinet('v2027.1.6.1-dddd', manifest=False))
    check(title and 'packed in a new way' in title and 'v2026.12.13.1' in report, 'upstream: packed in a new way, said and no crash')


def releases_page(*releases, broken=()):
    """A stand-in for fetch(): (tag, zip, test version or not) on GitHub, newest first. .asked: what was downloaded.
    broken: tags whose download breaks off."""
    data = {tag: content for tag, content, _ in releases}

    def fetch(url, *a):
        entry = lambda tag, test: {'tag_name': tag, 'prerelease': test, 'assets': [{'name': 'NBT-%s-python.zip' % tag}]}
        if url == easy.RELEASES:
            return json.dumps([entry(tag, test) for tag, _, test in releases]).encode()
        tag = url[len(easy.DOWNLOADS):].split('/')[0] if url.startswith(easy.DOWNLOADS) else url[len(easy.TAGGED):]
        if url == easy.TAGGED + tag:
            return json.dumps(entry(tag, False)).encode()
        if url.endswith('SHA256SUMS.txt'):
            return ('%s *NBT-%s-python.zip\n' % (hashlib.sha256(data[tag]).hexdigest(), tag)).encode()
        if tag in broken:
            raise ConnectionResetError('gone')
        fetch.asked.append(tag)
        return data[tag]
    fetch.asked = []
    return fetch


def test_stick_release():
    """Which release goes on an NBT stick: the newest normal one that makes sticks the way our copy does."""
    import usb_stick as usb
    ours = Path(usb.v150.__file__).read_bytes()
    check(usb.stick_code(ours) == usb.STICK_CODE, 'stick release: STICK_CODE is of our copy %s' % usb.stick_code(ours))
    check(usb.stick_code(ours.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')) == usb.STICK_CODE
          and usb.stick_code(ours + b'\nNEW_TEXT = 1\n') == usb.STICK_CODE, 'stick release: other parts of the installer may change')
    folded = ours.replace(b'def _swip_regular(', b'def _other(').replace(b'def _entry_target(', b'def _other_2(')
    check(usb.stick_code(folded) not in ('unknown',) + usb.STICK_CODES and usb.stick_code(ours.replace(b'def _entry_target(', b'def _other(')) == 'unknown'
          and usb.STICK_CODE == usb.STICK_CODES[0] and len(set(usb.STICK_CODES)) == len(usb.STICK_CODES), 'stick release: without its two small helpers it has a code of its own')
    changed = [ours.replace(old, new) for old, new in (
        (b"'423/114'", b"'423/115'"), (b"b'uninstall\\n'", b"b'remove\\n'"), (b"rel = 'rt/'", b"rel = 'run/'"), (b"'UPD12345.BIN'", b"'UPD1.BIN'"))]
    changed += [ours + b"\nRT_DIR = '/tmp'\n", ours + b'\ndef staged_entries(*a):\n    return []\n', b'def (', b'', b'\xff', b'\0']
    check(all(c != ours and usb.stick_code(c) not in usb.STICK_CODES for c in changed), 'stick release: any change of what lands in the car is seen')

    good = lambda tag, script=ours: made_up_release(None, tag, BOOT_OLD, script)
    old, first, second, third = usb.NBT_TAG, 'v2026.12.28.180-aaaa', 'v2026.12.29.190-bbbb', 'v2026.12.30.200-cccc'
    engine_dir, new, said = easy.engine.payload_dir, lambda: Path(tempfile.mkdtemp(prefix='easy-cache-')), []
    pick = lambda fetch, cache: easy.get_stick_release(said.append, fetch, cache).name
    cache = new()
    page = releases_page((third, good(third), True), (second, good(second), False), (old, good(old), False))
    check(pick(page, cache) == second and page.asked == [second], 'stick release: the newest one, not the test version')
    check(pick(page, cache) == second and page.asked == [second], 'stick release: downloaded once')
    check(pick(offline, cache) == second and 'already here' in said[-1], 'stick release: without internet the one that is here')
    page = releases_page((third, good(third), False), (second, good(second), False), broken=[third])
    check(pick(page, cache) == second, 'stick release: the download breaks off, the one that is here')
    page = releases_page((third, good(third), False), (second, good(second), True), (old, good(old), False))
    check(pick(page, cache) == third, 'stick release: then the next one')
    page = releases_page((third, good(third), True), (second, good(second), True), (old, good(old), False))
    check(pick(page, cache) == old, 'stick release: taken back by valinet, not used any more')
    check(easy.engine.payload_dir is engine_dir and not easy.downloaded(cache), 'stick release: the steps with the cable do not see it')

    cache = new()
    page = releases_page((third, good(third, changed[0]), False), (second, good(second), False), (old, good(old), False))
    check(pick(page, cache) == second and page.asked == [third, second] and any(third in s and 'does not know yet' in s for s in said), 'stick release: made another way, the one before')
    check(pick(page, cache) == second and page.asked == [third, second], 'stick release: and not downloaded again')
    mark, codes = cache / third / easy.STICK_MARK, usb.STICK_CODES
    mark.write_text('unknown\n')            # as an older version of this app left it
    usb.STICK_CODES = codes + (usb.stick_code(changed[0]),)
    check(pick(page, cache) == third and page.asked == [third, second, third], 'stick release: a newer app looks at it again, and knows it')
    check(pick(page, cache) == third and page.asked == [third, second, third], 'stick release: once')
    usb.STICK_CODES = codes
    page = releases_page(*[(t, good(t, changed[0]), False) for t in (third, second, first)], (old, good(old, b'x'), False))
    check(pick(page, new()) == old, 'stick release: none fits, the one a person looked at')
    for what, change in (('packed another way', lambda told: told.update(layout='other')),
                         ('a file for an unknown place', lambda told: told['files'][0].update(target='/etc/x')),
                         ('no loader', lambda told: told['files'].pop(2))):
        was, out = zipfile.ZipFile(io.BytesIO(good(third))), io.BytesIO()
        with zipfile.ZipFile(out, 'w') as odd:
            for name in was.namelist():
                told = was.read(name)
                if name.endswith('manifest.json'):
                    told = json.loads(told)
                    change(told)
                    told = json.dumps(told)
                odd.writestr(name, told)
        check(pick(releases_page((third, out.getvalue(), False), (old, good(old), False)), new()) == old, 'stick release: ' + what)
    check(pick(releases_page((third, b'no zip', False), (old, good(old), False)), new()) == old, 'stick release: a broken package')
    check(fails(lambda: pick(offline, new()), 'No internet'), 'stick release: nothing here and no internet')
    check(fails(lambda: pick(releases_page((third, good(third), False), broken=[third]), new()), 'The download stopped'), 'stick release: broke off, nothing here')

    title, report = check_upstream.look_usb(releases_page((third, good(third), True), (second, good(second), False), (old, good(old), False)))
    check(title is None and second in report and 'Nothing to do' in report, 'upstream usb: the newest one is used')
    title, report = check_upstream.look_usb(releases_page((third, good(third, changed[0]), False), (second, good(second), False)))
    check(title == 'The USB stick part stays at ' + second and third in report and 'does not know yet' in report, 'upstream usb: says when it is not')
    check(check_upstream.look_usb(releases_page())[0], 'upstream usb: no release at all')


def test_link():
    """A pasted link: what it means, and the version behind it."""
    import urllib.error
    import usb_stick as usb
    one, tag = 'https://github.com/valinet/nbt-aacp', 'v2026.12.28.182-94fa753f'
    for text, wanted in ((one, None), (one + '/', None), (one + '.git', None), (one + '/releases', None), (one + '/releases/latest', None),
                         ('github.com/valinet/nbt-aacp', None), (' <%s/releases/tag/%s?x=1#top>\n' % (one, tag), tag),
                         ('%s/releases/download/%s/NBT-python.zip' % (one, tag), tag), ('https://www.GitHub.com/valinet/nbt-aacp/releases/tag/' + tag, tag)):
        check(easy.read_link(text) == ('valinet/nbt-aacp', wanted), 'link: %s' % text.strip())
    for text in ('', 'x', 'https://example.com/valinet/nbt-aacp', 'https://github.com.example.com/a/b', 'https://github.com@example.com/a/b',
                 'https://api.github.com/a/b', 'https://github.com/valinet', one + '/pull/210', one + '/tree/main', one + '/actions/runs/5',
                 one + '/releases/tag/..', one + '/releases/tag/a%2Fb', one + '/releases/tag/a%5Cb', 'https://github.com/a%2Fb/c', 'https://github.com/a/..', 'https://[x/a/b',
                 one + '/releases/tag/a:b'):
        check(fails(lambda: easy.read_link(text), ''), 'link: refused %r' % text)

    ours = Path(usb.v150.__file__).read_bytes()

    def package(tag, script=ours, loader=b'..NbtAndroidAutoUpdate..'):
        was, out = zipfile.ZipFile(io.BytesIO(made_up_release(None, tag, BOOT_OLD, script or b'x'))), io.BytesIO()
        with zipfile.ZipFile(out, 'w') as new:
            for name in was.namelist():
                data = was.read(name)
                if name.endswith('plugin/libNbtAndroidAuto.so'):
                    data = loader
                if name.endswith('manifest.json'):
                    told = json.loads(data)
                    next(f for f in told['files'] if f['source'].endswith('libNbtAndroidAuto.so'))['sha256'] = hashlib.sha256(loader).hexdigest()
                    data = json.dumps(told)
                if script or not name.endswith('installer.py'):
                    new.writestr(name, data)
        return out.getvalue()

    def page(*releases, sums=True, digest=True):
        """(tag, zip, test version) of somebody/fork on GitHub, newest first."""
        api, files = 'https://api.github.com/repos/somebody/fork/releases', 'https://github.com/somebody/fork/releases/download/'
        entry = lambda tag, data, test: {'tag_name': tag, 'prerelease': test, 'assets': [dict(
            {'name': 'T-%s-python.zip' % tag}, **({'digest': 'sha256:' + (digest if isinstance(digest, str) else hashlib.sha256(data).hexdigest())} if digest else {}))]}

        def fetch(url, *a):
            if url.startswith(api + '?'):
                return json.dumps([entry(*r) for r in releases]).encode()
            for tag, data, test in releases:
                if url == api + '/tags/' + tag:
                    return json.dumps(entry(tag, data, test)).encode()
                if url == files + tag + '/SHA256SUMS.txt' and sums:
                    return ('%s *T-%s-python.zip\n' % (hashlib.sha256(data).hexdigest(), tag)).encode()
                if url == files + tag + '/T-%s-python.zip' % tag:
                    fetch.asked.append(tag)
                    return data
            raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
        fetch.asked = []
        return fetch
    link, new, engine_dir = 'https://github.com/somebody/fork', lambda: Path(tempfile.mkdtemp(prefix='easy-cache-')), easy.engine.payload_dir
    test, good = 'P32-2026.12.27-82cfb25e-test', 'v2026.12.27.174-f564d09d'
    both = lambda **k: page((test, package(test, None), True), (good, package(good), False), **k)
    get = lambda link, fetch, cache=None: easy.get_linked(link, print, None, cache or new(), fetch)
    cache, fetch = new(), both()
    for _ in range(2):
        check(get(link + '/releases/tag/' + test, fetch, cache).name == 'link--somebody--fork--' + test, 'link: a test build without an installer')
    check(fetch.asked == [test], 'link: downloaded once')
    check(get(link, both()).name.endswith(good), 'link: to a project, the newest that is no test version')
    check(get(link, page((test, package(test, None), True))).name.endswith(test), 'link: only test versions there, the newest of them')
    check(get(link + '/releases/tag/' + test, both(sums=False)), "link: no list of checksums, GitHub's own is enough")
    check(fails(lambda: get(link + '/releases/tag/' + test, both(sums=False, digest=False)), ''), 'link: no checksum at all is refused')
    check(fails(lambda: get(link + '/releases/tag/' + test, both(digest='0' * 64)), 'checksum'), 'link: another checksum is refused')
    check(fails(lambda: get(link + '/releases/tag/nothing', both()), 'does not know that version'), 'link: no such version')
    check(fails(lambda: get(link, page()), 'no version for the NBT'), 'link: a project without a package')
    check(fails(lambda: get(link, offline), 'No internet'), 'link: no internet')
    check(fails(lambda: get(link, page((test, b'no zip', False))), 'not a package'), 'link: not a zip')
    check(fails(lambda: get(link, page((good, package(good, ours.replace(b"'423/114'", b"'423/115'")), False))), 'does not know yet'), 'link: sticks made another way')
    check(fails(lambda: get(link, page((good, package(good, b'x', b'old'), False))), 'cannot be installed with a stick'), 'link: a version that cannot install itself')
    renamed = ours.replace(b"'423/114'", b"'423/115'").replace(b'_swip_regular', b'_swip_plain')
    check(renamed.count(b'_swip_plain') and fails(lambda: get(link, page((good, package(good, renamed), False))), 'does not know yet'), 'link: sticks made another way, with other names')
    cache = new()
    first = package(good)
    get(link, page((good, first, False)), cache)
    again = page((good, first, False))
    get(link, again, cache)
    check(again.asked == [], 'link: the same file is not fetched twice')
    changed = io.BytesIO(first)
    with zipfile.ZipFile(changed, 'a') as archive:
        archive.writestr('note.txt', 'repaired')
    again = page((good, changed.getvalue(), False))
    get(link, again, cache)
    check(again.asked == [good], 'link: the maker replaced the file of a release: fetched again')
    for source in ('//192.0.2.1/share/x', '\\\\192.0.2.1\\share\\x', '../../x', 'C:/x', '/x'):
        bad = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(first)) as old, zipfile.ZipFile(bad, 'w') as archive:
            for info in old.infolist():
                data = old.read(info)
                if info.filename.endswith('payload/manifest.json'):
                    listed = json.loads(data)
                    listed['files'][0]['source'] = source
                    data = json.dumps(listed).encode()
                archive.writestr(info.filename, data)
        opened, real = [], Path.read_bytes
        Path.read_bytes = lambda self: opened.append(str(self)) or real(self)
        try:
            refused = fails(lambda: get(link, page((good, bad.getvalue(), False))), 'can trust')
        finally:
            Path.read_bytes = real
        check(refused and not any('192.0.2.1' in name for name in opened), 'link: a file outside of the package is never opened: %s' % source)
    limit, easy.MAX_UNPACKED = easy.MAX_UNPACKED, 10
    check(fails(lambda: get(link, both()), 'too large'), 'link: a package that grows without end')
    easy.MAX_UNPACKED = limit
    unpack, easy.unpack = easy.unpack, lambda *a: (_ for _ in ()).throw(OSError(28, 'No space left on device'))
    check(fails(lambda: get(link, both()), 'could not be saved on this computer'), 'link: a full disk is not called a bad connection')
    easy.unpack = unpack
    later = [{'tag_name': t, 'published_at': when, 'prerelease': False, 'assets': [{'name': 'T-%s-python.zip' % t}]} for t, when in (('v1-old', '2026-12-28T04:44:56Z'), ('v1-new', '2026-12-28T05:00:25Z'))]
    asked, real = [], easy.get_release
    easy.get_release = lambda release, *a: asked.append(release['tag_name']) or (_ for _ in ()).throw(easy.InstallError('stop'))
    fails(lambda: get(link, lambda url, *a, **k: json.dumps(later).encode()), 'stop')
    easy.get_release = real
    check(asked == ['v1-new'], 'link: to a project, the newest by time')
    names = ('NBT-AndroidAuto-Installer-2026.12.28.182-94fa753f-python.zip', 'NBT-AndroidAuto-Python-2026.12.14.zip', 'P34-NBT-AACP-test-DIRTY-python.zip')
    check(all(re.fullmatch(easy.PACKAGE, n) for n in names) and not any(re.fullmatch(easy.PACKAGE, n) for n in (
        'NBT-AndroidAuto-Update-2026.12.28.174-c819959.zip', 'NBT-AndroidAuto-Installer-2026.12.14.exe', 'SHA256SUMS.txt')), 'link: which file of a release')
    check(easy.engine.payload_dir is engine_dir and not easy.downloaded(cache), 'link: the steps with the cable do not see it')
    check(fails(lambda: easy.get_stick_release(print, offline, cache), 'No internet'), 'link: never taken without the link')


def test_every_order():
    """Nothing runs, and any mix of files in the two slots: a version that is known to run is never written over, unless
    both are (then the older one, as always)."""
    kinds = {'empty': (), 'half': ('unproven',), 'crashed': (easy.MAIN_PLUGIN, 'unproven'), 'crashed later': (easy.MAIN_PLUGIN, 'unproven', 'proven'),
             'never ran': (easy.MAIN_PLUGIN,), 'good': (easy.MAIN_PLUGIN, 'proven')}
    real, wrong, count, went = easy.engine.install, [], 0, []
    easy.engine.install = lambda nbt, log, slot=None: went.append(slot)
    try:
        for selected in ('a', 'b', None):
            for info in ('none', 'disabled', None):
                for a in kinds:
                    for b in kinds:
                        files = {'%s/slot-%s/%s' % (easy.RT_DIR, s, name) for s, kind in (('a', a), ('b', b)) for name in kinds[kind]}
                        text = {easy.engine.SLOT_FILE: selected, easy.SLOT_INFO: info and 'running=%s\nselected=none' % info}

                        def run(command, check=True):
                            path = command.split("'")[1]
                            if command.startswith('test -e'):
                                return (0 if path in files else 1), b'', b''
                            return 0, (text[path] or '').encode(), b''
                        easy.install_version(type('Nbt', (), {'run': staticmethod(run)}), print)
                        first = selected or 'a'
                        target = went.pop() or first            # valinet's rule when nothing runs
                        here, count = {'a': a, 'b': b}, count + 1
                        if here[target] == 'good' and not (a == b and target != first):
                            wrong.append((selected, info, a, b, target))
    finally:
        easy.engine.install = real
    check(count == 324 and not wrong, 'install: %d mixes of slots, a good version is never written over %s' % (count, wrong[:3]))


def test_usb():
    """The sticks for installing without the cable, from made-up releases."""
    import tarfile
    import usb_stick as usb
    check(hashlib.sha256(Path(usb.v150.__file__).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
          == '9d9fa7dd40f3136033ea20a3b418ed54217e833fa5d283bd8e0c8e1620500ec0', 'usb: valinet\'s installer of .150 is unchanged')
    # may a stick be formatted: only the question, nothing here formats anything
    mine = ('Q:/', 'OLD', 'exFAT', 5, 16 * 10 ** 9, 7)
    may = lambda there, kind=2, system='C:', stick=mine: easy.not_to_format(stick, there, kind, system)
    large = mine[:4] + (64 * 10 ** 9, 7)
    check(may([mine]) is None, 'format: the stick that was asked about')
    check('not the same' in may([]) and 'not the same' in may([mine[:5] + (8,)]), 'format: pulled out, or another stick with its letter')
    check(all('up to 32 GB' in no for no in (may([mine], 3), may([mine], system='q:'), may([large], stick=large))), 'format: no other drive, not that of Windows, none too large')
    page = easy.UsbStick
    says = {kind: (' '.join('%s %s' % line for line in both[0]), ' '.join('%s %s' % line for line in page.IN_CAR + [page.RESTART[True], page.RESTART[False]] + both[1]))
            for kind, both in page.WHAT.items()}
    check('Port 31' in says['nbt-off'][0] and 'from 2026.12.24 on' in says['nbt-off'][0], 'usb nbt: what the uninstall stick takes along, and when it does nothing')
    check('Hold BACK, then press OPTION Settings, then Reboot. It is under System or Advanced' in says['nbt'][1], 'usb nbt: a restart without the knob')
    check(all('Lock the car' in says[k][1] and '10 to 30 minutes' in says[k][1] and 'take the stick out' in says[k][1] and 'knob' not in says[k][1] for k in says), 'usb nbt: the car has to sleep')
    check('REMOTE_HMI has to be on' in says['nbt'][0] and 'TERMINAL_UI as it is' in says['nbt'][0], 'usb: the coding is named before')
    check('from before 2026.12.24' in says['nbt'][0] and 'About shows its version' in says['nbt'][0] and 'own risk' in says['nbt'][0], 'usb: an old version in the car and the risk are named before')
    check('red box counts down' in says['nbt'][1] and 'Do not switch off before that' in says['nbt'][1], 'usb: the first start must not be cut short')
    check(set(says) == {'nbt', 'nbt-off'} and [s[0] for s in easy.UsbStick.SCREENS if s[0] in says] == ['nbt'], 'usb: only the NBT is offered')
    real, easy.check_stick = easy.check_stick, lambda drive: (Path(drive), os.listdir(drive))
    cache, engine_dir = Path(tempfile.mkdtemp()), easy.engine.payload_dir
    new = lambda: Path(tempfile.mkdtemp(prefix='stick-'))
    old = usb.CIC_CARPLAY, usb.CIC_ANDROID
    try:
        stick = new()
        easy.make_stick('nbt', stick, print, releases_page((usb.NBT_TAG, made_up_release(None, usb.NBT_TAG, BOOT_OLD), False)), cache)
        with tarfile.open(stick / 'UPD12345.BIN') as tar:
            names = [m.name.split('/423/114/')[-1] for m in tar.getmembers()]
            request = tar.extractfile(tar.getmembers()[-1]).read()
        check(names[-1].endswith('NbtAndroidAutoUpdate/request') and request == b'install auto\n', 'usb nbt: the order to install comes last')
        check(all(n.startswith(('opt/hmi/data/rw/NbtAndroidAutoUpdate/', 'opt/hmi/data/rw/Plugins/NbtAndroidAuto/')) for n in names[2:]),
              'usb nbt: only the two folders, no SRM')
        check(easy.engine.payload_dir is engine_dir and not easy.downloaded(cache), 'usb nbt: the steps with the cable do not see that release')
        easy.make_stick('nbt-off', stick, print, None, cache)
        with tarfile.open(stick / 'UPD12345.BIN') as tar:
            check(tar.extractfile(tar.getmembers()[-1]).read() == b'uninstall\n', 'usb nbt: the uninstall')
        (stick / 'UPD54321.BIN').touch()
        check(fails(lambda: easy.make_stick('nbt-off', stick, print, None, cache), 'Another update file'), 'usb nbt: another update on the stick')
        said = easy.in_the_way((str(stick), '', 'FAT32', 10 ** 9, 2 * 10 ** 9, 1))
        check(said and 'old file' in said[0], 'usb nbt: the page sees it before, and offers to format %s' % (said,))
        with tempfile.TemporaryDirectory() as empty:
            look = lambda free: easy.in_the_way((empty, '', 'FAT32', free, 2 * 10 ** 9, 1))
            check(look(10 ** 9) is None and 'full' in look(10 ** 6)[0], 'usb nbt: an empty stick is fine, a full one is not')
            (Path(empty) / 'UPD12345.BIN').write_bytes(b'x')
            check(look(10 ** 9) is None, 'usb nbt: our own file from last time is no reason to format')
            (Path(empty) / 'Disable_AACP.txt').write_bytes(b'')
            check(look(10 ** 9), 'usb nbt: the file that switches CarPlay off is')

        def pack(*files):
            out = io.BytesIO()
            with zipfile.ZipFile(out, 'w') as archive:
                for name in files:
                    archive.writestr(name, name)
            return out.getvalue()
        data = pack('copie_scr.sh', 'CPL/fw/x.bin', 'CPLSET/maxfps.txt')
        usb.CIC_CARPLAY = usb.CIC_CARPLAY[0], hashlib.sha256(data).hexdigest()
        stick, asked = new(), []
        (stick / 'MFI').mkdir()
        (stick / 'CPLSET').mkdir()
        (stick / 'CPLSET' / 'maxfps.txt').write_text('20')
        for _ in range(2):
            easy.make_stick('cic-carplay', stick, print, lambda url, *more: asked.append(url) or data, cache)
        check((stick / 'copie_scr.sh').read_text() == 'copie_scr.sh' and (stick / 'CPL/fw/x.bin').is_file() and len(asked) == 1
              and (stick / 'CPLSET/maxfps.txt').read_text() == '20', 'usb cic: written, downloaded once, own settings kept')
        other = pack('copie_scr.sh', 'AAP/a')
        check(fails(lambda: easy.make_stick('cic-android', new(), print, lambda url: other, cache), 'not the file this app knows'), 'usb cic: another SHA-256')
        usb.CIC_ANDROID = usb.CIC_ANDROID[0], hashlib.sha256(other).hexdigest()
        check(fails(lambda: easy.make_stick('cic-android', stick, print, lambda url: other, cache), 'empty stick')
              and not (stick / 'AAP').exists(), 'usb cic: not next to another install')

        def odd(*files):
            try:
                usb.cic_stick(new(), pack(*files))
            except usb.v150.InstallError as exc:
                return str(exc)
        check('bad name' in odd('copie_scr.sh', '../x') and 'new way' in odd('folder/x'), 'usb cic: odd packages')
        stick = new()
        (stick / 'disable_aacp.txt').touch()
        check(fails(lambda: easy.make_stick('nbt', stick, print, None, cache), 'switch CarPlay off'), 'usb: not on a stick that switches it off')
    finally:
        easy.check_stick, easy.engine.payload_dir = real, engine_dir
        usb.CIC_CARPLAY, usb.CIC_ANDROID = old


def test_private():
    home, easy.Path.home = Path.home, staticmethod(lambda: PureWindowsPath('C:\\Users\\Jan Muster'))
    try:
        for text, wanted in (
                ('saved: C:/Users/Jan Muster/Desktop/x.zip', 'saved: ~/Desktop/x.zip'),
                (r"[Errno 13] no: 'C:\\Users\\Jan Muster\\AppData\\x'", r"[Errno 13] no: '~\\AppData\\x'"),
                (r'in C:\Users\Jan Muster\Downloads', r'in ~\Downloads'), (r'c:\users\JANMUS~1\AppData\Temp', r'~\AppData\Temp'),
                ('E:/UPD45678.part, UPD45678.bin', 'E:/UPD......part, UPD......bin'), ('VIN WBA' + 'FR9C50BC' + '123456', 'VIN (VIN)'),
                (r'C:\Users\Jan Musterfrau\x, C:\Users\Jan Musterfrau', r'~\x, C:\Users\Jan Musterfrau'),
                ('Slot A (2026.12.14.48-be19f03d)\nE:/disable_aacp.txt', 'Slot A (2026.12.14.48-be19f03d)\nE:/disable_aacp.txt')):
            check(easy.private(text) == wanted, 'private: %s' % easy.private(text))
    finally:
        easy.Path.home = home


def test_texts():
    """What the app, the front page and the other pages say has to agree."""
    root = HERE.parent
    front = (root / 'README.md').read_text(encoding='utf-8')
    table = re.findall(r'^\| (.+) \| (%s) \|$' % '|'.join(map(re.escape, easy.TESTED_WORDS.values())), front, re.M)
    check(table == [(what, easy.TESTED_WORDS[state]) for what, state in easy.TESTED], 'texts: "What is tested" is the same on the front page')
    # .exe: the front page follows only when a release with the .msi is public (docs/UPDATING.md)
    check(re.search(r'/releases/latest/download/Easy-AACP\.(msi|exe)\)', front) and '## Help' in front, 'texts: what the app and people look for is there')
    pages = [root / 'README.md', root / 'AGENTS.md', root / 'RELEASE_NOTES.md', *(root / 'docs').glob('*.md')]
    gone = []
    for page in pages:
        for link in re.findall(r'(?:\]\(|src=")([^)"\s]+)', page.read_text(encoding='utf-8')):
            target, _, part = link.partition('#')
            if link.startswith('http') or not target:
                continue
            file = root / target[1:] if target.startswith('/') else page.parent / target
            if not file.exists() or part and '## ' + part.replace('-', ' ') not in file.read_text(encoding='utf-8').lower():
                gone.append((page.name, link))
    check(not gone, 'texts: every link in the repository leads somewhere %s' % gone)
    own = set(re.findall(re.escape(easy.HOME) + r'/blob/main/([\w./-]+)', (HERE / 'easy_aacp.py').read_text(encoding='utf-8')))
    own |= set(re.findall(r"HOME \+ '/blob/main/([\w./-]+)'", (HERE / 'easy_aacp.py').read_text(encoding='utf-8')))
    check(own and all((root / p).is_file() for p in own), 'texts: the pages the app opens are there %s' % sorted(own))
    check('**%d.%d.%d.%d**' % easy.NEWEST in (root / 'docs/UPDATING.md').read_text(encoding='utf-8'), 'texts: UPDATING.md names the release the app stops at')


if __name__ == '__main__':
    for test in (test_cars, test_app_versions, test_stick, test_log, test_upstream, test_stick_release, test_link, test_every_order, test_usb, test_private, test_texts):
        test()
    print('FAILED: %d' % len(FAILED) if FAILED else 'all passed')
    sys.exit(1 if FAILED else 0)
