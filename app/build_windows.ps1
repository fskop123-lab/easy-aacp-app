# Build the Windows app: app\dist\Easy-AACP-windows.zip, a folder with Easy-AACP.exe and what it needs next to it.
# Not one .exe that unpacks itself at every start: Microsoft Defender took two of those for a virus (beta 6 and 7).
# The Easy AACP downloads the official release at runtime, so there is NO payload to bundle (unlike
# build_windows.ps1). Needs a venv with pyinstaller + paramiko:
#   python -m venv build\installer-venv; build\installer-venv\Scripts\python -m pip install pyinstaller "paramiko>=3.4,<4"
param([string]$Python = "$PSScriptRoot\..\build\installer-venv\Scripts\python.exe")
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    # what Windows shows under Properties > Details
    $version = (Select-String -Path easy_aacp.py -Pattern "^VERSION = '([0-9A-Za-z.-]+)'").Matches[0].Groups[1].Value
    $numbers = @([regex]::Matches($version, '\d+') | ForEach-Object { $_.Value }) + '0', '0', '0', '0'
    New-Item -ItemType Directory -Force build | Out-Null
    @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($($numbers[0..3] -join ', ')), prodvers=($($numbers[0..3] -join ', '))),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('FileDescription', 'Easy AACP (unofficial)'),
    StringStruct('CompanyName', 'fskop123-lab'), StringStruct('Comments', 'https://github.com/fskop123-lab/easy-aacp-app'),
    StringStruct('ProductName', 'Easy AACP'), StringStruct('InternalName', 'Easy-AACP'),
    StringStruct('FileVersion', '$version'), StringStruct('ProductVersion', '$version'),
    StringStruct('OriginalFilename', 'Easy-AACP.exe'),
    StringStruct('LegalCopyright', 'the NBT Android Auto contributors, PolyForm Noncommercial 1.0.0')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"@ | Set-Content -Encoding ascii build\version.txt
    # whoever gets the app gets the license and the notices with it (LICENSE, "Notices"): they are in the .exe
    # so do the licenses of the libraries in it
    $python_license = Join-Path (& $Python -c 'import sys; print(sys.base_prefix)') 'LICENSE.txt'
    if (-not (Test-Path $python_license)) { throw 'The license of Python was not found' }
    & $Python -m PyInstaller.utils.cliutils.makespec --onedir --noupx --windowed --name Easy-AACP `
        --icon "$PSScriptRoot\easy.ico" --version-file "$PSScriptRoot\build\version.txt" `
        --add-data "$PSScriptRoot\..\LICENSE;." --add-data "$PSScriptRoot\..\NOTICE.md;." --add-data "$PSScriptRoot\..\NOTICE-nbt-aacp.md;." `
        --add-data "$python_license;python" --copy-metadata paramiko --copy-metadata bcrypt --copy-metadata pynacl --copy-metadata cffi `
        --specpath build "$PSScriptRoot\easy_aacp.py"
    if ($LASTEXITCODE -ne 0) { throw 'The spec file could not be made' }
    # append_pkg=False: the app's code is a file of its own (Easy-AACP.pkg), not glued to the end of the .exe. Microsoft's label
    # was milder then, but still there: the .exe alone, without any of our code, is flagged too (VirusTotal, 29 December 2026)
    $spec = Get-Content -Raw build\Easy-AACP.spec
    $split = $spec.Replace('exclude_binaries=True,', 'exclude_binaries=True, append_pkg=False,')
    if ($split -eq $spec) { throw 'The spec file looks different: append_pkg could not be set' }
    Set-Content -Encoding ascii build\Easy-AACP.spec $split
    & $Python -m PyInstaller --noconfirm --clean --distpath dist --workpath build build\Easy-AACP.spec
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
    if (-not (Test-Path dist\Easy-AACP\Easy-AACP.pkg)) { throw 'Easy-AACP.pkg is missing' }
    & $Python -c "import shutil; shutil.make_archive('dist/Easy-AACP-windows', 'zip', 'dist', 'Easy-AACP')"
    if ($LASTEXITCODE -ne 0) { throw 'The zip could not be made' }
    (Get-Item dist\Easy-AACP\Easy-AACP.exe).VersionInfo | Format-List FileDescription, FileVersion
    Get-Item dist\Easy-AACP-windows.zip | Select-Object Name, Length
} finally { Pop-Location }
