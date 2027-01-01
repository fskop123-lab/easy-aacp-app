# Does the finished Easy-AACP.msi do what it has to on this PC? Installs it, opens the app from its shortcut, takes a picture of the
# window, installs a second build over it, uninstalls it and looks for anything left. Presses nothing in the app.
#   powershell -ExecutionPolicy Bypass -File app\test_msi.ps1
param([string]$Msi = "$PSScriptRoot\dist\Easy-AACP.msi", [string]$Second = '', [string]$Picture = "$PSScriptRoot\dist\window.png")
$ErrorActionPreference = 'Stop'
$Msi = (Resolve-Path $Msi).Path
if ($Second) { $Second = (Resolve-Path $Second).Path }
$folder = "$env:LOCALAPPDATA\Programs\Easy AACP"
$links = 'Programs', 'Desktop' | ForEach-Object { Join-Path ([Environment]::GetFolderPath($_)) 'Easy AACP.lnk' }

function Get-Installed {
    @('HKLM:', 'HKCU:' | ForEach-Object { Get-ChildItem "$_\Software\Microsoft\Windows\CurrentVersion\Uninstall" -ErrorAction SilentlyContinue } |
        Where-Object { $_.GetValue('DisplayName') -eq 'Easy AACP' } | ForEach-Object PSChildName | Select-Object -Unique)
}
function Invoke-Msi([string]$Words) {
    $log = Join-Path ([IO.Path]::GetTempPath()) 'easy-aacp-msi.log'
    $done = Start-Process msiexec.exe -ArgumentList "$Words /qn /l*v `"$log`"" -Wait -PassThru
    if ($done.ExitCode) { Get-Content $log -Tail 60; throw "msiexec $Words ended with $($done.ExitCode)" }
}
function Get-Left {
    @(@($folder) + $links + 'HKCU:\Software\fskop123-lab\Easy AACP' | Where-Object { Test-Path $_ }) + @(Get-Installed)
}

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class EasyWindow {
    public struct Box { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr window, out Box box);
    [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr window, int what, out Box box, int size);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr window, IntPtr target, uint how);
}
"@
function Save-Window($Window, [string]$File) {      # this window only, not the screen of whoever runs this
    [void][EasyWindow]::SetProcessDPIAware()
    $all = New-Object EasyWindow+Box; $seen = New-Object EasyWindow+Box
    [void][EasyWindow]::GetWindowRect($Window, [ref]$all)
    if ([EasyWindow]::DwmGetWindowAttribute($Window, 9, [ref]$seen, 16)) { $seen = $all }
    $picture = New-Object System.Drawing.Bitmap ($all.Right - $all.Left), ($all.Bottom - $all.Top)
    $paper = [System.Drawing.Graphics]::FromImage($picture)
    $target = $paper.GetHdc(); [void][EasyWindow]::PrintWindow($Window, $target, 2); $paper.ReleaseHdc($target)
    $part = New-Object System.Drawing.Rectangle ($seen.Left - $all.Left), ($seen.Top - $all.Top), ($seen.Right - $seen.Left), ($seen.Bottom - $seen.Top)
    $picture.Clone($part, $picture.PixelFormat).Save($File)
}

if (Get-Left) { throw "Easy AACP is on this PC already: $(Get-Left). Uninstall it first" }
Invoke-Msi "/i `"$Msi`""
try {
    $missing = @(@("$folder\pythonw.exe") + $links | Where-Object { -not (Test-Path $_) })
    if ($missing) { throw "Not installed: $missing" }
    $installed = @(Get-ChildItem $folder -Recurse -File).Count
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut($links[0])
    "Start menu: $($link.TargetPath) $($link.Arguments), icon $(Split-Path $link.IconLocation -Leaf)"
    $app = Start-Process $link.TargetPath -ArgumentList $link.Arguments -WorkingDirectory $link.WorkingDirectory -PassThru
    foreach ($i in 1..60) { Start-Sleep 1; $app.Refresh(); if ($app.HasExited -or $app.MainWindowTitle -like 'Easy AACP *') { break } }
    if ($app.HasExited -or $app.MainWindowTitle -notlike 'Easy AACP *') { throw "The app did not open its window: '$($app.MainWindowTitle)'" }
    "After $i seconds: '$($app.MainWindowTitle)'"
    Start-Sleep 3
    Save-Window $app.MainWindowHandle $Picture
    $again = Start-Process $link.TargetPath -ArgumentList $link.Arguments -WorkingDirectory $link.WorkingDirectory -PassThru
    if (-not $again.WaitForExit(20000)) { $again | Stop-Process; throw 'Opened twice, it has two windows' }
    if ($app.HasExited) { throw 'Opened twice, the first one went away' }
    'Opened a second time: the first window stays the only one'
    [void]$app.CloseMainWindow()
    if (-not $app.WaitForExit(10000)) { $app | Stop-Process; throw 'The app did not close' }
    if (@(Get-ChildItem $folder -Recurse -File).Count -ne $installed) { throw 'The app left files in its own folder' }
    if ($Second) {
        $before = Get-Installed
        Invoke-Msi "/i `"$Second`""
        if (@(Get-Installed).Count -ne 1 -or (Get-Installed) -eq $before) { throw "Not one version after the second one: $(Get-Installed)" }
        if (@(Get-ChildItem $folder -Recurse -File).Count -ne $installed) { throw 'The second one has other files' }
        'A second build took the place of the first'
    }
} finally {
    foreach ($product in Get-Installed) { Invoke-Msi "/x $product" }
}
if (Get-Left) { throw "Left after uninstalling: $(Get-Left)" }
"Installed $installed files, uninstalled, nothing left"
