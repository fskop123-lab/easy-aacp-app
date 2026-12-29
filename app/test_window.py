"""The Easy AACP's window without a car: python app/test_window.py   (needs a display, else xvfb-run)
Only some of them: python app/test_window.py unlock order

Opens the real window against the pretend cars of the other two tests and presses its buttons, in order and out of order.
Nothing leaves this computer: GitHub, the car's gateway and the file dialogs are stand-ins.
"""
import functools
import gc
import os
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbt_aa_installer as engine  # noqa: E402
import easy_aacp as easy  # noqa: E402
import nbt_ssh_unlock as unlock  # noqa: E402
import test_easy_aacp as base  # noqa: E402
from test_easy_aacp import BOOT_NEW, BOOT_OLD, FAILED, PASSWORD, check, made_up_release, offline  # noqa: E402
from test_nbt_ssh_unlock import UnlockCar  # noqa: E402

OLD, NEW = 'v2026.12.9.17-aaaa1111', 'v2026.12.14.48-bbbb2222'
REAL = {name: getattr(easy, name) for name in ('get_latest', 'get_tagged', 'list_releases', 'get_release', 'wait_until_good', 'newer_app')}


class Window:
    """The app on a pretend car, with a download folder of its own."""

    def __init__(self, here=(NEW,), connected=True, fetch=offline, damage=None, **car):
        self.cache = Path(tempfile.mkdtemp(prefix='easy-window-'))
        easy.cache_dir = lambda: self.cache
        for tag in here:
            easy.unpack(made_up_release(self.cache, tag, BOOT_NEW if tag == NEW else BOOT_OLD), self.cache / tag)
        if damage:
            self.damage(damage)
        for name in ('get_latest', 'get_tagged', 'list_releases', 'newer_app'):
            setattr(easy, name, functools.partial(REAL[name], fetch=fetch))
        easy.sticks, easy.eject = lambda: [], lambda root: True
        easy.plugged = lambda root: root in [s[0] for s in easy.sticks()]
        easy.format_stick = lambda stick, log: None         # no test formats anything
        easy.get_release = lambda release, log, progress=None, cache=None, fetch=fetch: REAL['get_release'](
            release, log, progress, cache, fetch)
        easy.wait_until_good = lambda connect, say: REAL['wait_until_good'](connect, say, sleep=lambda s: time.sleep(0.1))
        easy.neighbours = lambda: []
        engine._enet_source, engine._discover_gateway = lambda host: 'x', lambda source: '169.254.2.2'
        self.resets = []
        engine.reset_from_laptop = lambda host, log: (time.sleep(0.3), self.resets.append(host))
        self.car = UnlockCar(prove_after=0.5, **car)
        self.app = app = easy.App(hosts=['127.0.0.1'], ports=(self.car.port if connected else 1,))
        self.root = app.root
        app.show_cable()
        self.errors = []
        self.root.report_callback_exception = lambda *what: self.errors.append(''.join(traceback.format_exception(*what)))
        self.asked = []
        self.real_ask = app.ask
        app.ask = lambda title, text, yes, careful=False, more=None: self.asked.append((title, text, yes, careful)) or True
        self.wait(0.2)

    def damage(self, tag):
        (self.cache / tag / 'payload/slot/boot.sh').unlink()

    def wait(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.root.update()
            time.sleep(0.01)

    def until(self, seen, seconds=10):
        """Until this is so: some machines draw slowly."""
        end = time.time() + seconds
        while not seen() and time.time() < end:
            self.wait(0.05)
        return seen()

    def idle(self):
        """Until the job is done."""
        end = time.time() + 40
        self.wait(0.05)
        while self.app.busy and time.time() < end:
            self.wait(0.05)
        self.wait(0.1)
        if self.app.busy:
            raise RuntimeError('still busy: %s' % self.app.state['text'])

    def do(self, action):
        action()
        self.idle()

    def step(self, number):
        self.do(self.app.buttons[number - 1].invoke)

    def connect(self):
        self.app.password.set(PASSWORD)
        self.step(2)

    @property
    def title(self):
        return self.app.state['text']

    @property
    def text(self):
        return self.app.message.text

    def lit(self):
        """The numbers of the steps whose button is the filled one."""
        return [i + 1 for i, b in enumerate(self.app.buttons) if str(b['style']) == 'Now.Accent.TButton']

    def windows(self):
        return [w for w in self.root.winfo_children() if w.winfo_class() == 'Toplevel']

    def close(self, what):
        check(not self.errors, '%s: no hidden error %s' % (what, self.errors))
        self.app.close()
        self.car.close()


def test_order():
    """Start to finish, then back to the version before."""
    fetch = base.github(NEW, made_up_release(None, NEW, BOOT_NEW))
    w = Window(here=(), fetch=fetch)
    app = w.app
    check(w.lit() == [1] and w.title == 'CarPlay in your BMW', 'start: step 1 is lit')
    w.step(1)
    check(w.title == 'Downloaded' and 'Next: ' in w.text and w.lit() == [2], 'downloaded: then step 2')
    w.step(2)
    check(w.title == 'Type the password' and 'ts&SK412' in w.text, 'connect: asks for the password, names the usual one')
    app.password.set('wrong')
    w.step(2)
    check(w.title == 'Not connected' and 'ts&SK412' in w.text and app.car is None, 'connect: a wrong password is explained')
    w.connect()
    check(w.title == 'Connected' and w.lit() == [3], 'connected: then step 3')
    w.step(3)
    check(w.title == 'Installed' and w.lit() == [4], 'installed: then step 4')
    check(w.asked[-1][2:] == ('Install the old version', True) and 'use a USB stick' in w.asked[-1][1], 'install: with the cable it says that this is an old version')
    w.step(4)
    check(w.title == 'Ready to use' and w.lit() == [], 'restarted: nothing left to do')

    easy.unpack(made_up_release(None, OLD, BOOT_OLD), w.cache / OLD)
    app.refresh()
    pick(w, OLD)
    check(app.release[1] == OLD[1:] and w.lit() == [3], 'an older version chosen: step 3')
    w.step(3)
    w.step(4)
    pick(w, NEW)
    w.step(3)
    w.step(4)
    check(app.car['versions'][app.car['running']] == NEW[1:], 'the newer one runs again')

    w.do(app.do_back)
    check(w.lit() == [4] and w.title == 'Ready to go back', 'back: the restart is lit, not the install')
    app.ask = lambda title, text, yes, careful=False, more=None: w.asked.append((title, text, yes, careful))     # Cancel
    app.do_install()
    check('replaces %s, which is waiting for a restart' % OLD[1:] in w.asked[-1][1], 'back: an install before the restart says what it replaces')
    app.ask = lambda *a, **k: True
    w.step(4)
    check(app.car['versions'][app.car['running']] == OLD[1:] and w.lit() == [], 'back: the old one runs, and nothing pushes the newer one')
    w.connect()
    check(w.lit() == [] and NEW[1:] in app.car['versions'].values(), 'back: also after connecting again, and the newer one is still there')
    w.step(3)
    check(w.lit() == [4], 'back: installing the newer one again works as ever')
    w.close('order')


def pick(w, tag):
    w.app.choice.current([c[2] for c in w.app.choices].index(tag))
    w.do(w.app.pick_version)


def test_any_order():
    """Nothing is locked: what comes too early says what it needs."""
    w = Window(here=(), connected=False)
    app = w.app
    check(all(str(b['state']) == 'normal' for b in app.buttons + app.extras), 'any order: every button is on')
    for name, action, title in (('install', app.do_install, 'Get a version first'), ('options', app.do_options, 'Connect to your car'),
                                ('back', app.do_back, 'Connect to your car'), ('logs', app.do_logs, 'Connect to your car'),
                                ('uninstall', app.do_uninstall, 'Connect to your car')):
        action()
        check(w.title == title and not app.busy and not w.car.sent, 'any order: %s first points to "%s"' % (name, title))
    w.step(4)
    check(w.resets == ['127.0.0.1'] and w.title == 'Restart sent', 'any order: a restart works without connecting')
    w.step(1)
    check(w.title == 'Download failed' and 'No internet' in w.text, 'any order: no internet is explained')
    w.close('any order')


def test_damaged():
    fetch = base.github(NEW, made_up_release(None, NEW, BOOT_NEW))
    both = lambda url, progress=None, part=None: fetch(easy.LATEST if url == easy.TAGGED + NEW else url, progress)
    w = Window(fetch=both)
    w.connect()
    w.damage(NEW)
    w.step(3)
    check(str(w.cache) not in w.text and 'missing: boot.sh' in w.text, 'damaged: names the file, not where it is')
    check(w.title == 'Download damaged' and w.lit() == [1] and not w.asked and not w.app.car['versions'],
          'damaged: Install says so and points to step 1')
    w.step(1)
    check(w.title == 'Downloaded' and w.app.release[1] == NEW[1:] and w.lit() == [3], 'damaged: the same one is downloaded again')
    w.step(3)
    check(w.title == 'Installed', 'damaged: and installs')
    w.close('damaged')
    w = Window(damage=NEW)
    check(w.title == 'Download damaged' and w.lit() == [1], 'damaged: the app starts all the same and says so')
    w.close('damaged at the start')


def test_lost():
    """The cable comes out during an install: what the app then says about the car has to be so."""
    w = Window(here=(OLD, NEW))
    app, car = w.app, w.car
    w.connect()
    pick(w, OLD)
    w.step(3)
    w.step(4)
    pick(w, NEW)
    runs = lambda: app.car['versions'].get(app.car['running'])
    still = 'Your car still runs %s.' % OLD[1:]

    def pull(at, back):
        """back: it is in again before the app looks a second time."""
        real, car.cut = easy.answers, at
        easy.answers = lambda *a, **k: (car.put_back() if back else None, real(*a, **k))[1]
        try:
            w.step(3)
        finally:
            easy.answers = real
            car.put_back()
        check('Command failed' not in w.text and 'connection to the car was lost' in w.text, 'lost: in plain words')
        check('Next: ' in w.text and w.title == 'Install failed' and w.lit() == [3], 'lost: and what to do next')

    for back in (False, True):
        seen = 'looked again' if back else 'no answer'
        pull('/opt/mm/bin/NmeCmdLine', back)
        check('No version on your car was changed.' in w.text and not car.at(engine.RT_DIR + '/slot-b').exists(),
              'lost before the first file (%s): nothing changed' % seen)
    for back in (False, True):
        seen = 'looked again' if back else 'no answer'
        pull("boot.sh.tmp'", back)
        check(still in w.text and 'will not start' in w.text, 'lost while copying (%s): %s' % (seen, still))
        car.restart()
        w.connect()
        check(runs() == OLD[1:], 'lost while copying (%s): and so it is, also after a restart' % seen)
    check(NEW[1:] not in app.car['versions'].values() or w.lit() == [3], 'lost while copying: the half one is not offered')
    pull('vid.dpi', False)
    check(still in w.text and 'last steps are not finished' in w.text and 'before you restart' in w.text, 'lost at the last steps: said')
    w.step(3)
    check(w.title == 'Installed', 'lost: installing again finishes it')

    real, easy.read_car = easy.read_car, lambda nbt: (_ for _ in ()).throw(EOFError())
    try:
        w.step(3)
    finally:
        easy.read_car = real
    check(w.title == 'Connection lost' and 'install is complete' in w.text and w.lit() == [2], 'lost after the install: not called failed')
    w.connect()
    check(w.lit() == [4], 'lost after the install: then the restart is next')

    car.down = True
    w.step(4)
    check('The restart was not sent.' in w.text, 'lost before the restart: said')
    w.do(app.do_uninstall)
    check('This try changed nothing on your car.' in w.text, 'lost before anything was sent: said')
    car.put_back()
    car.cut = "cat > '%s.tmp'" % engine.SLOT_FILE
    w.do(app.do_back)
    check('not certain' in w.text and 'Step 2 shows' in w.text, 'lost while going back: no claim')
    car.put_back()
    w.close('lost')


def test_waits():
    """What cannot be hurried: a slow download, and the restart."""
    gate = threading.Event()
    good = base.github(NEW, made_up_release(None, NEW, BOOT_NEW))

    def slow(url, progress=None, part=None):
        if part:
            for done in (0, 4000000, 8000000):
                progress(done, 17000000)
                time.sleep(0.05)
            gate.wait(20)
        return good(url, progress, part)
    w = Window(here=(), fetch=slow)
    app = w.app
    flashed, real_flash, real_long = [], easy.call_back, easy.LONG
    easy.call_back = flashed.append
    try:
        started = time.monotonic()
        app.buttons[0].invoke()
        check(w.until(lambda: app.busy and '8.0 of 17.0 MB' in w.text and abs(app.bar.part - 8 / 17) < 0.01), 'waits: how much is here %r' % w.text)
        app.pace.seen[-1] = (time.monotonic() - 9, 8000000)
        check(w.until(lambda: 'still trying' in w.text), 'waits: a stall is said %r' % w.text)
        gate.set()
        w.idle()
        took = time.monotonic() - started
        w.wait(0.6)
        check(w.title == 'Downloaded' and 'MB' not in w.text and (not flashed or took > 5), 'waits: then the result stays; a short job calls nobody %r'
              % ((w.title, w.text, round(took, 1)),))
        w.connect()
        w.step(3)
        texts, real = [], easy.wait_until_good

        def long_one(connect, say):
            version = real(connect, lambda text: None)
            say('Restarting. This takes a minute or two.')
            time.sleep(1.2)
            texts.append(w.text)
            easy.LONG = 1
            time.sleep(0.8)
            texts.append(w.text)
            easy.LONG = 180
            time.sleep(3.2)
            return version
        easy.wait_until_good = long_one
        del flashed[:]                  # the install may have been a long one too
        w.step(4)
        check('0:01 so far' in texts[0] and 'This takes a minute' in texts[0], 'waits: the restart counts: %r' % texts[0])
        check('longer than usual (0:0' in texts[1], 'waits: and says when it takes long')
        check(w.title == 'Ready to use' and flashed == [w.root], 'waits: after a long one the taskbar calls')
    finally:
        gate.set()
        easy.call_back, easy.LONG = real_flash, real_long
    check(easy.call_back(w.root) is None, 'waits: the real call does no harm')
    w.close('waits')


def test_newer_installer():
    w = Window(here=())
    easy.unpack(made_up_release(None, NEW, BOOT_NEW, 'print("an installer from the future")'), w.cache / NEW)
    w.app.refresh()
    pick(w, NEW)
    check('newer than this app' in w.text, 'newer installer: said when the version is chosen')
    w.connect()
    w.step(3)
    title, text, yes, careful = w.asked[-1]
    check(yes == 'Install anyway' and careful and 'newer than this app' in text, 'newer installer: and asked before the install')
    check(w.title == 'Installed', 'newer installer: but not locked')
    w.close('newer installer')


def test_unlock():
    w = Window(connected=False)
    app = w.app
    w.step(2)
    check(app.help.winfo_ismapped(), 'unlock: offered when the head unit does not let the app in')
    w.do(app.help.invoke)
    u = app.unlocking
    app.do_unlock()
    check(app.unlocking is u and len(w.windows()) == 1, 'unlock: only one such window')
    folder = Path(tempfile.mkdtemp(prefix='easy-stick-'))
    stick, photo, good = folder / 'stick', folder / 'photo.bin', folder / 'UPD1.bin'
    stick.mkdir()
    photo.write_bytes(b'\x89PNG' + b'\0' * 5000)
    good.write_bytes(bytes(range(256)) * 40)
    app.files = type('Files', (), {'askopenfilename': staticmethod(lambda **k: str(photo)),
                                   'askdirectory': staticmethod(lambda **k: str(stick))})
    press = lambda: w.do(u.primary.invoke)
    press()                                         # choose the file
    press()                                         # next
    press()                                         # choose the stick
    press()                                         # write
    check(u.title['text'] == 'Stick not ready' and not list(stick.iterdir()), 'unlock: a photo is refused')
    u.source = str(good)
    u.digits.set('54321')
    press()
    check(u.page == 2 and (stick / 'UPD54321.bin').read_bytes() == good.read_bytes() and 'Eject it first' in u.message.text,
          'unlock: the stick is written, and to be ejected')
    press()                                         # saw the error
    press()                                         # restart
    check(w.resets == ['127.0.0.1'] and u.primary['text'] == 'Find SSH', 'unlock: restarted, then find SSH')
    press()
    check(u.title['text'] == 'Not open yet' and u.page == 3, 'unlock: too early is explained')
    app.ports = (w.car.port,)
    press()
    check(u.page == 4, 'unlock: found')
    press()
    check('password first' in u.message.text, 'unlock: needs the password')
    app.password.set(PASSWORD)
    w.car.store_works = False
    press()
    check(u.title['text'] == 'Not stored' and not u.over, 'unlock: a setting that is not kept is no success')
    w.car.store_works = True
    press()
    check(u.over and w.car.sysdebug == 1 and u.primary['text'] == 'Connect to my car', 'unlock: stored')
    press()
    check(app.car is not None and not w.windows(), 'unlock: and connected right from there')
    w.close('unlock')


def test_unlock_closed_early():
    """Closing that window at any moment must not stop the app."""
    w = Window()
    app, real = w.app, unlock.ssh_port
    try:
        unlock.ssh_port = lambda *a, **k: (time.sleep(0.3), 22)[1]
        app.do_unlock()
        app.unlocking.window.destroy()
        w.wait(0.5)
        unlock.ssh_port = lambda *a, **k: None
        app.do_unlock()
        app.unlocking.show(3)
        app.unlocking.restart()
        app.unlocking.window.destroy()
        w.idle()
        unlock.ssh_port = lambda *a, **k: 31
        app.do_unlock()
        w.wait(0.3)
        check(app.unlocking.page == 4 and not app.unlocking.over, 'unlock: open on port 31 only: one page left')
        app.unlocking.window.destroy()
        unlock.ssh_port = lambda *a, **k: 22
        app.do_unlock()
        w.wait(0.3)
        check(app.unlocking.over, 'unlock: open already is said')
        app.unlocking.window.destroy()
    finally:
        unlock.ssh_port = real
    w.connect()
    check(w.title == 'Connected', 'unlock: closed at any moment, the app goes on')
    w.close('unlock closed early')


def test_switched_off():
    """The car starts nothing on purpose: the app says so, and an install does not write over the only version there is."""
    fetch = base.github(NEW, made_up_release(None, NEW, BOOT_NEW))
    w = Window(here=(OLD,), fetch=fetch)
    app, car = w.app, w.car
    slot = lambda s: car.at('%s/slot-%s' % (engine.RT_DIR, s))
    w.connect()
    w.step(3)
    w.step(4)
    check('is running' in w.text and w.lit() == [], 'switched off: first a car where all is well')
    car.off(True)
    w.step(4)
    check(w.title == 'Switched off' and 'install again, or uninstall' in w.text and app.car['off'] == 'file' and w.lit() == [3],
          'switched off: the restart says so, at once')
    check(not app.opened and 'failed' not in ' '.join(row['title']['text'] for row in app.rows), 'switched off: not shown as an error')
    w.connect()
    check('switched off, as after an uninstall' in w.text and w.lit() == [3], 'switched off: connecting says so too')
    car.off(False)
    w.connect()
    check('until iDrive starts again' in w.text and 'Next: restart iDrive' in w.text and w.lit() == [4], 'switched on: only a restart is missing')
    w.step(4)
    check('is running' in w.text and app.car['off'] is None and w.lit() == [], 'switched on: it runs again')
    car.off(True)
    w.step(4)
    w.step(1)
    w.step(3)
    check((slot('a') / 'version').read_text().startswith(OLD[1:]) and (slot('a') / 'proven').exists()
          and (slot('b') / 'version').read_text().startswith(NEW[1:]), 'switched off: the new version goes next to the one that is there')
    w.step(4)
    check('is running' in w.text and app.car['running'] == 'b' and w.lit() == [], 'switched off: the install switches it on again')
    w.close('switched off')


def test_only_good_one():
    """Whatever the order: an install never writes over the one version that is known to run."""
    fetch = base.github(NEW, made_up_release(None, NEW, BOOT_NEW))
    w = Window(here=(OLD,), fetch=fetch)
    app, car = w.app, w.car
    slot = lambda s: car.at('%s/slot-%s' % (engine.RT_DIR, s))
    good = lambda: (slot('a') / 'version').read_text().startswith(OLD[1:]) and (slot('a') / 'proven').exists()
    w.connect()
    w.step(3)
    w.step(4)

    car.coded = False                                   # iDrive loads no plugin any more: nothing says what runs
    car.restart()
    w.connect()
    w.step(1)
    w.step(3)
    check(good() and (slot('b') / 'version').read_text().startswith(NEW[1:]), 'nothing runs: installed next to the good one')
    car.coded = True
    car.off(True)
    car.restart()                                       # the new one never ran
    w.connect()
    w.step(3)
    check(good() and (slot('b') / 'version').read_text().startswith(NEW[1:]), 'installed again before it ever ran: the good one stays')
    car.off(False)
    car.crash = {'b'}
    w.step(4)
    check(app.car['running'] == 'a' and 'went back to' in w.text, 'the new one crashes: the good one runs')
    car.off(True)
    car.restart()
    w.connect()
    check('Installed: %s, but switched off' % OLD[1:] in w.text, 'the new one crashed, switched off: the good one is named')
    app.picked_version((app.release[0], app.release[1]))
    check(w.lit() == [3] and 'install' in w.title.lower() and 'Ready to install' in w.text, 'switched off, another version chosen: heading and text agree %s' % w.title)
    w.close('only good one')

    w = Window(here=(OLD,))
    app, car = w.app, w.car
    car.crash = {'a'}
    w.connect()
    w.step(3)
    w.step(4)
    check('crashed at its first start' in w.text and 'uninstall' in w.text, 'the only version crashed: said at once, not after 10 minutes')
    w.connect()
    check('does not start it' in w.text and w.lit() == [3], 'the only version crashed: said %s' % w.text)
    w.do(app.do_uninstall)
    check('Removed' in w.text and not car.at(engine.RT_DIR).exists(), 'the only version crashed: it can be uninstalled')
    w.close('the only version crashed')


def test_questions():
    """The app's own question window, and the ones to read."""
    w = Window()
    app = w.app

    def answer(button):
        def press():
            window = w.windows()[-1]
            page = window.winfo_children()[0]
            next(b for b in page.winfo_children() if b.winfo_class() == 'TButton' and b['text'] == button).invoke()
        w.root.after(300, press)
        return w.real_ask('Really?', 'Text.', 'Yes')
    check(answer('Yes') is True and answer('Cancel') is False and not w.windows(), 'questions: yes and cancel')
    app.busy = True
    app.ask = lambda *a, **k: False
    app.close()
    check(bool(w.root.winfo_exists()), 'questions: closing during a job asks first')
    app.busy = False
    app.ask = w.real_ask
    app.write('Error: not there: %s' % (Path.home() / 'Downloads' / 'x.bin'))
    app.copy_details()
    copied = w.root.clipboard_get()
    check(copied.startswith('Easy AACP ' + easy.VERSION), 'details: say which version of the app')
    check(str(Path.home()) not in copied and 'x.bin' in copied, 'details: copied without the name of the account')
    app.show_needs()
    app.show_license()
    w.wait(0.2)
    check(len(w.windows()) == 2 and easy.LICENSE.count('Required Notice:') == 2, 'questions: help and license open')
    notices = [line for line in (Path(__file__).resolve().parent.parent / 'NOTICE.md').read_text(encoding='utf-8').splitlines()
               if line.startswith('Required Notice:')]
    squeeze = lambda text: ' '.join(text.split())
    check(notices and all(squeeze(line) in squeeze(easy.LICENSE) for line in notices), "license: every notice of NOTICE.md is in the app")
    w.close('questions')


def test_helpers():
    """What needs no car: the check of the car, the USB stick window, help, a newer app, a fault in the window."""
    w = Window(here=(), fetch=base.github(NEW, made_up_release(None, NEW, BOOT_NEW)))
    app, opened = w.app, []
    easy.webbrowser.open = lambda address: opened.append(address) or True

    def inside(widget, kind):
        return [c for child in widget.winfo_children() for c in ([child] if child.winfo_class() == kind else []) + inside(child, kind)]
    app.show_check()
    app.show_check()
    w.wait(0.1)
    check(len(w.windows()) == 1, 'check: one window, however often it is asked for')
    window = w.windows()[0]
    entry = inside(window, 'TEntry')[0]
    for said, answer in (('NBT_O16255A', 'Yes, this works'), ('premium', 'This looks like a CIC')):
        entry.delete(0, 'end')
        entry.insert(0, said)
        w.wait(0.05)
        check(answer in [label['text'] for label in inside(window, 'Label')], 'check: %s' % answer)
    inside(window, 'TButton')[0].invoke()
    check(opened == [easy.HOME + '/blob/main/docs/COMPATIBILITY.md'], 'check: more about each kind')
    window.destroy()

    # the USB stick: what the app starts with
    stick, asked_drive = tempfile.mkdtemp(prefix='easy-window-stick-'), []
    app.files = type('Files', (), {'askdirectory': staticmethod(lambda **k: asked_drive.append(k) or stick)})
    usb, one = app.sticking, ('E:\\', 'CARPLAY', 'FAT32', 122 * 10 ** 6, 126 * 10 ** 6, 1)
    app.show_home()
    w.wait(0.1)
    words = lambda parent: [part['text'] for part in inside(parent, 'Label')]

    def whole(what):
        """Nothing of the page is cut off."""
        w.wait(0.1)
        low = [part for part in inside(usb.body, 'Label') + inside(usb.body, 'TButton') if part.winfo_ismapped()]
        end = usb.body.winfo_rooty() + usb.body.winfo_height()
        check(usb.body.winfo_height() >= usb.body.winfo_reqheight() and usb.body.winfo_width() >= usb.body.winfo_reqwidth()
              and all(part.winfo_rooty() + part.winfo_height() <= end and part.winfo_height() >= part.winfo_reqheight() for part in low)
              and usb.cable.winfo_rooty() + usb.cable.winfo_height() <= w.root.winfo_rooty() + w.root.winfo_height(),
              'usb: all of the page fits, %s' % what)
    check(usb.frame.winfo_ismapped() and not app.side.winfo_ismapped() and not app.screen.winfo_ismapped(), 'home: only the USB stick is seen')
    check(usb.frame.tk_focusNext() == usb.start, 'home: the Tab key begins with Start')
    check(usb.at == 'home' and list(usb.cards) == ['nbt', 'cic'] and 'Coming soon' in words(usb.cards['cic']), 'home: NBT and CIC, the CIC is coming soon')
    w.root.geometry('%dx%d' % w.root.minsize())         # the smallest window it can be
    whole('start')
    usb.cards['cic'].event_generate('<Button-1>')
    w.wait(0.05)
    check(usb.at == 'home', 'home: nobody can choose the CIC')
    usb.cards['nbt'].event_generate('<Button-1>')
    w.wait(0.1)
    check(usb.at == 'make' and usb.kind == 'nbt' and not usb.own and usb.field is None, 'home: a click on NBT, the newest version is chosen')
    usb.home()
    usb.start.invoke()
    w.wait(0.3)
    check(usb.at == 'make' and 'Plug in a USB stick' in words(usb.body) and usb.main.instate(['disabled']), 'usb: no stick there, says so')
    easy.sticks = lambda: [one]
    w.wait(1.4)
    check(usb.name['text'] == 'CARPLAY (E:)' and '122 MB' in usb.state['text'] and usb.drive == 'E:\\' and usb.main.instate(['!disabled']), 'usb: plugged in, seen by itself')
    large = one[:2] + ('exFAT', 5, 64 * 10 ** 9, 1)
    easy.sticks = lambda: [large]
    w.wait(1.4)
    check('Too large' in usb.state['text'] and usb.main.instate(['disabled']) and usb.choose['text'] == 'Change', 'usb: too large to be formatted for the car')
    wrong, real_ask, asked, formatted = one[:2] + ('exFAT', 5, 16 * 10 ** 9, 7), app.ask, [], []
    easy.sticks = lambda: [wrong]
    w.wait(1.4)
    check('has to be formatted' in usb.state['text'] and usb.main.instate(['!disabled']) and usb.main['text'] == 'Format and make the stick'
          and not usb.wipe.winfo_ismapped(), 'usb: a stick the car cannot read, one button does it all')
    whole('a stick to be formatted')
    order, real_make, real_fetch = [], easy.make_stick, easy.fetch_version
    easy.format_stick = lambda stick, log: order.append('format') or formatted.append(stick) or 'G:\\'
    easy.fetch_version = lambda link, log, progress=None: order.append('download')
    easy.make_stick = lambda kind, path, log, progress, link=None: order.append((kind, path)) or '2026.12.28.182'
    for answer in (False, True):
        app.ask = lambda title, text, yes, careful=False, more=(): asked.append((title + text, yes, careful)) or answer
        w.do(usb.main.invoke)
        w.wait(0.4)
        check(formatted == [wrong] * answer and usb.at == ('out' if answer else 'make'), 'usb: formatted only after a yes, %s' % answer)
    check(order == ['download', 'format', ('nbt', 'G:\\')], 'usb: the download, then the format, then the stick %s' % order)
    check('CARPLAY (E:)' in asked[0][0] and '16 GB' in asked[0][0] and 'Used: 16 GB' in asked[0][0] and 'cannot get it back' in asked[0][0]
          and 'Delete everything' in asked[0][0] and asked[0][1:] == ('Delete and continue', True), 'usb: says what will be deleted')
    # no internet: the stick stays as it is
    easy.fetch_version = lambda link, log, progress=None: (_ for _ in ()).throw(easy.InstallError('No internet.'))
    usb.make()
    w.until(lambda: usb.wrong == wrong)
    w.do(usb.main.invoke)
    check(usb.at == 'stop' and len(formatted) == 1 and 'No internet' in usb.text['text'], 'usb: without internet nothing is deleted')
    # the removal stick needs no download
    del order[:]
    usb.make('nbt-off')
    w.until(lambda: usb.wrong == wrong)
    w.do(usb.main.invoke)
    check(order == ['format', ('nbt-off', 'G:\\')] and usb.at == 'out', 'usb: the removal stick, formatted first %s' % order)
    easy.make_stick, easy.fetch_version = real_make, real_fetch
    usb.make()
    # the right format, but an old file for the car is on it: the app offers to format that one too
    real_way, blocked = easy.in_the_way, [('An old file is in the way.', 'There is an old file for the car on it (UPD99999.BIN).')]
    easy.sticks, easy.in_the_way = lambda: [one], lambda stick: blocked[0]
    w.until(lambda: 'in the way' in usb.state['text'])
    check('has to be formatted' in usb.state['text'] and usb.main['text'] == 'Format and make the stick' and usb.choose['text'] == 'Change', 'usb: an old file is in the way, the big button formats')
    whole('an old file on the stick')
    easy.format_stick = lambda stick, log: formatted.append(stick) or blocked.__setitem__(0, None) or stick[0]
    w.do(usb.ask_format)
    w.until(lambda: usb.at == 'make' and usb.drive)
    check(formatted[-1] == one and 'UPD99999.BIN' in asked[-1][0] and 'cannot get it back' in asked[-1][0], 'usb: says which file, deletes it only after a yes')
    check(usb.main.instate(['!disabled']) and usb.state['text'] == 'Formatted and ready' and usb.main['text'] == 'Make the stick', 'usb: ready after that, and says so')
    # a stick that is ready can be formatted too
    check(usb.wipe.winfo_ismapped() and usb.choose['text'] == 'Change', 'usb: Format is always there')
    whole('a stick that is ready')
    app.ask = lambda title, text, yes, careful=False, more=(): asked.append((text, yes, careful)) and False
    count = len(formatted)
    w.do(usb.wipe.invoke)
    check(len(formatted) == count and usb.at == 'make' and 'as it is' in asked[-1][0] and asked[-1][2], 'usb: nothing is formatted without a yes')
    app.ask = lambda title, text, yes, careful=False, more=(): asked.append((text, yes, careful)) or True
    easy.sticks = lambda: [large]
    w.until(lambda: 'Too large' in usb.state['text'])
    check(not usb.wipe.winfo_ismapped(), 'usb: no Format for one that is too large')
    easy.in_the_way = real_way
    check([easy.used(one[:2] + part) for part in (('NTFS', 13 * 10 ** 9, 16 * 10 ** 9, 1), ('FAT32', 100, 200, 1), ('FAT32', 200, 200, 1), ('', 0, 200, 1))]
          == ['Used: 3 GB.', 'Used: less than 1 MB.', 'Used: less than 1 MB.', ''], 'used: how much is on it')
    easy.sticks = lambda: [wrong]
    w.until(lambda: usb.wrong == wrong)
    easy.format_stick = lambda stick, log: (_ for _ in ()).throw(easy.InstallError('Another program is using this stick.'))
    easy.fetch_version = lambda link, log, progress=None: None
    w.do(usb.main.invoke)
    easy.fetch_version = real_fetch
    check(usb.at == 'stop' and 'Another program' in usb.text['text'] and usb.cable.instate(['!disabled']), 'usb: not formatted, says why')
    app.ask = real_ask
    usb.make()
    w.wait(0.3)
    easy.sticks = lambda: [one, ('F:\\', '', 'FAT32', 8 * 10 ** 9, 8 * 10 ** 9, 2)]
    w.wait(1.4)
    check('2 USB sticks' in usb.name['text'] and usb.main.instate(['disabled']), 'usb: two sticks, one has to be chosen')
    was_there, stick = stick, 'F:/some folder'
    usb.choose.invoke()
    check('initialdir' in asked_drive[0] and 'F:' in usb.name['text'] and usb.main.instate(['!disabled']), 'usb: chosen by hand %s' % usb.name['text'])
    easy.sticks = lambda: [one]
    w.wait(1.4)
    check(usb.drive == 'E:\\' and usb.by_hand is None, 'usb: the chosen one was pulled out')
    easy.sticks = lambda: []
    w.wait(1.4)
    check(usb.drive is None and usb.main.instate(['disabled']), 'usb: all of them were pulled out')
    easy.sticks = lambda: [one]
    w.wait(1.4)
    stick = was_there

    made, calls = easy.make_stick, []
    easy.make_stick = lambda kind, path, log, progress, link=None: calls.append((kind, path, link)) or ('2026.12.28.182' if kind == 'nbt' else '')
    address = 'https://github.com/valinet/nbt-aacp/releases/tag/v2026.12.28.182-94fa753f'
    for kind, own in (('nbt', False), ('nbt', True), ('nbt-off', False)):
        usb.foot[1].invoke() if kind == 'nbt-off' else usb.make()
        if kind == 'nbt':
            if usb.own != own:
                usb.other.invoke()
        w.wait(0.3)
        check(usb.own == own or kind == 'nbt-off', 'usb: %s chosen' % own)
        check(bool(usb.field) == own, 'usb: a field only for the link')
        whole('before, %s %s' % (kind, own))
        if own:
            w.root.clipboard_clear()
            w.root.clipboard_append(' %s\n' % address)
            usb.paste()
        removes = 'remov' in ' '.join(words(usb.body) + [usb.main['text']]).lower()
        w.do(usb.main.invoke)
        text = ' '.join(words(usb.body))
        check(usb.at == 'out' and ('Version 2026.12.28.182 ' in text) == (kind == 'nbt'), 'usb: ready, %s' % kind)
        check(removes == ('removal stick is ready' in text) == (kind == 'nbt-off'), 'usb: a stick that removes says so, %s' % kind)
        check('ejected already' in text, 'usb: ejected by the app')
        whole('ready, %s %s' % (kind, own))
        w.wait(1.3)
        check(usb.at == 'out' and usb.was_in, 'usb: waits as long as the stick is in')
        if own:
            usb.main.invoke()
        else:
            easy.sticks = lambda: []
            w.wait(1.4)
            easy.sticks = lambda: [one]
        text = ' '.join(words(usb.body))
        check(usb.at == 'done' and 'Now go to your car' in text and usb.look is None, 'usb: pulled out or Next, then the steps for the car, %s' % kind)
        whole('in the car, %s %s' % (kind, own))
        check(('Lock the car' in text) == (kind == 'nbt') and ('then Reboot' in text) == (kind == 'nbt-off'), 'usb: how iDrive starts anew, %s' % kind)
        if kind == 'nbt':
            usb.switch.invoke()
            w.wait(0.1)
            text = ' '.join(words(usb.body))
            check('then Reboot' in text and 'Lock the car' not in text, 'usb: CarPlay is in the car already')
            whole('in the car already')
    check(calls == [('nbt', 'E:\\', None), ('nbt', 'E:\\', address), ('nbt-off', 'E:\\', None)], 'usb: each writes its own stick %s' % calls)
    usb.main.invoke()
    usb.start.invoke()
    check(usb.kind == 'nbt', 'usb: after a removal stick, NBT installs again')

    def give(link):
        usb.link.set(link)
        usb.make()
        usb.pick(True)
        w.wait(0.3)
    for link in ('', 'https://example.com/x'):
        give(link)
        usb.write()
        check(len(calls) == 3 and usb.at == 'stop' and 'This link does not work' in words(usb.body) and 'github.com' in usb.text['text'], 'usb link: not to GitHub, nothing written')
        whole('a link that does not work')
    was, asked = app.ask, []
    for answer in (False, True):
        app.ask = lambda title, text, yes, careful=False, more=(): asked.append((text, careful)) or answer
        give('https://github.com/zikson/nbt-aacp/releases')
        w.do(usb.write) if answer else usb.write()
        check(len(calls) == 3 + answer and 'zikson/nbt-aacp' in asked[-1][0] and asked[-1][1], 'usb link: not from valinet, asked first, %s' % answer)
    app.ask = was
    usb.own, seen, seen_it = False, [], threading.Event()

    def slow(kind, path, log, progress, link=None):
        for part in (2, 6):
            progress(part * 10 ** 6, 6 * 10 ** 6)
            seen_it.wait(20)
            seen_it.clear()
    easy.make_stick, easy.eject = slow, lambda root: False
    usb.make()
    w.wait(0.3)
    usb.write()
    for word in ('2.0 of 6.0 MB', 'Writing'):
        w.until(lambda: word in usb.text['text'])
        w.wait(0.3)
        seen.append((usb.text['text'], usb.bar.part, usb.bar.canvas.winfo_ismapped(), usb.cable.instate(['disabled'])))
        seen_it.set()
    w.idle()
    check('2.0 of 6.0 MB' in seen[0][0] and abs(seen[0][1] - 1 / 3) < 0.01 and seen[0][2] and seen[0][3], 'usb: how much of the download is here %s' % (seen[0],))
    check('Writing' in seen[1][0] and seen[1][1] is None and usb.at == 'out' and usb.bar.next is None and usb.copying.next is not None and usb.cable.instate(['!disabled']), 'usb: then the stick, then the bar is gone')
    check(any(easy.NOT_OUT in text for text in words(usb.body)), 'usb: Windows did not let it go, says so')
    usb.cable.event_generate('<Enter>')
    check(str(usb.cable['cursor']) == easy.HAND, 'buttons: a hand over them')
    easy.make_stick = made
    easy.sticks = lambda: []
    usb.make()
    w.wait(0.3)
    usb.browse()
    w.do(usb.write)
    check(usb.at == 'stop' and 'The stick is not ready' in words(usb.body), 'usb: a folder is refused')
    app.app_out = '9.9'
    usb.make()
    w.wait(0.1)
    check('newer Easy AACP: 9.9' in usb.newer['text'], 'usb: a newer app is named')
    app.app_out = None
    usb.home()
    check(usb.look is None and usb.copying.next is None, 'usb: only the pages that need it look for sticks and move')
    usb.cable.invoke()
    w.wait(0.1)
    check(app.side.winfo_ismapped() and app.screen.winfo_ismapped() and not usb.frame.winfo_ismapped(), 'home: the cable is behind its button')
    app.busy = True
    app.refresh()
    check(str(app.usb['state']) == 'disabled', 'home: not while something runs over the cable')
    app.busy = False
    app.refresh()
    app.usb.invoke()
    w.wait(0.05)
    check(usb.frame.winfo_ismapped(), 'home: and back')
    app.show_cable()

    app.show_tested()
    app.show_texts()
    w.wait(0.1)
    check(len(w.windows()) == 2, 'tested, full texts: open')
    for window in w.windows():
        window.destroy()
    app.get_help()
    check(opened[-1] == easy.HOME + '#help' and w.root.clipboard_get().startswith(easy.TITLE), 'help: the details are copied, the page opens')

    easy.newer_app = lambda fetch=None: '9.0'
    w.step(1)
    check(w.title == 'Downloaded' and 'newer version of this app: 9.0' in w.text and app.help.winfo_ismapped(), 'a newer app: said after the download')
    app.help.invoke()
    check(opened[-1] == easy.HOME + '/releases', 'a newer app: its page opens')
    w.connect()
    check(not app.help.winfo_ismapped(), 'a newer app: the button goes with the next step')

    app.online = [{'tag_name': 'v2026.12.14.40-cccc', 'prerelease': True}, {'tag_name': NEW}, {'tag_name': OLD}]
    app.refresh()
    lines = app.choice['values']
    check('recommended' in lines[0] and NEW[1:] in lines[0] and 'test version' in lines[1] and 'not downloaded' in lines[2],
          'versions: which is recommended, which a test %s' % (lines,))

    for _ in range(3):
        try:
            raise ValueError('made up')
        except ValueError:
            app.unexpected(*sys.exc_info())
    log = app.output.get('1.0', 'end')
    check(log.count('a fault in the window') == 1 and 'Get help' in w.text, 'a fault in the window: said, and once')
    check('made up' in app.kept.path.read_text() and PASSWORD not in app.kept.path.read_text(), 'the session log: has it, and no password')
    w.close('helpers')


if __name__ == '__main__':
    # The closed windows stay in memory. Else Python may clear one away in a thread of the next, which then waits a second
    # for each of its pictures. The app has one window and Tk's own loop, so no such wait.
    gc.disable()
    tests = {f.__name__[5:]: f for f in (test_order, test_any_order, test_damaged, test_lost, test_waits,
                                         test_newer_installer, test_unlock, test_unlock_closed_early, test_questions, test_helpers,
                                         test_switched_off, test_only_good_one)}
    for name in sys.argv[1:] or tests:
        tests[name]()
    print('FAILED: %d' % len(FAILED) if FAILED else 'all passed')
    sys.stdout.flush()
    os._exit(1 if FAILED else 0)
