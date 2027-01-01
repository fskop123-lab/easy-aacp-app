# Taking over a new release of valinet

The app needs no update for most of valinet's releases. For a USB stick, and on **Get version** with the cable, it asks GitHub and takes the newest release
it can install. Work is only needed when valinet's **installer** changed, because this app installs with its own copy of it
(`app/nbt_aa_installer.py`), never with one it downloaded.

## How you notice

- The **upstream-watch** action looks every day, and when you start it by hand (Actions > upstream-watch > Run workflow). It
  opens one issue when the cable part cannot install the newest normal release (test versions do not count), and one when the USB stick part cannot use it. Each only
  once, until somebody did something about it. GitHub turns scheduled actions off after 60 days without a change in the repository.
- Or by hand: `python app/check_upstream.py`

Until somebody does the steps below, the app goes on offering the last release it can install. Nobody gets stuck.

This only reports, on purpose. Taking over a new way to write to a car is a decision for a person who has read it.

## What to do

1. **Read what changed.** The release notes, and:

   ```
   git remote add upstream https://github.com/valinet/nbt-aacp      (once)
   git fetch upstream
   git show upstream/main:installer/nbt_aa_installer.py > /tmp/new.py; diff app/nbt_aa_installer.py /tmp/new.py
   ```

2. **Only the hash is new, the way to install is the same?** (Texts, a fix.) Copy the file over, unchanged:
   `git show upstream/main:installer/nbt_aa_installer.py > app/nbt_aa_installer.py`. Add its SHA-256 at the top of `INSTALLERS` in
   `app/easy_aacp.py` and raise `NEWEST`. `test_easy_aacp.py` prints the hash and fails until it is there.
3. **It installs in another way?** Then also go through these, they are written for the way before:
   - `Stages` and the `left_...` functions in `easy_aacp.py`: what a broken cable means for the car at each moment
   - `wait_until_good`: how the app knows that the new version runs
   - `go_back` and `previous_slot`: the way back
   - `switched_off` and `install_version`: how the app sees that the car starts nothing on purpose, and which slot it then installs into
   - `OPTIONS`: which files the car's `boot.sh` looks for
   - `NEEDS` and the front page, if the car needs something else than before
4. **Refresh the versions owners reported** in `app/cars.py` from valinet's `docs/COMPATIBILITY.md`, with the date in
   `SEEN`.
5. **Run all tests** (see [AGENTS.md](../AGENTS.md)).
6. **Try it on a real car** before `NEWEST` goes up in a published version: install, restart, 2 minutes, back to previous
   version, uninstall. Then change the lines in `TESTED`.
7. **Publish** (below).

## The USB stick part

It takes valinet's newest **normal** release by itself, not his test versions. Nobody of this project has looked at that release
before somebody puts it in a car: the app trusts valinet's own testing there. It checks that

- the download fits its SHA-256,
- the installer in it makes sticks exactly like our copy, `app/nbt_aa_installer_150.py`: `STICK_CODES` in `usb_stick.py` are hashes of
  the functions and paths that decide what lands in the car (`STICK_PARTS`). The app only reads that installer, it never runs it,
- there is a known place for every file of the release.

Otherwise it takes the release before, at the end `NBT_TAG` in `usb_stick.py`, the last one somebody looked at. **The issue "The USB stick
part stays at ..." is there?** Then:

1. Read what changed in those functions, and why.
   Only written in another way? `python tools/same_stick.py <tag>` makes the update file with his installer and with ours and
   compares every byte. The same for each release that has it: add the code it prints to `STICK_CODES`, and step 2 is not needed.
2. Copy his new installer over ours unchanged, under a new name, and change the import, `STICK_CODE`, `NBT_TAG` and `STICK_PARTS` when
   there are new functions. `test_companion.py` has the SHA-256 of the file and checks `STICK_CODE`.
3. Run all tests, make a stick, try it in a real car, publish.

**A pasted link** goes another way (`get_linked` in `easy_aacp.py`): that version, also a test build, from any project on GitHub. It needs a
`-python.zip`, a checksum that fits (the project's `SHA256SUMS.txt`, or GitHub's own when there is no such list), an installer that makes
sticks like ours or none at all, a known place for every file, and a loader of 2026.12.24 or newer. If it does not come from valinet/nbt-aacp,
the app asks first. Nobody of this project has looked at such a version.

**A bad release of valinet?** He takes it back or marks it as a test version: from then on the app does not use it any more.

## Open: 2026.12.24.150 and later

State 25 December 2026: the app stops at **2026.12.14.48**. From .150 on:

- The installer puts most files into a waiting folder on the head unit, and a new service there moves them into place at the next
  start. The loader and its manifest are still written at once. The package still calls itself `slots`, so that word does not
  tell the two ways apart.
- It brings files for `/var/opt/sys` too, outside the two folders the older installer allows itself.
- New next to it: installing from a USB stick, and a way without coding ("SRM"). valinet calls both new, with only a few cars so
  far, and [the document about SRM](https://github.com/valinet/nbt-aacp/blob/main/docs/SRM.md) "experimental". The release notes
  also say that the last fixes were mostly tested on a PC.
- Reports of the first day: works on an F30 of 2013. One 2012 car on which SRM cannot start. One i3 of 2017 on which the check
  after the install never appeared, cause open. One F25 that lost its arrows in the head-up display.
- The author of another fork took three of its changes out again, because the screen flashed and the head unit restarted. Whether
  .150 has a fix for that is not known.
- SRM has no proven way back: `disable_aacp.txt` on a stick (valinet: read too early to work) is looked for by the same file whose loss would stop iDrive from starting. It also
  replaces a file that some SSH unlocks need (port 31).

The app's NBT stick uses the newest normal release, at least **2026.12.25.154** (`NBT_TAG` in `usb_stick.py`). Up to the test version
2026.12.29.199 the part of the installer that writes sticks is the same as in .150. In .203 and .204 it is written in another way, and
makes the same file to the byte (compared on 29 December 2026, on a PC). A stick made with
the button of the app was not tried in a car yet. One made with `tools/old_version_stick.py` put .154 into a 2013 F10 that had
2026.12.13.40, on 28 December 2026. For cars with a version from before 2026.12.24 see
[discussion 426](https://github.com/valinet/nbt-aacp/discussions/426).

**Uninstall of .150 and .154 deletes `/var/opt/sys/srm.cfg`, whoever made it.** SSH opened with a HU Tool file needs that file
([valinet's discussion 294](https://github.com/valinet/nbt-aacp/discussions/294)). The project says it is fixed after .154: take the next release for the
stick, then take the warning out of the app. The uninstall stick is only an order for the loader of .150 and later: older ones do not
know it.

Plan: take over the installer for the cable way first, test it on a car, then raise `NEWEST`. USB stick and SRM only after that,
as a choice of their own, marked experimental, and SRM not for NBT software of 2012.

## Releases of other people

By itself the app offers valinet's releases only. For the USB stick the owner of the car can paste a link to another one, after a
question (above). Others may be added to the app's own list for people who know what they want, one version at a time, when all
of this is true:

1. The package has the same layout, and it comes with an `nbt_aa_installer.py` that is in `INSTALLERS`.
2. Somebody of this project read what is different from valinet's and wrote it down.
3. Repository, version **and SHA-256 are written in our code**. Never "the newest" of a repository we do not know.
4. The license allows it, and its notices are shown.
5. It is about infotainment only. Nothing that gets around a lock or a speed limit of the car.
6. It ran on a real car of ours, and the list says so.

Looked at on 25 December 2026: **none is offered yet.**

| Fork | Why not now |
|---|---|
| [JayJay3071/nbt-android-auto](https://github.com/JayJay3071/nbt-android-auto) v2026.12.14 | The closest one: same layout, same way to install. But all its releases are marked as test versions, this one was tried with CarPlay only, and it has nothing a beginner misses in valinet's .48 |
| [Metsavend/nbt-aacp](https://github.com/Metsavend/nbt-aacp) | The new way to install, no checksum file, and an option that gets around a speed lock |
| [PCichowczyc/nbt-aacp](https://github.com/PCichowczyc/nbt-aacp) | Test builds, tried on one F11 |
| [zikson/nbt-aacp](https://github.com/zikson/nbt-aacp) | Its author says it is not for other cars |
| [aurimelisprojects/nbt-wireless](https://github.com/aurimelisprojects/nbt-wireless) | An add-on, not a full package. Works only with certain versions |

## Publishing a version of the app

1. Set `VERSION` in `app/easy_aacp.py`, update `RELEASE_NOTES.md`, and `TESTED` with the same lines in
   `README.md` (a test compares them).
2. Push it to a branch first, not to main. The **windows-app** action tests and builds. On Windows it also installs `Easy-AACP.msi`, starts it, puts a
   second build over it and uninstalls it. All jobs have to pass. Note the number of that run, from its address.
3. Bring it to main. **Does a download button of `README.md` name another file than the latest release has?** Then everything but `README.md`: the
   button would be dead until step 6.
4. Actions > windows-app > Run workflow, on main, with **draft** on and the number of the run in **from_run**. It makes a draft release with the
   files that were tested there: the Windows app, the Mac app, the Python version and `SHA256SUMS.txt`. Nobody else sees a draft.
5. Scan that very `Easy-AACP.msi` with Microsoft Defender, and again some hours later ([AGENTS.md](../AGENTS.md)). Download it once with a
   browser on a Windows PC and open it, like everybody will: does `README.md` say what really comes up?
6. Read the draft, then **Publish**. Leave "Set as a pre-release" **off**, also for a beta: the download button of the front page
   points to the latest release, and GitHub leaves pre-releases out of that. Was `README.md` left out in step 3? Push it to main now, right away,
   and click both download buttons.
7. The app tells people who have an older version that there is a new one. They download it and double-click it. It takes the place of one that
   came as an `.msi` (1.0-beta9 or later). An older `.exe` or folder stays: the release notes ask people to delete it.
