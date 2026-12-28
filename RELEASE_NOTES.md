**Apple CarPlay and Android Auto on the BMW NBT screen (iDrive 4), with a USB stick.** An unofficial, free Windows app. It downloads the
software of [valinet](https://github.com/valinet/nbt-aacp). The software in the car is the work of valinet and contributors.

## Beta: read this first

- **It changes your head unit, at your own risk.** In the worst case the screen stops working.
- **Only the original NBT (iDrive 4, about 2012-2016).** To check: Menu > Navigation > OPTION > Navigation system version. The map name
  has **NEXT** in it, and a line starts with **NBT_**. Not NBT Evo, not EntryNav. CIC: coming soon.
- **A stick from this app has updated one real car so far.** A first install with it, and the cable, are not tried in a car yet.
- **Your car may need a one-time coding first:** **REMOTE_HMI** has to be on, or nothing shows up. This app cannot do that. Leave
  TERMINAL_UI as it is.

## New in this version

- **New screens:** choose your car's screen, make the stick, read what to do in the car. The app finds the USB stick by itself,
  formats it if you say yes, and ejects it at the end. The cable is now behind a small button.
- **Use my own link** puts another version on the stick, also a test build. Without one you get valinet's newest normal release. Is
  the link not from valinet? Then the app asks first, because it is not the official version.
- **NBT only for now.** The app makes no sticks for the CIC any more. That part is coming soon.
- **Clearer steps in the car.** Take a photo of that page before you go.
- **Safer downloads:** a damaged download is fetched again, and packages this app does not understand are refused.
- **Get help** also names my TikTok and Instagram, for people without a GitHub account: [@f10kerm](https://www.tiktok.com/@f10kerm).

## You need

- A Windows PC with internet, only while the app makes the stick. No Python, no account
- An empty **USB stick**, 32 GB or less
- A USB cable for your phone that carries data

## Start

1. Download **Easy-AACP.exe** below and open it. Windows warns because the app is not signed: More info > Run anyway.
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
