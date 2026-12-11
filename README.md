<div align="center">

<img src="docs/banner.svg" width="820" alt="Media-Leecher">


**Link einfügen, Medien aufs Gerät holen.**
Bilder, Videos, Reels und ganze Profile von Instagram, Facebook, X und vielen anderen Seiten,
über eine kleine Web-App, die auf deinem eigenen Gerät läuft: PC, Laptop, Server, NAS, egal.

![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-green)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)
![Version](https://img.shields.io/github/v/release/zer0de-r00tSec/Media-Leecher?label=Version&color=purple)
![Linux](https://img.shields.io/badge/Linux-✓-orange?logo=linux&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-✓-0078D6?logo=windows&logoColor=white)
![macOS](https://img.shields.io/badge/macOS-✓-999999?logo=apple&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-✓-2496ED?logo=docker&logoColor=white)

</div>

> [!IMPORTANT]
> **Nur eigene oder frei verfügbare Inhalte laden.**
> Fremde Fotos und Videos sind urheberrechtlich geschützt. Lade nur, was du selbst erstellt hast,
> wofür du die Erlaubnis hast oder was ausdrücklich frei verfügbar ist, und halte dich an die
> Nutzungsbedingungen der jeweiligen Plattform. Die Verantwortung liegt bei dir.

---

## ✨ Was kann die App?

- 📎 **Einzelne Beiträge:** Link einfügen, der Dienst wird automatisch erkannt. Vorschau mit Bild, Titel und Konto.
- 🎵 **Bild + Ton oder nur Ton:** Bei Videos wahlweise das ganze Video (Standard) oder nur den Ton als MP3.
- 👤 **Ganze Profile:** alle Medien eines Kontos als ZIP-Album, mit Pausen gegen Sperren, „Nur Neues“ und Fortsetzen. Der Host lädt weiter, auch wenn du das Handy sperrst.
- 📱 **Handy-tauglich:** App starten, QR-Code scannen, am Handy im WLAN bedienen und direkt in Galerie oder Downloads speichern.
- 🔐 **Login direkt in der App:** Die echte Login-Seite des Dienstes öffnet sich auf dem Gerät, das du gerade nutzt, auch mit 2-Faktor.
  Danach behält dein Gerät nur die Login-Cookies, das Passwort wird nirgends gespeichert. Wiederkehrer werden erkannt.
- 📤 **Teilen an Media-Leecher:** Links direkt aus Instagram & Co. teilen (Android als installierte App, iPhone per Kurzbefehl).
- 🔒 **Alles verschlüsselt:** HTTPS auch im Heimnetz, mit einem eigenen Zertifikat, das beim ersten Start erzeugt wird.
- 🧭 **Einrichtungsassistent:** Führt beim ersten Öffnen kurz durch: welche Dienste, Login jetzt oder später.
- 🔄 **Bleibt aktuell:** yt-dlp und gallery-dl aktualisieren sich beim Start und täglich, neue App-Versionen werden angezeigt.
- 🧳 **Der Host ist nur Durchreiche:** Logins, Verlauf und Dateien bleiben bei dir im Browser bzw. am Handy.
  Daten verweilen auf dem Host nur im RAM, Aufenthalt max. 30 Minuten (ganze Profile max. 2 Stunden, ab 2 GB auf der Platte unter `/tmp`). Browser und Daten auf dem Host werden nie ausgelesen.

### 🌍 Nicht nur Instagram

Instagram war der Anfang, aber unter der Haube arbeiten [yt-dlp](https://github.com/yt-dlp/yt-dlp) und
[gallery-dl](https://github.com/mikf/gallery-dl). Damit gehen

**Instagram · TikTok · Facebook · X/Twitter · YouTube · Reddit · Threads · Pinterest · Vimeo**

und [hunderte weitere Seiten](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)
(z. B. Tumblr, Imgur, Twitch-Clips, SoundCloud …).
Klappt das eine Werkzeug nicht, versucht die App automatisch das andere.

### 🚫 Keine Werbung, aber auch kein Werbeblocker

Die App selbst zeigt **keine Werbung** und sammelt nichts. Sie **blockt aber auch nichts**:
Was die Plattformen selbst ausliefern (z. B. Werbung in Instagram oder X), bleibt unangetastet.

---

## 🚀 Installation

> [!TIP]
> **Schritt-für-Schritt-Anleitungen für jede Plattform stehen im [Wiki](https://github.com/zer0de-r00tSec/Media-Leecher/wiki)**, so ausführlich, dass es wirklich jeder schafft.

| Plattform | Kurz | Anleitung |
|---|---|---|
| 🐧 **Linux** (Mint, Ubuntu, Debian) | `git clone` + `./install.sh` | [Wiki: Linux](https://github.com/zer0de-r00tSec/Media-Leecher/wiki/Installation-Linux) |
| 📦 **Linux AppImage** | Datei laden, ausführbar machen, starten | [Wiki: AppImage](https://github.com/zer0de-r00tSec/Media-Leecher/wiki/Installation-AppImage) |
| 🪟 **Windows** 10/11 | Setup-.exe aus den [Releases](https://github.com/zer0de-r00tSec/Media-Leecher/releases/latest) | [Wiki: Windows](https://github.com/zer0de-r00tSec/Media-Leecher/wiki/Installation-Windows) |
| 🍎 **macOS** | Homebrew + Quellcode, oder Docker | [Wiki: macOS](https://github.com/zer0de-r00tSec/Media-Leecher/wiki/Installation-macOS) |
| 🐳 **Docker** | `docker compose up -d` | [Wiki: Docker](https://github.com/zer0de-r00tSec/Media-Leecher/wiki/Installation-Docker) |
| 🟧 **Unraid** | Template aus `packaging/unraid` | [Wiki: Unraid](https://github.com/zer0de-r00tSec/Media-Leecher/wiki/Installation-Unraid) |

### Schnellstart Linux

```bash
git clone https://github.com/zer0de-r00tSec/Media-Leecher.git
cd Media-Leecher
./install.sh
```

Der Installer

1. prüft `python3`, `python3-venv` und `ffmpeg` und bietet an, sie nachzuinstallieren,
2. kopiert die App nach `~/.local/share/media-leecher`,
3. richtet eine eigene Python-Umgebung ein (dein System-Python bleibt unberührt, auch ein global gesetztes `PYTHONPATH` stört nicht),
4. lädt den Chromium für das Login-Fenster (einmalig ca. 150 MB) und bietet bei Bedarf fehlende Systembibliotheken an,
5. legt den Befehl `media-leecher` und einen Eintrag im Startmenü an,
6. fragt optional nach einer festen Adresse (IP oder Name) für QR-Code und Zertifikat,
7. fragt, ob die Ports **8764 und 8765** in der Firewall (`ufw`) freigegeben werden sollen, damit das Handy zugreifen kann.

Nicht mit `sudo` starten, der Installer fragt selbst, wenn er Rechte braucht.
**Update:** Die App meldet sich, wenn es eine neue Version gibt. Dann beenden, im heruntergeladenen Ordner `git pull` und `./install.sh` ausführen
(ohne Git: *Code → Download ZIP*, entpacken, `./install.sh`). Einstellungen, Zertifikat und Login-Browser bleiben erhalten, die Geräte müssen nichts neu einrichten.
**Entfernen:** `~/.local/share/media-leecher/install.sh --uninstall`

<details>
<summary>Ohne Installer starten</summary>

```bash
sudo apt install python3-venv ffmpeg
./start.sh
```

Beim ersten Start wird die Python-Umgebung im Ordner `.venv` eingerichtet (1 bis 2 Minuten) und das Zertifikat erzeugt.
</details>

---

## 📱 Benutzung

1. `media-leecher` im Terminal starten (oder **Media Leecher** im Startmenü).
2. Im Terminal erscheinen ein Link für den Host selbst und ein **QR-Code fürs Handy** (gleiches WLAN).
3. **Beim ersten Mal pro Gerät:** Die Seite führt durch die Installation des Zertifikats (siehe unten).
4. Der Einrichtungsassistent fragt, welche Dienste du nutzt. Login geht sofort oder später.
5. Link einfügen, Vorschau ansehen, „Bild + Ton“ oder „Nur Ton“, laden, aufs Gerät speichern.
6. Beenden mit **Strg+C**. Die App läuft nur, solange das Terminal offen ist.

**Ganzes Profil:** Tab „Profil“, Link einfügen, auswählen was (Beiträge, Reels, Stories …), Albumname wählen, „Profil laden“.
Am Ende gibt es eine **ZIP mit einem Album-Ordner** (am PC entpacken, auf Android in „Dateien“ entpacken, dann zeigt die
Galerie das Album) oder „In Fotos sichern“ am Handy. Details: [LIESMICH-Profile.md](profile_downloader/LIESMICH-Profile.md).

### 🔒 Zertifikat (einmal pro Gerät)

Damit auch im Heimnetz alles per HTTPS läuft, erzeugt die App beim ersten Start eine eigene kleine Zertifizierungsstelle.
Beim ersten Öffnen auf einem Gerät führt die Seite Schritt für Schritt durch die Installation. **Bitte nicht wegklicken**,
sonst zeigt der Browser Warnungen, und „In Fotos sichern“ sowie „als App installieren“ gehen nicht.

- Das Zertifikat gilt nur für Adressen im Heimnetz und kann keine echten Webseiten fälschen.
- **Firefox auf Android:** zusätzlich einmal „Drittanbieter-CA-Zertifikate verwenden“ in den geheimen Einstellungen einschalten, die Seite zeigt wie.
- Ports: **8765** = App (HTTPS), **8764** = nur die Einrichtungsseite (HTTP).
- Schritt-für-Schritt für **iPhone, Android, Samsung, Xiaomi, Windows, macOS, Linux und Firefox**, auch zum Entfernen: siehe [FAQ](FAQ.md).

### 🔑 Login

Die App bekommt **nie dein Passwort**. Der Login ist optional, viele öffentliche Inhalte gehen auch ohne.
Fehlt für einen Link der Login, weist die App darauf hin.

Unter **„Konten“** beim Dienst auf **Login** tippen. Es öffnet sich ein **Login-Fenster mit der echten Login-Seite**
des Dienstes, direkt auf dem Gerät, das du gerade nutzt (Handy oder PC). Du tippst wie gewohnt, auch 2-Faktor-Codes.

Dahinter läuft auf dem Host ein **Wegwerf-Browser im RAM**. Sobald du eingeloggt bist, gehen nur die Login-Cookies
an dein Gerät, und der Browser wird samt Profil gelöscht. Dein Passwort wird nirgends gespeichert.

- **Wiederkehrer:** Ein gültiger Login wird einfach benutzt. Ist er abgelaufen, öffnet sich beim nächsten Link das Login-Fenster.
- **Alternativ:** eine `cookies.txt` vom Gerät hochladen oder bei einigen Diensten Cookie-Werte von Hand eintragen.
- **Optional: Einmal-Export mit der Mini-Erweiterung „Login-Brücke“** ([extension/](extension/)): Bist du im Browser schon eingeloggt,
  übergibt sie auf Knopfdruck die Logins **dieses Browsers** an die Media-Leecher-Seite im selben Browser,
  danach kannst du sie gleich wieder entfernen. Sie liest nur die Cookies der unterstützten Dienste, speichert und sendet nichts. Für Chrome, Brave, Edge und
  Firefox (auch Android), nicht für iPhone und Chrome auf Android. Installation in [extension/LIESMICH.md](extension/LIESMICH.md).

Unter „Konten“ steht jeder Dienst mit Knöpfen: eingeloggt **Logout** und **Cache leeren**, nicht eingeloggt **Daten löschen**.
Abgelaufene Logins werden automatisch entfernt. Die Logins bleiben im Browser des Geräts, mit dem du die App bedienst,
und gehen nur für den jeweiligen Download verschlüsselt an den Host. Jedes Gerät hat seinen eigenen Login.

> [!WARNING]
> Login-Cookies sind so viel wert wie dein Passwort. Gib sie nicht weiter und benutze die App nur im eigenen Netz.


### 👥 Mehrere Geräte und Leute

- **Logins** liegen pro Browser. Wer deinen Link nutzt, ist nicht automatisch mit deinen Konten eingeloggt.
- **Aufträge, Dateien und Login-Fenster** sieht nur das Gerät, das sie gestartet hat (eigene Geräte-ID).
- Der **Zugriffsschlüssel** im QR-Code gilt für alle. Wer ihn hat, kann die App benutzen, und seine Downloads laufen
  über deinen Host und deine IP. Jemanden aussperren: `access_key` in `settings.json` leeren und neu starten,
  dann müssen alle Geräte neu scannen.

### 💾 Aufs Handy speichern

- **Android:** „Aufs Gerät speichern“ legt die Datei in *Downloads*, die Galerie zeigt sie dort an.
- **iPhone:** über das Teilen-Menü direkt „In Fotos sichern“.

### 📤 Teilen an Media-Leecher

- **Android:** in Chrome Menü → **„App installieren“**. Danach steht Media-Leecher im Teilen-Menü von Instagram & Co.
- **iPhone:** [Kurzbefehl „Media-Leecher“ hinzufügen](https://www.icloud.com/shortcuts/b322c9ecc1b24b6fae10012b34f3c72e).
  Beim Hinzufügen fragt er nach der Adresse, die du in der App kopierst. Anleitung auch in der App auf der Startseite.

---

## ⚙️ Einstellungen

Beim ersten Start entstehen `settings.json` und `.browsers/` im Installationsordner, das Zertifikat liegt in `~/.config/media-leecher/certs/` (alles nur für deinen Benutzer lesbar):

| Schlüssel | Standard | Bedeutung |
|---|---|---|
| `host` | `0.0.0.0` | `127.0.0.1` = nur der Host selbst, ohne Handy |
| `address` | leer | feste Adresse für QR-Code und Zertifikat (z. B. `192.168.0.7` oder `meinpc.local`), leer = automatisch. Fragt auch der Installer |
| `public_url` | leer | öffentliche https-Adresse hinter Reverse-Proxy/Tunnel (z. B. `https://leech.example.org`), QR-Code ohne Port, kein Zertifikat auf den Geräten nötig |
| `port` | `8765` | Port der App (HTTPS). Die Einrichtungsseite läuft auf `port − 1` |
| `access_key` | zufällig | Zugriffsschlüssel, steckt im QR-Code. Neuer Wert = Geräte müssen neu scannen |
| `temp_dir` | `/dev/shm` | temporärer Arbeitsordner (RAM) |
| `temp_ttl_minutes` | `30` | nicht abgeholte Dateien werden spätestens dann gelöscht |
| `login_browser` | leer | anderer Browser fürs Login-Fenster (leer = eigener Chromium) |

Nach Änderungen die App neu starten.

---

## 🛠️ Probleme?

| Problem | Lösung |
|---|---|
| Handy erreicht die Seite nicht | gleiches WLAN? Firewall: `sudo ufw allow 8764:8765/tcp` |
| Browser warnt vor unsicherer Verbindung | Zertifikat noch nicht installiert: Einrichtungsseite `http://<host-ip>:8764` öffnen |
| „Login nötig“ / privates Profil | Cookies im Bereich „Konten“ eintragen bzw. erneuern |
| Login-Fenster bleibt leer / startet nicht | `./install.sh` erneut ausführen und die Systembibliotheken nachinstallieren lassen |
| Plötzlich geht nichts mehr | App neu starten, dann werden yt-dlp und gallery-dl sofort aktualisiert |
| Video ohne Ton, „Nur Ton“ geht nicht | `sudo apt install ffmpeg` |
| Sehr langes Video bricht ab | `/dev/shm` ist zu klein (halber RAM). In `settings.json` `temp_dir` auf einen Ordner auf der Platte setzen |
| Konto kurz gesperrt („429“) | Instagram mag viele Abrufe nicht. Pausen lassen, Profile nicht am Stück laden |

Mehr Antworten (auch direkt in der App unter „FAQ“), auch zum Zertifikat auf **iPhone, Android (Samsung, Xiaomi …), Windows, macOS, Linux und Firefox**,
stehen in der **[FAQ](FAQ.md)**.

---

## 📄 Lizenz

[MIT](LICENSE). Mach damit, was du willst, aber ohne Gewähr.

Dieses Projekt ist nicht mit Instagram, Meta, X oder einer anderen Plattform verbunden.
Es nutzt die freien Werkzeuge [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense) und
[gallery-dl](https://github.com/mikf/gallery-dl) (GPL-2.0), die bei der Installation separat geladen werden.

---

<details>
<summary>🇬🇧 English (short)</summary>

**Media-Leecher** is a small self-hosted web app: paste a link from Instagram, Facebook, X or
[any site yt-dlp / gallery-dl supports](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md),
and save the media to your phone or PC (video, or audio only). Whole profiles work too. HTTPS with a local CA. Runs on your own device (PC, laptop, server, NAS; Linux, Windows, macOS, Docker),
your phone connects via QR code on the same Wi‑Fi. The host only passes data through; logins, logs and
files stay on the client.

The app shows no ads of its own, but it doesn't block anything either: ads served by the platforms stay.

**Only download your own content or content that is freely available.** Respect copyright and the platforms' terms.

```bash
git clone https://github.com/zer0de-r00tSec/Media-Leecher.git && cd Media-Leecher && ./install.sh
```

MIT licensed.
</details>

---

<div align="center">
<sub>Media-Leecher · <a href="https://github.com/zer0de-r00tSec/Media-Leecher">github.com/zer0de-r00tSec/Media-Leecher</a> · MIT</sub>
</div>
