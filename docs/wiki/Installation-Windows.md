# 🪟 Installation unter Windows 10 / 11

Dauer: etwa 3 Minuten. Kein Admin-Konto nötig.

## 1. Setup herunterladen
Auf [Releases](https://github.com/zer0de-r00tSec/Media-Leecher/releases/latest) unter **Assets** die Datei
**`Media-Leecher-…-windows-x64-setup.exe`** anklicken. Sie landet im Ordner **Downloads**.

> Lieber ohne Installation? Die **`…-windows-x64-portable.zip`** laden, Rechtsklick → **Alle extrahieren**,
> im entpackten Ordner **`Media-Leecher.cmd`** doppelklicken.

## 2. Setup starten
Doppelklick auf die Datei.

**„Der Computer wurde durch Windows geschützt“** (blaues Fenster): Das kommt, weil die App nicht von einer Firma
signiert ist. Klick auf **„Weitere Informationen“** → **„Trotzdem ausführen“**.

## 3. Durchklicken
1. Lizenz (MIT) → **Ich akzeptiere** → **Weiter**
2. Optional „Verknüpfung auf dem Desktop“ anhaken → **Weiter** → **Installieren**
3. Haken bei **„Media-Leecher jetzt starten“** lassen → **Fertigstellen**

Installiert wird nach `%LOCALAPPDATA%\Media-Leecher` (nur für deinen Benutzer).

## 4. Firewall erlauben
Beim ersten Start fragt Windows: **„Windows Defender Firewall hat einige Features dieser App blockiert“**.
- Haken bei **Private Netzwerke** (Heim-WLAN) setzen
- **Zugriff zulassen** klicken

Sonst kann das Handy die App nicht erreichen.

## 5. Fertig!
Ein Fenster mit dem **QR-Code** geht auf. Weiter mit [[Erster Start|Erster-Start]].

## Später starten
Startmenü → **Media-Leecher** (oder Desktop-Verknüpfung). Die App läuft, solange das schwarze Fenster offen ist.

## Aktualisieren
Die App zeigt einen Hinweis, wenn es eine neue Version gibt. Neues Setup laden und einfach drüber installieren,
Einstellungen und Zertifikat bleiben.

## Deinstallieren
**Einstellungen → Apps → Installierte Apps → Media-Leecher → Deinstallieren**.
Das Zertifikat liegt in `%APPDATA%\media-leecher` und kann danach gelöscht werden.

## Probleme?
| Problem | Lösung |
|---|---|
| Handy erreicht die Seite nicht | Firewall: Windows-Suche „Eine App durch die Windows-Firewall zulassen“ → `python.exe` (Media-Leecher) bei **Privat** anhaken. Und: ist dein WLAN als „Privates Netzwerk“ eingestellt? |
| Fenster geht auf und sofort wieder zu | Startmenü → Media-Leecher erneut starten, die Fehlermeldung bleibt dann stehen. Bitte als [Issue](https://github.com/zer0de-r00tSec/Media-Leecher/issues) melden |
| Virenscanner meldet sich | falscher Alarm durch das eingebettete Python. Datei nur von der offiziellen Releases-Seite laden |
