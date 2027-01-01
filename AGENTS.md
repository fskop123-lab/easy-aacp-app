# For everybody who works on this repository, people and AI agents

**Here to make a USB stick for a car owner?** That is another page: [docs/AI-AGENTS.md](docs/AI-AGENTS.md).

## What this is

**Easy AACP** is an app for Windows and Mac, for BMW owners who are not technicians. It installs the CarPlay and Android Auto software of other
projects: for now only valinet's, on the NBT (iDrive 4). The CIC (iDrive 3) is "Coming soon": the app makes no stick for it, and no text
may promise one. The app has none of the software in it: it downloads releases. Improve the software in the car in its own repository.

| File | What |
|---|---|
| `app/easy_aacp.py` | The app: window, download, messages. `VERSION`, `NEWEST`, `INSTALLERS`, `TESTED` are at the top |
| `app/roots.py` | The certificate authorities GitHub uses: some computers do not have them yet. Data only |
| `app/windows_https.py` | Downloads through Windows itself where Python's check fails. Windows checks the certificate; never switch that off |
| `app/cars.py` | Which head unit is it, does it work. Knowledge only |
| `app/usb_stick.py` | Sticks for installing without the cable. NBT: valinet's newest release that fits, or the one of a pasted link. CIC: coming soon, not offered |
| `app/mac_stick.py` | USB sticks on a Mac, through Apple's `diskutil`: find, format, eject. Not sure means no |
| `app/stick.py` | The same stick without a window, for agents: `list` and `make` |
| `app/nbt_aa_installer_150.py` | valinet's installer of 2026.12.24.150, unchanged, only for its USB function |
| `app/nbt_ssh_unlock.py` | The one-time SSH step, for "Unlock SSH (first time)" |
| `app/check_upstream.py` | For the owner: is there a release of valinet the app cannot use |
| `app/test_*.py` | Tests, all without a car |
| `tools/same_stick.py` | Not part of the app: does a new installer of valinet's make the same stick as our copy |
| `tools/old_version_stick.py` | Not part of the app: a stick for cars with a version from before 2026.12.24 |
| `app/build_windows.ps1`, `build_msi.py` | Building the Windows app, `Easy-AACP.msi`: what is in it, and how it installs |
| `app/windows_start.py` | What the shortcuts of the installed Windows app open. Lets only one be open, and closes it before an update |
| `app/test_msi.ps1` | Installs the finished `.msi`, starts the app, takes a picture, uninstalls it, looks for anything left |
| `app/build_mac.sh`, `easy_aacp_mac.spec`, `easy.ico` | Building the Mac app, and the icon of both |
| `RELEASE_NOTES.md` | Text of the next release |
| `.github/workflows/windows-app.yml` | Tests on Windows and two Macs, Windows app, Mac app, draft release |
| `.github/workflows/upstream-watch.yml` | Daily look at valinet's releases |
| `README.md` | The front page |
| `docs/` | [Compatibility](docs/COMPATIBILITY.md), [roadmap](docs/ROADMAP.md), [updating](docs/UPDATING.md) |

## Rules

**This software runs in real cars. A mistake can leave somebody with a dead screen.**

1. **`app/nbt_aa_installer.py` stays byte for byte valinet's.** It is what writes to the car. It only changes by taking over a
   newer one of his: [docs/UPDATING.md](docs/UPDATING.md). `test_easy_aacp.py` checks it.
2. **Do not change `app/nbt_ssh_unlock.py`, or any command that is sent to the car,** without the
   owner's clear yes for that change.
3. **Nothing public without the owner's yes:** no push to a public branch, no release, no issue, no comment. Ask with what
   changes and where it goes. A finished task, a green test or a reminder of a tool is not a yes.
4. **Infotainment only,** on cars of the user or with the owner's permission. No ways around security locks, activation codes,
   speed locks or theft protection, and no files, keys or certificates that belong to others.
5. **Say what is proven.** "Tested" means on a real car or, for what needs no car, on real Windows. The pretend car of the tests does
   not count. `TESTED` in `easy_aacp.py` and the table of the front page say the same (a test compares them).
6. **Branches:** `main` is what people get. It may hold things not tried in a car yet, when it uses the original projects' own way
   and says so. Own experiments (a new HUD display, for example) go into `experimental`.
7. **No personal data** in code, commits, logs, pictures: VIN, names, e-mail addresses, street names, Wi-Fi names, passwords. The
   app itself must not store or send any of it either. The reply of a BMW on the network contains the VIN: keep the address only.
8. **Do not merge valinet's changes by the way.** That is a task of its own.

## How the app is made

- Python 3.9+, `tkinter`, and `paramiko` 3.x (version 4 cannot talk to the NBT any more). Nothing else.
- Work happens in a thread (`App.work`). It talks to the window only through the queue that `App.pump` empties. Never touch a
  widget from a thread.
- Everything that goes wrong becomes one short title and one text that says **what it means for the car and what to do next**
  (`Trouble`, `Stages`, the `left_...` functions). Only write what the order of the steps in `nbt_aa_installer.py` makes certain.
- A download counts only after its SHA-256 fits. Releases that need another way to install are not offered.
- A pasted link (only for the stick) goes through the same checks. If it is not valinet/nbt-aacp, the app asks first. The app never
  chooses another project by itself.
- Buttons that change the car are not blocked for people who know what they do. They explain and ask.
- Colors in `UI`, sizes through `px()` (sharp at 100 to 200 %), and the window must fit 1366 x 768.
- The Windows app is one `.msi`, for the user only: no administrator, no questions, and it opens the app at the end. In it are Python's own signed
  `pythonw.exe` and our `.py` files. **No `.exe` of our own**, also not with PyInstaller: Defender took those for a virus. `UPGRADE_CODE` in
  `build_msi.py` stays the same for ever, or an update would install a second app next to the first.
- Texts for people without technical knowledge: short, the important word in bold, no jargon, no "simply".

## Working on it

```
pip install "paramiko>=3.4,<4"
cd app
python easy_aacp.py                  the app
python test_easy_aacp.py             download, install, errors, on a pretend car
python test_nbt_ssh_unlock.py       the SSH step
python test_companion.py            car check, versions, USB sticks, texts that must agree
python test_mac_stick.py            which disk is a USB stick, stick.py. On a Mac also a real disk image
python test_window.py      the real window, clicked through. On Linux: xvfb-run -a python test_window.py
```

`test_window.py` takes names of parts, to run one of them or several next to each other.

1. Run all five before and after. For a bug: first a test that shows it.
2. Changed the window? Look at it, at 100 % and at 150 %.
3. Changed what the app can do? Then `README.md`, `RELEASE_NOTES.md` too.
4. Small commits that say what changes for the user. Read the whole diff once for personal data before anything goes out.
5. Changed how the Windows app is built? `app\build_windows.ps1`, then `app\test_msi.ps1`. It needs Python 3.12: later ones cannot write an `.msi`.
6. A release: scan the finished `Easy-AACP.msi`, that very file, with Microsoft Defender switched on, and again some hours later,
   before it goes public. 1.0-beta7 was clean at first and called a virus an hour later. Do not build one self-unpacking `.exe` again. Never ask anybody to switch their virus scanner off.

## Words

**NBT, CIC, NBT Evo**: generations of BMW head units, see [compatibility](docs/COMPATIBILITY.md). **ENET cable**: OBD plug
to network plug. **Coding**: switching functions of the car with a tool like E-Sys. **Slot a / b**: the two places for a version on
the car, one of them is running. **Proven**: a version that ran for 2 minutes. **Release**: valinet's, unless "of the app".
