# Easy AACP: Apple CarPlay and Android Auto for older BMWs

**Put CarPlay or Android Auto on your BMW's original iDrive screen, with a USB stick.** A free Windows app.

### [⬇ Download Easy-AACP.exe](https://github.com/fskop123-lab/easy-aacp-app/releases/latest/download/Easy-AACP.exe)

One file, nothing to unpack or install. [All versions, checksums and notes](https://github.com/fskop123-lab/easy-aacp-app/releases)

> [!WARNING]
> **This is a beta and it changes your head unit, at your own risk.** In the worst case the screen stops working. Use it only
> on a car that is yours or whose owner said yes. Read [what is tested](#what-is-tested) before you start.

## Does it work in my car?

Look on the iDrive screen: **Menu > Navigation > OPTION > Navigation system version**.

| You see | Your screen is | This app |
|---|---|---|
| **NEXT** in the map name, a line that starts with **NBT_** | NBT (iDrive 4, about 2012-2016) | **Yes** |
| **PREMIUM** in the map name, wide screen | CIC (iDrive 3, about 2009-2013) | Coming soon |
| **EVO** in the map name, or **NBTevo_** | NBT Evo (iDrive 5 and 6, about 2014-2020) | No |
| Anything else | Another head unit | No |

The year of the car alone does not tell. More about each screen: [Compatibility](docs/COMPATIBILITY.md).

## What you need

- A Windows PC, laptop or desktop
- An empty **USB stick**, 32 GB or less
- A USB cable for the phone that carries data, not only power

> [!IMPORTANT]
> **Your car may need a one-time coding first.** **REMOTE_HMI** has to be on, or nothing shows up. Many cars have it on already.
> This app cannot turn it on: that takes a coding tool such as E-Sys, or somebody who codes BMWs.
>
> **Leave TERMINAL_UI as it is.** CarPlay works without it, and turning it on gave
> [some owners a black screen](https://github.com/Kammelleon/myNBT-iD4-Apps/releases/tag/v1.3.1).

## Install

**On the PC**

1. Open the app. Windows warns because the app is not signed: *More info > Run anyway*.
2. Under **NBT** click **Start**.
3. Plug in the USB stick. The app finds it by itself. Is it not FAT32? Then the app can format it, which deletes what is on it.
4. Click **Make the stick**. The app downloads the newest version, writes the stick, checks it and ejects it.

**In the car**

1. Park outside. Leave the engine running. Wait until iDrive is up, then put the stick in.
2. **Settings > Software update > Update software.** An error comes up ("Operation currently not available"). **That is normal.**
3. Wait 60 seconds. Take the stick out. Close the message.
4. Now iDrive must restart for real. Ignition off and on is not enough.
   - **First install:** engine off, lock the car and keep the key away, 10 to 30 minutes, until the light of the Start/Stop button is off.
   - **CarPlay from this project is in the car already:** hold **BACK**, press **OPTION**, then **Settings**. **Reboot** is under System
     or Advanced.
5. Ignition on for 3 minutes. A red box at the bottom counts down for 2 minutes, then it is green for 10 seconds. **Do not switch off
   before that,** or the car does not start this version again. No box after 3 minutes? Go on with the next step.
6. Plug in the phone. CarPlay does not open? Hold **BACK**, press **OPTION**, then **Settings > Connections > Wired**, and tick your phone.

**For an update,** make a new stick the same way. You do not have to remove anything first.

**Is there a version from before 2026.12.24 in your car?** To see it: hold **BACK**, press **OPTION**, then **Settings > About**. Then this
stick may do nothing.
[This method](https://github.com/valinet/nbt-aacp/discussions/426) worked in one car.

## Questions

- **Do I need Python, SSH, a special cable or an account?** No, not for the stick.
- **Do I need internet?** Only on the PC, while the app makes the stick. The app has no server: it downloads directly from GitHub, over
  your own connection.
- **Which stick?** Any of 32 GB or less, best empty. It has to be FAT32. If it is not, the app offers to format it.
- **Wireless CarPlay?** Needs one of [the small Wi-Fi sticks on valinet's list](https://github.com/valinet/nbt-aacp/blob/main/docs/WIRELESS.md),
  roughly 13 to 25 US dollars. Check the exact model before you buy.
  The T2U v3 and T2U Plus on that list need 2026.12.26.166 or newer, which is still a test version.
- **Another version, or a test build?** Click **Use my own link** and paste the address of the project or of one release.
  valinet's releases work, and those of others that are packed the same way (2026.12.24 or newer). JayJay's newest one, 2026.12.14, is
  too old for a stick. Not from valinet? The app asks first. It checks that the download is complete, not that the version is good.
- **I have an ENET cable?** Click **Use an ENET cable instead** at the bottom. That needs SSH unlocked, and installs only up to version 2026.12.14.48.
- **CIC?** Coming soon.

## What is tested

| | |
|---|---|
| CarPlay and Android Auto on the original NBT | Reported by owners |
| Download, check and choice of versions, on Windows | Tested |
| Connect, install, restart and the 2-minute check with this app | Not on a real car yet |
| Back to previous version, uninstall and save logs with this app | Not on a real car yet |
| Unlock SSH with this app | Not on a real car yet |
| Install with a USB stick | Not on a real car yet |

On 28 December 2026 a USB stick updated a 2013 F10 from 2026.12.13.40 to 2026.12.25.154 without a cable. It was made with a
[script for old versions](tools/old_version_stick.py), not with the button of the app.

"Reported by owners" means with valinet's own installer: [133 reports, 118 of them working](https://github.com/valinet/nbt-aacp/blob/main/docs/COMPATIBILITY.md)
(24 December 2026).

## If something goes wrong

- **Nothing changed after the stick:** most often iDrive has not restarted for real. Do step 4 in the car again, with the stick out.
  Or this version was in the car already: then there is nothing to do.
- **Nothing shows up after the restart:** most often REMOTE_HMI is off in the coding. Or the car was switched off before the box was green:
  then the same stick again does nothing. The way out should be the stick that removes CarPlay, a real restart, then the install stick
  again. Nobody has tried that in a car yet, so ask first.
- **The new version does not start properly:** the car leaves it out at the next start and uses the version before, if there is one.
- **The screen stays black or restarts again and again:** take the stick out, lock the car and keep the key away for 30 minutes, then look
  again. The car should then leave the new version out. Still bad? Message me before you try anything else.
- **You want it gone:** click **Remove CarPlay from a car** at the bottom of the app. That makes a stick that removes it. The car needs 2026.12.24 or newer for that. This stick can close SSH
  that was opened with a HU Tool file.

## Help

- **Message me:** [TikTok @f10kerm](https://www.tiktok.com/@f10kerm) or [Instagram @f10kerm](https://www.instagram.com/f10kerm/). You need no
  GitHub account.
- **On GitHub:** [open an issue](https://github.com/fskop123-lab/easy-aacp-app/issues/new/choose). In the app, **Get help** copies the
  details to paste there. It worked? Tell us there too.
- An old version (before 2026.12.24) in the car: [this method](https://github.com/valinet/nbt-aacp/discussions/426), or ask me.
- Sound, wireless or cluster: [valinet's guide](https://github.com/valinet/nbt-aacp#troubleshooting).

Never post your VIN, or a photo with your number plate on it.

## Who made the software in the car

[valinet and contributors](https://github.com/valinet/nbt-aacp), based on
[JayJay3071's nbt-android-auto](https://github.com/JayJay3071/nbt-android-auto) and
[nanaisu's NBT-AAD](https://github.com/Sq00ky/Supra-iDrive6-Android-Auto). Like it? Give them a star.

## License

Free for noncommercial use: [PolyForm Noncommercial 1.0.0](LICENSE), see [NOTICE.md](NOTICE.md). Not for sale. Not affiliated with
BMW, Apple or Google.

**For developers:** [AGENTS.md](AGENTS.md), [roadmap](docs/ROADMAP.md),
[how to take over a new release](docs/UPDATING.md).
