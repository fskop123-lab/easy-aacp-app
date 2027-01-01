**Apple CarPlay and Android Auto on the BMW NBT screen (iDrive 4), with a USB stick.** An unofficial, free app for Windows and Mac. It downloads the
software of [valinet](https://github.com/valinet/nbt-aacp). The software in the car is the work of valinet and contributors.

**Which file? Windows: Easy-AACP.msi. Mac: Easy-AACP-mac.zip.** You do not need the others. `Easy-AACP-python.zip` is the same app for people who
have Python.

## Beta: read this first

- **It changes your head unit, at your own risk.** In the worst case the screen stops working.
- **Only the original NBT (iDrive 4, about 2012-2016).** To check: Menu > Navigation > OPTION > Navigation system version. The map name
  has **NEXT** in it, and a line starts with **NBT_**. Not NBT Evo, not EntryNav. CIC: coming soon.
- **A stick from this app has updated one real car so far.** A first install with it, and the cable, are not tried in a car yet.
- **Your car may need a one-time coding first:** **REMOTE_HMI** has to be on, or nothing shows up. This app cannot do that. Leave
  TERMINAL_UI as it is.

## New in this version

- **One file again for Windows.** Download **Easy-AACP.msi** and double-click it. There is no zip to extract any more. Windows puts the app in its place
  and it opens by itself. After that you find it on your desktop and in the Start menu.
- **Have an older Easy-AACP.exe or an Easy-AACP folder on your PC? Delete it.** It does not go away by itself. From now on open Easy AACP from the
  desktop.
- **Easy to update and to remove.** From this version on, a newer one takes the place of the old one. To remove the app: Windows Settings > Apps.
- **Opened twice?** Then the window that is open already comes to the front. And it now opens in the middle of the screen, never under the taskbar.
- **Built in another way.** Windows took beta 6 and beta 7 for a virus. This one has no .exe made by me: it uses the original, signed one of
  Python. A virus scanner may still warn, because the app is new and not signed. If Windows names a virus, do not open it and
  [tell me](https://github.com/fskop123-lab/easy-aacp-app/issues).

## New in beta 8

- **"No safe connection to GitHub" is fixed.** On some Windows PCs the app stopped with that, though the internet worked: Windows did not have
  the certificate GitHub uses yet. Now the app brings it along, and asks Windows itself when that is not enough. The message also says what is wrong, such as a wrong date.
- **Formatting is one click less to find:** does the stick have to be formatted? Then the big button does it all. It shows how much is on
  the stick, asks, formats it and makes it. The download comes first, so nothing is deleted when the internet does not work.
- **Your file names stay yours:** the helper for AI agents (`stick.py`) told the agent the first 10 file names on the stick. Now it only
  tells how many there are. The app itself never did that.
- **Ready for valinet's next versions:** his test versions 2026.12.29.203 and .204 can go on a stick with "Use my own link".
- **Still finds the right version when there are many:** the app only looked at the newest 100 versions of valinet, or 30 with a link to
  a project. With enough test versions in between it would have taken an old version, or a test version. Now it looks at all of them.
- **The cable says that it is old:** with an ENET cable the app installs nothing newer than 2026.12.14.48. It now tells you that before it
  installs, and that a USB stick gets the newest version.

## New in beta 6 and 7

- **Format is always there:** next to the USB stick is a button that wipes and formats it. It asks first, and says that everything on the
  stick will be deleted.
- **An old file on the stick?** The app sees it right away and offers to format. Before, it stopped with "Use an empty stick".

## New in beta 5

- **For Mac too:** download **Easy-AACP-mac.zip**. It finds, formats and ejects the USB stick like on Windows. It works on Macs with an Apple
  chip and with an Intel one. Tested on GitHub's Macs, but nobody has used a stick from it in a car yet.
- **For AI agents:** an agent such as Claude Code can now make the stick with one command, see
  [the page for agents](https://github.com/fskop123-lab/easy-aacp-app/blob/main/docs/AI-AGENTS.md). It has to ask you before it formats anything.

## New in beta 4

- **New screens:** choose your car's screen, make the stick, read what to do in the car. The app finds the USB stick by itself,
  formats it if you say yes, and ejects it at the end. The cable is now behind a small button.
- **Use my own link** puts another version on the stick, also a test build. Without one you get valinet's newest normal release. Is
  the link not from valinet? Then the app asks first, because it is not the official version.
- **NBT only for now.** The app makes no sticks for the CIC any more. That part is coming soon.
- **Clearer steps in the car.** Take a photo of that page before you go.
- **Safer downloads:** a damaged download is fetched again, and packages this app does not understand are refused.
- **Get help** also names my TikTok and Instagram, for people without a GitHub account: [@f10kerm](https://www.tiktok.com/@f10kerm).

## You need

- A PC with Windows 10 or 11 (64-bit, tested on Windows 11), or a Mac with macOS 11 or newer, with internet, only while the app makes the stick. No Python, no account
- An empty **USB stick**, 32 GB or less
- A USB cable for your phone that carries data

## Start

1. **Windows:** download **Easy-AACP.msi** below and double-click it, once. Windows will most likely say "Windows protected your PC", because
   the app is not signed: click **More info**, then **Run anyway**
   ([picture](https://github.com/fskop123-lab/easy-aacp-app/blob/main/docs/images/windows-warning.png)). After a few seconds the app opens.
   A smaller window says "The publisher could not be verified"? Click **Run**.
   No Run anyway, or something else? Do not change any setting, send me a picture. If it names a virus, do not open it and tell me.
   **Mac:** open **Easy-AACP-mac.zip**, double-click the app and click Done. Then System Settings > Privacy & Security > Open Anyway.
2. Under **NBT** click **Start**, plug in the USB stick, then click **Make the stick**.
3. In the car: park outside, engine running, wait until iDrive is up, stick in. **Settings > Software update > Update software.** An error
   comes up ("Operation currently not available"). That is normal. Wait 60 seconds, take the stick out, close the message.
4. iDrive must restart for real:
   - **First install:** engine off, lock the car and keep the key away, 10 to 30 minutes, until the light of the Start/Stop button is off.
   - **CarPlay from this project is in the car already:** hold BACK, press OPTION, then Settings. Reboot is under System or Advanced.
5. Ignition on for 3 minutes. A red box at the bottom counts down, then it turns green for 10 seconds. Do not switch off before that. No
   box after 3 minutes? Go on. Then plug in the phone.
6. CarPlay does not open? Hold BACK, press OPTION, then Settings > Connections > Wired, and tick your phone.

**A version from before 2026.12.24 in the car?** This stick may do nothing.
[This method](https://github.com/valinet/nbt-aacp/discussions/426) worked in one car.

**With an ENET cable:** click **Use an ENET cable instead** at the bottom. That needs SSH unlocked, and installs versions up to 2026.12.14.48 only.

**You want it gone?** **Remove CarPlay from a car** at the bottom of the app makes a stick that removes it. The car needs 2026.12.24 or newer for that. This stick can close SSH that
was opened with a HU Tool file.

What is tested and what is not: see the [front page](https://github.com/fskop123-lab/easy-aacp-app#what-is-tested).
To check your download: `SHA256SUMS.txt`. The files "Source code" below are not the app.

Free for noncommercial use: see LICENSE and NOTICE.md. Not affiliated with BMW, Apple or Google.
