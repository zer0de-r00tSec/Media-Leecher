# Baut die Windows-Version: portable ZIP und Setup-.exe (laeuft in GitHub Actions, windows-latest).
# Eingebettetes Python + alle Pakete + ffmpeg, installiert nach %LOCALAPPDATA%\Media-Leecher (ohne Admin-Rechte).
$ErrorActionPreference = "Stop"
$Root    = (Resolve-Path "$PSScriptRoot\..\..").Path
$Version = (Get-Content "$Root\VERSION").Trim()
$PyVer   = "3.12.8"
$Build   = "$Root\build\windows"
$Out     = "$Build\Media-Leecher"
Remove-Item -Recurse -Force $Build -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$Out\python", "$Out\ffmpeg", "$Root\dist" | Out-Null

# 1. Eingebettetes Python
Invoke-WebRequest "https://www.python.org/ftp/python/$PyVer/python-$PyVer-embed-amd64.zip" -OutFile "$Build\py.zip"
Expand-Archive "$Build\py.zip" "$Out\python"
$pth = Get-ChildItem "$Out\python\python*._pth" | Select-Object -First 1
# site-packages aktivieren und den App-Ordner (..) in den Suchpfad
(Get-Content $pth.FullName) -replace '^#\s*import site', 'import site' | Set-Content $pth.FullName
Add-Content $pth.FullName "Lib\site-packages"
Add-Content $pth.FullName ".."

# 2. pip und Pakete
Invoke-WebRequest "https://bootstrap.pypa.io/get-pip.py" -OutFile "$Build\get-pip.py"
& "$Out\python\python.exe" "$Build\get-pip.py" --no-warn-script-location
& "$Out\python\python.exe" -m pip install --no-warn-script-location -r "$Root\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw "pip install fehlgeschlagen" }

# 3. ffmpeg
$ff = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
Invoke-WebRequest $ff -OutFile "$Build\ffmpeg.zip"
Expand-Archive "$Build\ffmpeg.zip" "$Build\ffmpeg"
Get-ChildItem "$Build\ffmpeg" -Recurse -Include ffmpeg.exe, ffprobe.exe | Copy-Item -Destination "$Out\ffmpeg"

# 4. App
foreach ($item in "app", "profile_downloader", "extension", "VERSION", "requirements.txt", "README.md", "FAQ.md", "LICENSE") {
  Copy-Item -Recurse "$Root\$item" "$Out\"
}
Get-ChildItem $Out -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Copy-Item "$PSScriptRoot\Media-Leecher.cmd" "$Out\"

# 5. Symbol (.ico) aus dem PNG
& "$Out\python\python.exe" -c "from PIL import Image; Image.open(r'$Root\app\static\icon-512.png').save(r'$Out\media-leecher.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"

# 6. Portable ZIP
Compress-Archive "$Out" "$Root\dist\Media-Leecher-$Version-windows-x64-portable.zip" -Force

# 7. Setup mit Inno Setup
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { choco install innosetup -y --no-progress | Out-Null }
& $iscc "/DAppVersion=$Version" "/DSourceDir=$Out" "/DOutDir=$Root\dist" "$PSScriptRoot\media-leecher.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup fehlgeschlagen" }
Get-ChildItem "$Root\dist"
