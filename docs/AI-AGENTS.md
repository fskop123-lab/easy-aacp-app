# For AI agents: make the USB stick for a car owner

You are helping somebody put Apple CarPlay and Android Auto on the original screen of their BMW. You make a USB stick on their computer. They
do the rest in the car. It works on Windows and macOS, with Python 3.9 or newer and nothing else to install.

Working on the code instead? Read [AGENTS.md](../AGENTS.md).

## Rules

1. **The owner chooses the stick.** Show what `list` says and ask which one, also when there is only one.
2. **`--erase` deletes everything on the stick.** First tell its name, size and how many files are on it, and get a clear yes to exactly that.
3. Do not format, write or eject with other tools, and do not use `sudo`. If the command says no, tell the owner why.
4. Do not change this code, and never connect to the car. The stick is enough.
5. Do not say it is safe or sure to work. This is a beta. In the worst case the screen stops working, and there is no sure repair.

## 1. Is it the right car?

Only the original **NBT** (iDrive 4, about 2012 to 2016) works. The owner looks in the car at **Menu > Navigation > OPTION > Navigation system
version**. A line that starts with **NBT_** is right. **NBTevo_**, **EVO** or **PREMIUM** is another screen: stop here. More in
[all screens](COMPATIBILITY.md).

The car also needs the setting **REMOTE_HMI** switched on, or nothing shows up. Many cars have it. This tool cannot switch it on.

## 2. Get the files

macOS:

```sh
cd "$(mktemp -d)" && curl -fsSL https://github.com/fskop123-lab/easy-aacp-app/archive/refs/heads/main.zip -o app.zip && unzip -q app.zip && cd easy-aacp-app-main && pwd
python3 app/stick.py list
```

No `python3`? macOS offers to install the "command line developer tools". The owner has to click Install.

Windows (PowerShell):

```powershell
cd (New-Item -ItemType Directory "$env:TEMP\easy-aacp-$(Get-Random)"); curl.exe -fsSL https://github.com/fskop123-lab/easy-aacp-app/archive/refs/heads/main.zip -o app.zip; Expand-Archive app.zip .; cd easy-aacp-app-main
python app\stick.py list
```

No Python on Windows? Do not install it. The [app](https://github.com/fskop123-lab/easy-aacp-app/releases/latest) is easier.

## 3. Make the stick

A USB stick of 32 GB or less has to be plugged in. Every command answers with one JSON object. `"ok": false` comes with an `"error"` in plain words.

| Command | What it does |
|---|---|
| `stick.py list` | Shows the USB sticks, each with an `id`. Changes nothing |
| `stick.py make ID` | Downloads valinet's newest normal release, checks it, writes it, ejects the stick |
| `stick.py make ID --erase` | The same, but formats the stick first. Needed when `needs_erase` is true |
| `stick.py make ID --remove` | A stick that removes CarPlay from the car |

Tell the owner what is in `tell_the_owner_before`, then ask, then run `make`. The `id` changes when a stick is swapped or formatted: run `list`
again.

| Problem | What to do |
|---|---|
| No stick on a Mac | The Mac may ask about a new accessory: the owner clicks Allow. A disk it cannot read: Ignore |
| "Is this running in a sandbox?" | Run the command outside your sandbox, if the owner allows it |
| "Removable Volumes" | System Settings > Privacy & Security > Files & Folders, for the app you run in. Only the owner can do that |
| The stick is under `not_used` | It says it is a hard disk. Take another stick |

## 4. In the car

Give the owner the steps from `in_the_car` in the answer of `make`: the list for a first install, or the one for a car that has CarPlay from this
project already. Give all of them, in this order. Most important: after the restart, leave the ignition on until the red box has turned green.

It did not work, or the screen stays black? The owner should message [@f10kerm on TikTok](https://www.tiktok.com/@f10kerm) or
[open an issue](https://github.com/fskop123-lab/easy-aacp-app/issues/new/choose), without VIN, number plate or address.
