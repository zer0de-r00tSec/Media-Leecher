; Inno-Setup-Skript fuer Media-Leecher (wird von build.ps1 aufgerufen)
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{B6AE4173-1364-4512-8C47-8AF0F278DDBD}
AppName=Media-Leecher
AppVersion={#AppVersion}
AppPublisher=zer0de-r00tSec
AppPublisherURL=https://github.com/zer0de-r00tSec/Media-Leecher
AppSupportURL=https://github.com/zer0de-r00tSec/Media-Leecher/issues
DefaultDirName={localappdata}\Media-Leecher
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename=Media-Leecher-{#AppVersion}-windows-x64-setup
SetupIconFile={#SourceDir}\media-leecher.ico
UninstallDisplayIcon={app}\media-leecher.ico
LicenseFile={#SourceDir}\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Verknüpfung auf dem Desktop"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; Alte Programmdateien ersetzen, settings.json und .browsers bleiben
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\profile_downloader"

[Icons]
Name: "{userprograms}\Media-Leecher"; Filename: "{app}\Media-Leecher.cmd"; WorkingDir: "{app}"; IconFilename: "{app}\media-leecher.ico"
Name: "{userdesktop}\Media-Leecher"; Filename: "{app}\Media-Leecher.cmd"; WorkingDir: "{app}"; IconFilename: "{app}\media-leecher.ico"; Tasks: desktopicon

[Messages]
de.FinishedLabel=Media-Leecher ist installiert.%n%nBeim Start öffnet sich ein Fenster mit QR-Code und allen Adressen: dort reinschauen. Windows fragt beim ersten Start, ob die App im Netzwerk erreichbar sein darf: für das Handy „Private Netzwerke“ erlauben.%n%nBitte nur eigene oder frei verfügbare Inhalte laden.

[Run]
Filename: "{app}\Media-Leecher.cmd"; Description: "Media-Leecher jetzt starten"; Flags: postinstall nowait skipifsilent shellexec

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
