# Easy AACP: Apple CarPlay and Android Auto for older BMWs

**Put CarPlay or Android Auto on your BMW's original iDrive screen, with a USB stick.** A free Windows app. No command line, no new
screen, no box to wire in.

### [⬇ Download Easy-AACP.exe](https://github.com/fskop123-lab/easy-aacp-app/releases/latest/download/Easy-AACP.exe)

One file, nothing to unpack or install. [All versions, checksums and notes](https://github.com/fskop123-lab/easy-aacp-app/releases)

<img src="docs/images/app.png" width="760" alt="The window for making a USB stick: choose NBT or CIC, then what to do">

> [!WARNING]
> **This is a beta and it changes your head unit, at your own risk.** In the worst case the screen stops working. Use it only
> on a car that is yours or whose owner said yes. See [what is tested](#what-is-tested) before you start.

## Does it work in my car?

Look on the iDrive screen: **Menu > Navigation > OPTION > Navigation system version**.

| You see | Your screen is | This app |
|---|---|---|
| **NEXT** in the map name, a line that starts with **NBT_** | NBT (iDrive 4, about 2012-2016) | ✅ USB stick or cable |
| **PREMIUM** in the map name, wide screen | CIC (iDrive 3, about 2009-2013) | 🧪 USB stick, brand new |
| **EVO** in the map name, or **NBTevo_** | NBT Evo (iDrive 5 and 6, about 2014-2020) | ❌ not yet |
| Anything else | Another head unit | ❌ no |

The app has the same check: click **Does it work in my car?** and type what you see. The year of the car alone does not tell.
More about each kind, and what exists for it: [Compatibility](docs/COMPATIBILITY.md).

## What you need

- A Windows computer
- An empty **USB stick**: FAT32, 32 GB or less
- A USB cable for the phone that carries data
- Once per car: **REMOTE_HMI** turned on in the coding. This app cannot do that, a coding tool can. Leave **TERMINAL_UI** as it is: it is
  not needed, and turning it on gave some owners a black screen
- For **CarPlay on a CIC**: two Apple identity files. The CIC project does not include them, and this app does not have them either

## Install

1. Open the app. Windows warns because it is not signed: *More info > Run anyway*.
2. Click **Install with a USB stick**, choose your screen, then the stick. The app downloads the software, writes it and checks it.
3. In the car, do what the window says.

**NBT: CarPlay does not open after the update?** Tick your phone once: hold **BACK**, press **OPTION**, then *Settings > Connections >
Wired*. That is new in this version.

**NBT owners with an ENET cable** can use the four steps on the left instead. That way needs SSH unlocked, and it can also check the
car, go back to the version before and save logs.

## What is tested

| | |
|---|---|
| CarPlay and Android Auto on the original NBT | Reported by owners |
| Download, check and choice of versions, on Windows | Tested |
| Connect, install, restart and the 2-minute check with this app | Not on a real car yet |
| Back to previous version, uninstall and save logs with this app | Not on a real car yet |
| Unlock SSH with this app | Not on a real car yet |
| Emergency USB stick | Not on a real car yet |
| Install with a USB stick, NBT and CIC | Not on a real car yet |

"Reported by owners" means valinet's own installer: [133 reports, 118 of them working](https://github.com/valinet/nbt-aacp/blob/main/docs/COMPATIBILITY.md)
(24 December 2026). This app puts the same software on the car.

## If something goes wrong

- **NBT:** a new version that does not start properly is left out at the next start, and the car uses the version before, if there
  is one.
- **The CIC menu says "CIC Unsupported":** often only REMOTE_HMI is off in the coding. Turn it on, restart iDrive, look again.
- **The volume knob does not restart the NBT:** if CarPlay was in the car before, hold **BACK**, press **OPTION**
  and choose **Reboot**, under Settings or Advanced.
- **You want it gone:** the app makes a stick that removes it. For CarPlay on a CIC, the menu in the car has **Uninstall**. On an NBT
  that stick needs 2026.12.24 or newer in the car, and it can close SSH that was opened with a HU Tool file. For an update you do not
  have to remove anything.
- **Nothing shows up:** most often REMOTE_HMI is off in the coding.

## Help

- [Open an issue](https://github.com/fskop123-lab/easy-aacp-app/issues/new/choose). In the app, **Get help** copies the details to
  paste there. Never post your VIN, or a photo with your number plate on it.
- It worked? [Tell others](https://github.com/fskop123-lab/easy-aacp-app/issues/new/choose), that helps the most.
- Sound, wireless or cluster on the NBT: [valinet's guide](https://github.com/valinet/nbt-aacp#troubleshooting). Wireless needs one
  of [these small Wi-Fi sticks](https://github.com/valinet/nbt-aacp/blob/main/docs/WIRELESS.md).

## Who made the software in the car

This app only makes it easy to install. The hard part is the work of:

- **NBT:** [valinet and contributors](https://github.com/valinet/nbt-aacp), based on
  [JayJay3071's nbt-android-auto](https://github.com/JayJay3071/nbt-android-auto) and
  [nanaisu's NBT-AAD](https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)
- **CIC, CarPlay:** [wdijahah](https://github.com/wdijahah/bmw-cic-mmi)
- **CIC, Android Auto:** [josemalm32](https://github.com/josemalm32/bmw-cic-androidauto)

The app downloads it from their own pages, unchanged. Like it? Give them a star too.

Free for noncommercial use: [PolyForm Noncommercial 1.0.0](LICENSE), see [NOTICE.md](NOTICE.md). Not for sale. Not affiliated with
BMW, Apple or Google.

**For developers:** [AGENTS.md](AGENTS.md) (start here, also for AI agents), [roadmap](docs/ROADMAP.md),
[how to take over a new release](docs/UPDATING.md). Own ideas and experiments: branch `experimental`.
