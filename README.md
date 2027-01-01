# Easy AACP: CarPlay and more on your BMW's original screen

A free app for Windows and Mac that makes it easy to add new things to the screen your BMW came with. It starts with Apple CarPlay and Android Auto,
with just a USB stick. No new screen, no special cable.

### [Download for Windows](https://github.com/fskop123-lab/easy-aacp-app/releases/latest/download/Easy-AACP.msi)

For Windows 10 and 11, 64-bit. Tested on Windows 11.

1. Double-click the downloaded file. Once is enough.
2. Windows will most likely say "Windows protected your PC", because the app is not signed. Click **More info**, then **Run anyway**:

   <img src="docs/images/windows-warning.png" width="700" alt="The Windows warning: first click More info, then Run anyway. The color can be another one on your PC">

   A smaller window says "The publisher could not be verified"? Click **Run**.

3. Wait a few seconds. The app opens by itself. Next time you find **Easy AACP** on your desktop and in the Start menu.

No *Run anyway*, or something else on the screen? Do not change any setting of your PC, [send me a picture](#help). If Windows names a **virus**, do not
open the file and [tell me](https://github.com/fskop123-lab/easy-aacp-app/issues). "Another program is being installed"? Click OK and wait.

Have an older `Easy-AACP.exe` or an Easy-AACP folder on your PC? Delete it, and from now on open Easy AACP from the desktop.

### [Download for Mac](https://github.com/fskop123-lab/easy-aacp-app/releases/latest/download/Easy-AACP-mac.zip)

For every Mac with macOS 11 or newer, tested on macOS 15 and 26. Your Mac blocks it the first time: [how to open it](#open-it-on-a-mac). It is
new, and nobody has used a stick from it in a car yet.

A phone or tablet cannot make the stick.

![Apple CarPlay on the original screen of a 2013 BMW F10](docs/images/carplay.jpg)

In my car the next turn and the distance also show in the head-up display.

![The arrow and the distance bar in the head-up display, the rest is blurred](docs/images/hud.jpg)

> [!WARNING]
> This is a beta and it changes your car's screen software, at your own risk. In the worst case the screen stops working, and we know of
> no sure repair. See [what is tested](#what-is-tested). Use it only on your own car, or if the owner said yes.

## What you can add

| | NBT (iDrive 4, also called iD4) | CIC (iDrive 3) |
|---|---|---|
| Apple CarPlay and Android Auto | Ready, as a beta | Coming soon |
| More apps, such as gauges and live car data | Planned | Not planned yet |

"Planned" means that I want to do it, not that there is a date. Want gauges, an acceleration timer or fault codes on an NBT today? Look at
[myNBT iD4 Apps](https://github.com/Kammelleon/myNBT-iD4-Apps) by Kammelleon. It is a separate project and needs an ENET cable.

## Does it work in my car?

In the car, open **Menu > Navigation > OPTION > Navigation system version**.

| You see | Your screen | CarPlay with this app |
|---|---|---|
| A line that starts with **NBT_** | NBT, iDrive 4, about 2012 to 2016 | Yes |
| **PREMIUM** in the map name | CIC, iDrive 3, about 2009 to 2013 | Coming soon |
| **NBTevo_** or **EVO** | NBT Evo, iDrive 5 and 6, about 2014 to 2020 | No |

The year alone does not tell you. Something else on your screen? See [all screens](docs/COMPATIBILITY.md).

Your car also needs one setting called REMOTE_HMI switched on, or nothing shows up. Many cars have it on already. If not, somebody who codes
BMWs can do it, or you with a tool such as E-Sys. Leave TERMINAL_UI as it is:
[some owners got a black screen](https://github.com/Kammelleon/myNBT-iD4-Apps/releases/tag/v1.3.1) from it.

## How to install CarPlay or Android Auto

You need a USB stick of 32 GB or less, and a phone cable that carries data.

### 1. On your computer

![The first page of the app: choose the screen in your car](docs/images/app.png)

1. Open the app and click **Start** under NBT.
2. Plug in the USB stick and click **Make the stick**. If the stick has to be formatted, the app asks first: that deletes everything on it.
3. Pull it out when the app says so.

Do you use an AI agent such as Claude Code or Codex? It can make the stick for you. Tell it: *"Read
https://github.com/fskop123-lab/easy-aacp-app/blob/main/docs/AI-AGENTS.md and make the stick for my BMW with me."*

### 2. In your car

1. Park outside with the engine running. Wait until iDrive is fully on, then plug in the stick.
2. Go to **Settings > Software update > Update software**. You get an error, "Operation currently not available". That is normal.

   <img src="docs/images/error.jpg" width="520" alt="The normal error in the car: Operation currently not available. Please try again later.">

3. Wait 60 seconds and take the stick out. "No software found via USB audio port" is normal too. Close the message.
4. Turn the engine off, lock the car and keep the key away for 10 to 30 minutes, until the Start/Stop light is off.
5. Turn the ignition on and wait 3 minutes. A red box counts down, then it is green for 10 seconds. Do not switch off before that. No box?
   Go on.

   <img src="docs/images/redbox.jpg" width="520" alt="The red box in the car: Checking new version for stability, with a countdown">

6. Plug in your phone. If CarPlay does not open, hold **BACK**, press **OPTION**, go to **Settings > Connections > Wired** and tick your
   phone.

**Updating?** If this CarPlay is in your car already, make a new stick and do the same, but replace step 4: hold **BACK**, press
**OPTION**, go to **Settings** and choose **Reboot**, under System or Advanced.

## Open it on a Mac

Apple has not checked this app, so your Mac says no the first time. You do this only once:

1. Open the downloaded zip, then double-click **Easy-AACP**. The Mac says it was not opened. Click **Done**, not Move to Trash.
2. Open **System Settings > Privacy & Security**, scroll down to **Security** and click **Open Anyway**. Type your Mac password.
3. The Mac asks about files on a removable volume, or about a new accessory? Click **Allow**. That is your USB stick.

## Something went wrong?

<details>
<summary>Nothing changed after the stick</summary>

Most often iDrive has not restarted for real. Do step 4 again, with the stick out. Or your car had this version already: then there is
nothing to do.

A CarPlay version from before 2026.12.24 in the car? Then this stick may do nothing. To see the version, hold **BACK**, press **OPTION**,
then **Settings > About**. [This method](https://github.com/valinet/nbt-aacp/discussions/426) worked in one car.
</details>

<details>
<summary>Nothing shows up after the restart</summary>

Most often REMOTE_HMI is off. Or the car was switched off before the box was green: then the same stick does nothing a second time. The
way out should be the stick that removes CarPlay, a real restart, then the install stick again. Nobody has tried that in a car yet, so
message me first.
</details>

<details>
<summary>The screen stays black or keeps restarting</summary>

Take the stick out, lock the car and keep the key away for 30 minutes, then look again. The car should then leave the new version out and
use the one before, if there is one. Still bad? Message me before you try anything else.
</details>

<details>
<summary>I want to remove it</summary>

Click **Remove CarPlay from a car** at the bottom of the app. It makes a stick that removes it. This needs version 2026.12.24 or newer in
the car. The stick can also close SSH that was opened with a HU Tool file.
</details>

## Questions

<details>
<summary>Does wireless CarPlay work?</summary>

Yes, with a small Wi-Fi adapter for about 13 to 25 US dollars. Check the exact model on
[valinet's list](https://github.com/valinet/nbt-aacp/blob/main/docs/WIRELESS.md) before you buy. The T2U v3 and T2U Plus need 2026.12.26.166
or newer, which is still a test version.
</details>

<details>
<summary>Do I need an account, Python, SSH or a special cable?</summary>

No. The app needs internet only while it makes the stick. It has no server and downloads directly from GitHub.

Have an ENET cable anyway? Click **Use an ENET cable instead**. That needs SSH unlocked, and installs only up to version 2026.12.14.48.
That is an old one, and after it a USB stick may not be able to update the car. Better take the USB stick.
</details>

<details>
<summary>How do I update or remove the Windows app?</summary>

Update: download it again and double-click it. The new one takes the place of the old one. Only an older `Easy-AACP.exe` or Easy-AACP folder from before
1.0-beta9 stays: delete that yourself. Remove: Windows **Settings > Apps**, look for Easy AACP,
then **Uninstall**. That removes the app from your computer, not CarPlay from your car. What it downloaded for your car stays in
`%LOCALAPPDATA%\easy-aacp`: you can delete that folder.
</details>

<details>
<summary>Can I use another version or a test build?</summary>

Yes. Click **Use my own link** and paste the GitHub page of the project or of one release. It works with valinet's releases, and with
others that are packed the same way (2026.12.24 or newer). JayJay's newest one, 2026.12.14, is too old for a stick. The app checks that
the download is complete, not that the version is good.
</details>

## What is tested

| | |
|---|---|
| CarPlay and Android Auto on the original NBT | Reported by owners |
| Download, check and choice of versions, on Windows | Tested |
| Connect, install, restart and the 2-minute check with this app | Not on a real car yet |
| Back to previous version, uninstall and save logs with this app | Not on a real car yet |
| Unlock SSH with this app | Not on a real car yet |
| Update CarPlay in the car with a USB stick | Tested |
| First install with a USB stick | Not on a real car yet |
| A USB stick made on a Mac | Not on a real car yet |

"Tested" with a USB stick means one car so far, my 2013 F10. On 28 December 2026 a stick from this app updated it from 2026.12.25.154 to the
test build 2026.12.28.182. Earlier that day a stick from a [script for old versions](tools/old_version_stick.py) had updated it from
2026.12.13.40.

"Reported by owners" means with valinet's own installer:
[133 reports, 118 of them working](https://github.com/valinet/nbt-aacp/blob/main/docs/COMPATIBILITY.md) (24 December 2026).

## Help

Message me on [TikTok](https://www.tiktok.com/@f10kerm) or [Instagram](https://www.instagram.com/f10kerm/), @f10kerm. Or
[open an issue](https://github.com/fskop123-lab/easy-aacp-app/issues/new/choose) here. **Get help** in the app copies the details to paste.
It worked? Tell me too, with your car and year.

Never post your VIN or a photo with your number plate. For sound, wireless or cluster problems, see
[valinet's guide](https://github.com/valinet/nbt-aacp#troubleshooting).

## Credits and license

I made this app. The CarPlay software in the car is by [valinet and contributors](https://github.com/valinet/nbt-aacp), based on
[JayJay3071's nbt-android-auto](https://github.com/JayJay3071/nbt-android-auto) and
[nanaisu's NBT-AAD](https://github.com/Sq00ky/Supra-iDrive6-Android-Auto). Like it? Give them a star.

Free for noncommercial use, not for sale: [PolyForm Noncommercial 1.0.0](LICENSE), see [NOTICE.md](NOTICE.md). Not affiliated with BMW,
Apple or Google.

For developers: [AGENTS.md](AGENTS.md), [roadmap](docs/ROADMAP.md), [how to take over a new release](docs/UPDATING.md).
