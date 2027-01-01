#!/usr/bin/env python3
"""The Windows app as one file, Easy-AACP.msi. build_windows.ps1 calls the three parts of this one after the other:

    build_msi.py stage FOLDER        the app as it will be on a PC: Python's own signed pythonw.exe, what the app needs of
                                     Python, the libraries, and our .py files
    build_msi.py check FOLDER        does that run, with nothing from the Python of this PC?
    build_msi.py pack FOLDER FILE    the .msi, which Windows itself installs: for one user, without an administrator

There is no .exe of our own in it: Microsoft Defender took the self-made ones for a virus (beta 6 and 7).
Needs Python 3.12 on Windows: its msilib writes the .msi, and Python 3.13 does not have that any more.
"""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from base64 import urlsafe_b64encode
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(sys.base_prefix)
PYTHON = 'python%d%d' % sys.version_info[:2]
HOME = 'https://github.com/fskop123-lab/easy-aacp-app'
MAKER = 'fskop123-lab'
APP_ID = 'fskop123-lab.EasyAACP'         # the same as in easy_aacp.py (test_companion.py compares them)
STILL_OPEN = r'Software\fskop123-lab\Easy AACP still open'      # the same as in windows_start.py (also compared)
UPGRADE_CODE = '{E6928A7A-9331-464C-ABE3-FD23A4CED880}'      # never change it: by this Windows finds the version before
PARTS = uuid.UUID('1170bef4-1d7e-42ce-aba7-916a7583feba')    # and this: the same file has the same component in every version

NOT_OURS = ('test_*.py', 'build_*.py', 'check_upstream.py', 'stick.py')      # in app/, but not for the Windows app
LIBRARIES = {'paramiko': 'paramiko/', 'cryptography': 'cryptography/', 'bcrypt': 'bcrypt/', 'pynacl': 'nacl/', 'cffi': '_cffi_backend.'}
# only for developers, and named in parts of Python that nobody calls here
NOT_NEEDED = ['doctest', 'pdb', 'pydoc', 'unittest', 'test', 'tkinter.test', 'lib2to3', 'distutils', 'setuptools', 'pip', 'msilib',
              'invoke', 'gssapi', 'sspi', 'sspicon', 'pywintypes', 'cffi', 'pycparser', 'sqlite3', 'curses', 'readline']
# loaded from inside Python, where no import statement shows it
ALWAYS = ['_strptime', 'traceback', 'linecache', 'warnings', 'unicodedata', 'threading', 'copyreg', 'decimal', 'runpy', 'pkgutil',
          'encodings', 'collections.abc', 'importlib.machinery', 'importlib.util', 'zipimport', 'ctypes.wintypes', 'tkinter.ttk',
          'tkinter.filedialog', 'tkinter.messagebox', 'tkinter.font']
DLLS = {'_ssl': ['libssl-3.dll', 'libcrypto-3.dll'], '_hashlib': ['libcrypto-3.dll'], '_ctypes': ['libffi-8.dll'],
        '_tkinter': ['tcl86t.dll', 'tk86t.dll', 'zlib1.dll']}


def version():
    return re.search(r"^VERSION = '([^']+)'", (HERE / 'easy_aacp.py').read_text(encoding='utf-8'), re.M).group(1)


def numbers(text):
    """Windows compares three numbers. 1.0-beta9 is 1.0.9, 1.0 is 1.0.999, 1.0.1-beta2 is 1.0.1002: always in the right order."""
    found = re.fullmatch(r'(\d+)\.(\d+)(?:\.(\d+))?(?:-beta(\d+))?', text)
    first, second, third, beta = (found.group(i) for i in range(1, 5))
    last = int(third or 0) * 1000 + int(beta or 999)
    if int(beta or 0) > 998 or last > 65535 or int(first) > 255 or int(second) > 255:
        raise SystemExit('Windows cannot have a version like %s' % text)
    return '%d.%d.%d' % (int(first), int(second), last)


# --------------------------------------------------------------------------------------------------------------------
# stage
def compiled(source, name):
    """A .pyc of this source: without a path of this PC in it, and good as long as the source is the same."""
    import py_compile
    with tempfile.TemporaryDirectory() as folder:
        made = Path(folder) / 'x.pyc'
        py_compile.compile(str(source), str(made), dfile=name, doraise=True,
                           invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
        return made.read_bytes()


def put(source, target, name=None):
    """Copy a file. A .py gets its .pyc next to it, where Python looks for it: a faster start, and nothing left to write later."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if target.suffix == '.py':
        cache = target.parent / '__pycache__' / ('%s.cpython-%d%d.pyc' % ((target.stem,) + sys.version_info[:2]))
        cache.parent.mkdir(exist_ok=True)
        cache.write_bytes(compiled(source, name or target.name))


def libraries(folder):
    """The libraries as pip installed them, each file compared with the SHA-256 in its own list, and their license texts."""
    from importlib.metadata import distribution
    for name, start in LIBRARIES.items():
        texts = 0
        for file in distribution(name).files:
            path = file.as_posix()
            code = path.startswith(start) and file.suffix in ('.py', '.pyd')
            text = '.dist-info/' in path and re.search(r'(?i)(^|/)(licen[cs]e|copying|notice)[^/]*$', path)
            if not code and not text:
                continue
            data = file.locate().read_bytes()
            if not file.hash or file.hash.value != urlsafe_b64encode(hashlib.new(file.hash.mode, data).digest()).decode().rstrip('='):
                raise SystemExit('%s is not the file that came with %s' % (path, name))
            if code:
                put(file.locate(), folder / 'lib' / path, path)
            else:
                texts += 1
                target = folder / 'licenses' / ('%s-%s' % (name, file.name) + ('' if file.suffix else '.txt'))
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(data)
        if not texts:
            raise SystemExit('The license of %s was not found' % name)


def python_parts(folder):
    """The modules of Python the app and the libraries can import: {name: file}."""
    from modulefinder import ModuleFinder
    import importlib.util
    library = [str(BASE / 'Lib'), str(BASE / 'DLLs')]
    finder = ModuleFinder([str(folder / 'app'), str(folder / 'lib')] + library, excludes=NOT_NEEDED)
    for top in ('app', 'lib'):
        for file in sorted((folder / top).rglob('*.py')):
            parts = file.relative_to(folder / top).with_suffix('').parts
            finder.import_hook('.'.join(parts[:-1] if parts[-1] == '__init__' else parts))
    for name in ALWAYS + ['encodings.' + p.stem for p in (BASE / 'Lib' / 'encodings').glob('[!_]*.py')]:      # chosen by name at runtime
        finder.import_hook(name)
    found = {name: Path(m.__file__) for name, m in finder.modules.items() if m.__file__}
    for name in ('importlib._bootstrap', 'importlib._bootstrap_external'):
        found[name] = Path(importlib.util.find_spec(name).origin) if importlib.util.find_spec(name).has_location else \
            BASE / 'Lib' / (name.replace('.', '/') + '.py')
    return {name: file for name, file in found.items() if str(file).startswith(tuple(library))}


def stage(folder):
    if sys.platform != 'win32' or sys.version_info[:2] != (3, 12):
        raise SystemExit('This needs Python 3.12 on Windows')
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for file in sorted(HERE.glob('*.py')):
        if not any(file.match(no) for no in NOT_OURS):
            put(file, folder / 'app' / file.name, file.name)
    shutil.copyfile(HERE / 'easy.ico', folder / 'app' / 'easy.ico')
    for name in ('LICENSE', 'NOTICE.md', 'NOTICE-nbt-aacp.md', 'LICENSE-GPL-3.0.txt'):
        shutil.copyfile(HERE.parent / name, folder / name)
    libraries(folder)
    shutil.copyfile(BASE / 'LICENSE.txt', folder / 'licenses' / 'Python.txt')     # Tcl/Tk, OpenSSL and the others are in it

    parts = python_parts(folder)
    with zipfile.ZipFile(folder / (PYTHON + '.zip'), 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, file in sorted(parts.items()):
            if file.suffix == '.py':
                inside = file.relative_to(BASE / 'Lib').as_posix()
                archive.writestr(zipfile.ZipInfo(inside + 'c', (2026, 1, 1, 0, 0, 0)), compiled(file, inside), zipfile.ZIP_DEFLATED)
    binaries = {BASE / name for name in ('pythonw.exe', 'python3.dll', PYTHON + '.dll', 'vcruntime140.dll', 'vcruntime140_1.dll')}
    for name, file in parts.items():
        if file.suffix == '.pyd':
            binaries |= {file} | {BASE / 'DLLs' / dll for dll in DLLS.get(name, [])}
    for file in binaries:
        shutil.copyfile(file, folder / file.name)
    for name in ('tcl8', 'tcl8.6', 'tk8.6'):        # without the time zones and the demos
        shutil.copytree(BASE / 'tcl' / name, folder / 'tcl' / name, ignore=shutil.ignore_patterns('tzdata', 'demos'))
    # with this file Python looks nowhere else: not in the registry, not in PYTHONPATH, not at the packages of this user
    (folder / (PYTHON + '._pth')).write_text('%s.zip\n.\nlib\napp\n' % PYTHON, encoding='ascii')
    print('Python modules: %d, binaries: %s' % (len(parts), ' '.join(sorted(f.name for f in binaries))))


# --------------------------------------------------------------------------------------------------------------------
# check
CHECK = r'''
import importlib, io, os, pkgutil, sys, traceback
out = []
try:
    import windows_start
    root = os.path.dirname(sys.executable)
    strange = [p for p in sys.path if not os.path.normcase(p).startswith(os.path.normcase(root))]
    assert not strange, 'looks outside: %s' % strange
    assert not sys.flags.no_site == 0, 'site is on'
    wrong = []
    def see(name):
        wrong.append((name, repr(sys.exc_info()[1])))
    for top in ('app', 'lib'):
        for module in pkgutil.walk_packages([os.path.join(root, top)], onerror=see):
            try:
                importlib.import_module(module.name)
            except Exception:
                see(module.name)
    assert not wrong, 'cannot be imported: %s' % wrong
    import zipfile
    missing = set()
    for name in zipfile.ZipFile([p for p in sys.path if p.endswith('.zip')][0]).namelist():
        try:
            importlib.import_module(name[:-4].replace('/', '.').replace('.__init__', ''))
        except ModuleNotFoundError as exc:
            missing.add(exc.name)
        except (ImportError, AttributeError) as exc:       # parts for other systems
            out.append('not here: %s (%s)' % (name, exc))
    out.append('MISSING ' + (' '.join(sorted(missing)) or '-'))
    import socket
    socket.getaddrinfo('localhost', 443)                   # needs the idna encoding, which needs other modules
    outside = sorted(n for n, m in sys.modules.items() if getattr(m, '__file__', None) and not os.path.normcase(m.__file__).startswith(os.path.normcase(root)))
    assert not outside, 'from outside: %s' % outside
    import easy_aacp, paramiko, ssl, tkinter
    from cryptography.hazmat.primitives.asymmetric import ed25519
    import nacl.signing, bcrypt
    key = nacl.signing.SigningKey.generate()
    key.verify_key.verify(key.sign(b'x'))
    ed25519.Ed25519PrivateKey.generate().sign(b'x')
    paramiko.RSAKey.generate(2048).sign_ssh_data(b'x')
    bcrypt.hashpw(b'x', bcrypt.gensalt(4))
    ssl.create_default_context()
    texts = easy_aacp.full_texts()
    for words in ('PolyForm Noncommercial', 'NBT-AAD', 'PYTHON SOFTWARE FOUNDATION LICENSE', 'GNU LESSER GENERAL PUBLIC LICENSE', 'Apache License', 'Tcl'):
        assert words in texts, 'license text missing: ' + words
    window = tkinter.Tk()
    window.withdraw()
    window.iconbitmap(default=os.path.join(root, 'app', 'easy.ico'))
    out.append('Python %s, Tk %s, OpenSSL %s, paramiko %s' % (sys.version.split()[0], window.tk.call('info', 'patchlevel'), ssl.OPENSSL_VERSION, paramiko.__version__))
    window.destroy()
    out.append('FINE')
except BaseException:
    out.append(traceback.format_exc())
open(sys.argv[1], 'w', encoding='utf-8').write('\n'.join(out))
'''


def files_of(folder):
    return sorted(p for p in folder.rglob('*') if p.is_file())


def check(folder):
    before = files_of(folder)
    # what another Python or Tcl on a PC may have set: none of it may matter
    env = dict(os.environ, PYTHONPATH=r'C:\nowhere', PYTHONHOME=r'C:\nowhere', TCL_LIBRARY=r'C:\nowhere', TK_LIBRARY=r'C:\nowhere')
    env.pop('PYTHONDONTWRITEBYTECODE', None)
    with tempfile.TemporaryDirectory() as place:
        said = Path(place) / 'said.txt'
        subprocess.run([str(folder / 'pythonw.exe'), '-c', CHECK, str(said)], env=env, cwd=place, timeout=120)
        text = said.read_text(encoding='utf-8') if said.exists() else 'Python did not start'
    print(text)
    if not text.endswith('FINE'):
        raise SystemExit('The app in the folder does not work')
    import importlib.util           # what this Python has, and the one in the folder asked for in vain
    gone = [name for name in re.search(r'(?m)^MISSING (.*)$', text).group(1).split()
            if name.partition('.')[0] not in NOT_NEEDED and importlib.util.find_spec(name.partition('.')[0])]
    if gone:
        raise SystemExit('Parts of Python are missing: %s' % gone)
    if files_of(folder) != before:
        raise SystemExit('It left files behind: %s' % [str(p) for p in files_of(folder) if p not in before])
    traces = {str(Path.home()).lower(), str(HERE.parent).lower(), str(BASE).lower()}
    for file in before:
        if file.suffix in ('.exe', '.dll', '.pyd'):      # not made here, and checked already
            continue
        for name, data in [(file.name, file.read_bytes())] + (
                [(i.filename, zipfile.ZipFile(file).read(i)) for i in zipfile.ZipFile(file).infolist()] if file.suffix == '.zip' else []):
            low = data.lower()
            for trace in traces:
                if any(t.encode(code) in low for t in (trace, trace.replace('\\', '/'), trace.replace('\\', '\\\\')) for code in ('utf-8', 'utf-16-le')):
                    raise SystemExit('A path of this PC is in %s' % name)


# --------------------------------------------------------------------------------------------------------------------
# pack
def about_file(path):
    """(version, language, None) of a program file, or ('', '', its four hash numbers): how Windows compares files."""
    import ctypes
    from ctypes import wintypes
    msi = ctypes.WinDLL('msi')
    a, b = ctypes.create_unicode_buffer(100), ctypes.create_unicode_buffer(100)
    x, y = wintypes.DWORD(100), wintypes.DWORD(100)
    if not msi.MsiGetFileVersionW(str(path), a, ctypes.byref(x), b, ctypes.byref(y)) and a.value:
        return a.value, b.value, None

    class Hash(ctypes.Structure):
        _fields_ = [('size', wintypes.ULONG), ('part', ctypes.c_int32 * 4)]
    made = Hash(ctypes.sizeof(Hash))
    if msi.MsiGetFileHashW(str(path), 0, ctypes.byref(made)):
        raise SystemExit('No hash of %s' % path)
    return None, None, tuple(made.part)


def pack(folder, target):
    import warnings
    warnings.simplefilter('ignore', DeprecationWarning)
    import msilib
    from msilib import schema

    def guid(text=None):
        return '{%s}' % str(uuid.uuid5(PARTS, text) if text else uuid.uuid4()).upper()

    target.parent.mkdir(parents=True, exist_ok=True)
    db = msilib.init_database(str(target), schema, 'Easy AACP', guid(), numbers(version()), MAKER)
    add = lambda table, *rows: msilib.add_data(db, table, list(rows))
    about = db.GetSummaryInformation(20)
    about.SetProperty(msilib.PID_TITLE, 'Installation Database')
    about.SetProperty(msilib.PID_SUBJECT, 'Easy AACP %s (unofficial)' % version())
    about.SetProperty(msilib.PID_COMMENTS, HOME)
    about.SetProperty(msilib.PID_APPNAME, 'Windows Installer')
    about.SetProperty(msilib.PID_PAGECOUNT, 500)
    about.SetProperty(msilib.PID_WORDCOUNT, 2 | 8)      # 8: for one user, so Windows asks for no administrator
    about.Persist()

    # ---- folders, and one component for the files of each
    folders, number = {'.': 'INSTALLDIR', 'app': 'APPDIR'}, [0]

    def short(name):                # the old 8.3 name every long one needs next to it
        number[0] += 1
        return 'F%06X.%s|%s' % (number[0], re.sub(r'\W', '', Path(name).suffix)[:3] or 'X', name)
    add('Directory', ('TARGETDIR', None, 'SourceDir'), ('LocalAppDataFolder', 'TARGETDIR', '.'),
        ('ProgramsDir', 'LocalAppDataFolder', 'Programs'), ('INSTALLDIR', 'ProgramsDir', 'EASYAACP|Easy AACP'),
        ('ProgramMenuFolder', 'TARGETDIR', '.'), ('DesktopFolder', 'TARGETDIR', '.'))
    add('Feature', ('App', None, 'Easy AACP', None, 1, 1, 'INSTALLDIR', 8 | 16))
    for path in sorted(p for p in folder.rglob('*') if p.is_dir()):
        name = path.relative_to(folder).as_posix()
        folders.setdefault(name, 'D%d' % len(folders))
        add('Directory', (folders[name], folders[path.parent.relative_to(folder).as_posix()], short(path.name)))
    cab, keys = [], {}
    for path in sorted([folder] + [p for p in folder.rglob('*') if p.is_dir()]):
        inside = sorted(p for p in path.iterdir() if p.is_file())
        if not inside:
            continue
        name = path.relative_to(folder).as_posix()
        part, rows, hashes = 'C_' + folders[name], [], []
        for file in inside:
            key = keys[file.relative_to(folder).as_posix()] = 'F%d' % (len(cab) + 1)
            cab.append((str(file), key))
            number_, language, sums = about_file(file)
            rows.append((key, part, short(file.name), file.stat().st_size, number_, language, 512, len(cab)))
            if sums:
                hashes.append((key, 0) + sums)
        # the folder and its files go away with the last of them: no list of folders to delete is needed
        add('Component', (part, guid('folder ' + name), folders[name], 256, None, rows[0][0]))
        add('FeatureComponents', ('App', part))
        add('File', *rows)
        if hashes:
            add('MsiFileHash', *hashes)

    # ---- Start menu and desktop
    add('Icon', ('easy.ico', msilib.Binary(str(folder / 'app' / 'easy.ico'))))
    db.OpenView('CREATE TABLE `MsiShortcutProperty` (`MsiShortcutProperty` CHAR(72) NOT NULL, `Shortcut_` CHAR(72) NOT NULL, '
                '`PropertyKey` CHAR(255) NOT NULL, `PropVariantValue` CHAR(255) NOT NULL PRIMARY KEY `MsiShortcutProperty`)').Execute(None)
    start = '"[APPDIR]windows_start.py"'
    for key, place in (('StartMenu', 'ProgramMenuFolder'), ('Desktop', 'DesktopFolder')):
        add('Registry', ('R_' + key, 1, r'Software\%s\Easy AACP' % MAKER, key, '#1', 'C_' + key))
        add('Component', ('C_' + key, guid('shortcut ' + key), place, 256 | 4, None, 'R_' + key))
        add('FeatureComponents', ('App', 'C_' + key))
        add('Shortcut', (key, place, 'EASYAACP|Easy AACP', 'C_' + key, '[#%s]' % keys['pythonw.exe'], start,
                         "CarPlay and Android Auto on your BMW's screen, with a USB stick", None, 'easy.ico', 0, 1, 'INSTALLDIR'))
        add('MsiShortcutProperty', ('P_' + key, key, 'System.AppUserModel.ID', APP_ID))

    # ---- what happens: a small progress window of Windows, no questions, then the app opens
    add('Property', ('UpgradeCode', UPGRADE_CODE), ('LIMITUI', '1'), ('REINSTALLMODE', 'amus'), ('SecureCustomProperties', 'BEFORE'), ('ARPPRODUCTICON', 'easy.ico'),
        ('ARPURLINFOABOUT', HOME), ('ARPHELPLINK', HOME + '#help'), ('ARPURLUPDATEINFO', HOME + '/releases'), ('ARPNOMODIFY', '1'),
        ('MSIRESTARTMANAGERCONTROL', '0'), ('MSIDISABLERMRESTART', '1'), ('REBOOT', 'ReallySuppress'))
    # every other Easy AACP that is installed goes first, whatever its version: the one somebody opens is the one they want
    add('Upgrade', (UPGRADE_CODE, '0.0.0', None, None, 1 | 256, None, 'BEFORE'))
    # Windows 10 and 11 call themselves 603 here, like 8.1. Without a 64-bit Windows the .msi does not open at all
    add('LaunchCondition', ('VersionNT >= 603', 'Easy AACP needs Windows 10 or 11.'))
    # did somebody click Cancel while the app was working? windows_start.py --close says so there
    add('RegLocator', ('S_StillOpen', 1, STILL_OPEN, 'Open', 2))
    add('AppSearch', ('STILLOPEN', 'S_StillOpen'))
    add('CustomAction', ('Again', 51, 'REINSTALL', 'ALL'), ('Where', 51, 'ARPINSTALLLOCATION', '[INSTALLDIR]'),
        ('Close', 34 | 64, 'INSTALLDIR', '"[INSTALLDIR]pythonw.exe" %s --close' % start),
        ('Stop', 19, None, 'Nothing was changed. Let Easy AACP finish first, close it, and then try again.'),
        ('Open', 18 | 64 | 128, keys['pythonw.exe'], start + ' --installed'))
    add('InstallExecuteSequence', ('FindRelatedProducts', None, 25), ('LaunchConditions', None, 100), ('ValidateProductID', None, 700),
        # the same file opened a second time puts everything back in place, and opens the app
        ('Again', 'Installed AND NOT REMOVE AND NOT REINSTALL', 750),
        ('CostInitialize', None, 800), ('FileCost', None, 900), ('CostFinalize', None, 1000), ('Where', 'NOT REMOVE', 1050),
        # an open app closes by itself. Without this Windows asks about a program called "Python". Also when none was installed
        # a moment ago: somebody may have opened the .msi twice. Nothing there to run is no error (64)
        ('Close', 'NOT UPGRADINGPRODUCTCODE AND UILevel > 2', 1350), ('AppSearch', 'NOT UPGRADINGPRODUCTCODE AND UILevel > 2', 1360),
        ('Stop', 'STILLOPEN', 1370),
        ('InstallValidate', None, 1400), ('InstallInitialize', None, 1500), ('RemoveExistingProducts', None, 1510),
        ('ProcessComponents', None, 1600), ('UnpublishFeatures', None, 1800), ('RemoveRegistryValues', None, 2600),
        ('RemoveShortcuts', None, 3200), ('RemoveFiles', None, 3500), ('CreateFolders', None, 3700), ('InstallFiles', None, 4000),
        ('CreateShortcuts', None, 4500), ('WriteRegistryValues', None, 5000), ('RegisterUser', None, 6000),
        ('RegisterProduct', None, 6100), ('PublishFeatures', None, 6300), ('PublishProduct', None, 6400),
        ('InstallFinalize', None, 6600), ('Open', 'NOT REMOVE AND UILevel > 2', 6700))
    add('InstallUISequence', ('FindRelatedProducts', None, 25), ('LaunchConditions', None, 100), ('ValidateProductID', None, 700),
        ('CostInitialize', None, 800), ('FileCost', None, 900), ('CostFinalize', None, 1000), ('ExecuteAction', None, 1300))
    add('AdminExecuteSequence', ('CostInitialize', None, 800), ('FileCost', None, 900), ('CostFinalize', None, 1000),
        ('InstallValidate', None, 1400), ('InstallInitialize', None, 1500), ('InstallAdminPackage', None, 3900),
        ('InstallFiles', None, 4000), ('InstallFinalize', None, 6600))

    with tempfile.TemporaryDirectory() as place:
        made = str(Path(place) / 'app.cab')
        msilib.FCICreate(made, cab)
        add('Media', (1, len(cab), None, '#app.cab', None, None))
        msilib.add_stream(db, 'app.cab', made)
        db.Commit()
    del db
    print('%s: version %s, %d files' % (target.name, numbers(version()), len(cab)))


if __name__ == '__main__':
    what, where = sys.argv[1], Path(sys.argv[2]).resolve()
    {'stage': lambda: stage(where), 'check': lambda: check(where), 'pack': lambda: pack(where, Path(sys.argv[3]).resolve())}[what]()
