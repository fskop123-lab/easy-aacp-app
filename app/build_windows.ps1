# Build the Windows app: app\dist\Easy-AACP.msi, one file people double-click. Windows itself installs it, for this user only:
# no questions, no administrator. Inside are Python's own signed pythonw.exe and our .py files, and no .exe of our own: Microsoft
# Defender took the self-made ones for a virus (beta 6 and 7). What is in it and how it installs: build_msi.py.
# The app downloads the official release at runtime, so there is NO payload to bundle. Needs Python 3.12 from python.org with paramiko:
#   py -3.12 -m venv build\installer-venv; build\installer-venv\Scripts\python -m pip install "paramiko>=3.4,<4"
param([string]$Python = "$PSScriptRoot\..\build\installer-venv\Scripts\python.exe")
$ErrorActionPreference = 'Stop'

function Invoke-Step([string[]]$Words) {
    & $Python -W ignore "$PSScriptRoot\build_msi.py" @Words
    if ($LASTEXITCODE -ne 0) { throw "build_msi.py $($Words[0]) failed" }
}

$folder = "$PSScriptRoot\build\windows"
$msi = "$PSScriptRoot\dist\Easy-AACP.msi"
Invoke-Step 'stage', $folder

# What comes from Python has to be exactly what the Python Software Foundation signed, and Microsoft for its runtime.
# The four files of the libraries are not signed by anybody: build_msi.py compared those with the SHA-256 pip has for them.
$programs = @(Get-ChildItem $folder -Recurse -File | Where-Object { $_.Extension -in '.exe', '.dll', '.pyd' })
$python_files = @($programs | Where-Object { $_.DirectoryName -eq (Get-Item $folder).FullName })
foreach ($file in $python_files) {
    $signed = Get-AuthenticodeSignature -LiteralPath $file.FullName
    $by = if ($file.Name -like 'vcruntime*') { 'O=Microsoft Corporation' } else { 'O=Python Software Foundation' }
    if ($signed.Status -ne 'Valid' -or ($signed.SignerCertificate.Subject -split ', ') -notcontains $by) {
        throw "$($file.Name) is not signed as it has to be: $($signed.Status), $($signed.SignerCertificate.Subject)"
    }
}
$others = @($programs | Where-Object { $_.DirectoryName -ne (Get-Item $folder).FullName } | ForEach-Object Name | Sort-Object)
$known = '_bcrypt.pyd', '_cffi_backend.cp312-win_amd64.pyd', '_rust.pyd', '_sodium.pyd'
if (Compare-Object $others $known) { throw "Other programs than expected in the libraries: $others" }
if (($programs | Where-Object Extension -eq '.exe').Name -ne 'pythonw.exe') { throw 'There is another .exe than pythonw.exe' }
"Signatures: $($python_files.Count) files of Python are in order"

Invoke-Step 'check', $folder
Invoke-Step 'pack', $folder, $msi
Get-FileHash $msi -Algorithm SHA256 | Select-Object Hash, @{ n = 'Length'; e = { (Get-Item $msi).Length } }
