# ❓ FAQ – Media-Leecher

Fragen und Hinweise rund um Installation, Zertifikat, Login und Downloads.
Zurück zur [README](https://github.com/zer0de-r00tSec/Media-Leecher#readme).

- [Installation & Start](#-installation--start)
- [Zertifikat & HTTPS](#-zertifikat--https)
- [Login & Cookies](#-login--cookies)
- [Downloads](#-downloads)
- [Daten & Datenschutz](#-daten--datenschutz)
- [Rechtliches](#%EF%B8%8F-rechtliches)

---

## 🚀 Installation & Start

**Warum soll ich `install.sh` nicht mit `sudo` starten?**
Die App läuft als dein normaler Benutzer und wird nach `~/.local/share/media-leecher` installiert.
Der Installer fragt selbst nach `sudo`, wenn er Pakete (`python3-venv`, `ffmpeg`) oder die Firewall-Regel braucht.

**Bei mir ist `PYTHONPATH` global gesetzt. Stört das?**
Nein. Installer und `start.sh` setzen `PYTHONPATH`, `PYTHONHOME` und Benutzer-Pakete für die App zurück.
Die App nutzt nur ihre eigene Python-Umgebung (`.venv`), dein System-Python bleibt unberührt.

**Welche Ports braucht die App? Das Handy erreicht die Seite nicht.**
- **8765** = die App (HTTPS)
- **8764** = nur die Einrichtungsseite fürs Zertifikat (HTTP)

Ist `ufw` aktiv, beide freigeben: `sudo ufw allow 8764:8765/tcp`. Handy und Rechner müssen im selben WLAN sein.

**`media-leecher` wird im Terminal nicht gefunden.**
`~/.local/bin` ist noch nicht im `PATH`. Einmal ab- und wieder anmelden, oder im Startmenü „Media-Leecher“ starten.

**Wie aktualisiere ich?**
Die App zeigt oben einen Hinweis, wenn es eine neue Version gibt. Dann beenden (Strg+C), im heruntergeladenen Ordner
`git pull` und `./install.sh` ausführen. Ohne Git: auf GitHub *Code → Download ZIP*, entpacken, `./install.sh`.
yt-dlp und gallery-dl aktualisiert die App selbst, beim Start und dann täglich.

**Wie werde ich die App wieder los?**
`~/.local/share/media-leecher/install.sh --uninstall`. Die ufw-Regel entfernst du mit `sudo ufw delete allow 8764:8765/tcp`,
das Zertifikat auf den Geräten wie unten beschrieben.

---

## 🔒 Zertifikat & HTTPS

**Warum überhaupt ein Zertifikat?**
Damit auch im Heimnetz alles verschlüsselt läuft, also auch deine Login-Cookies. Ohne HTTPS erlauben die Handy-Browser
außerdem kein „In Fotos sichern“ und kein „Als App installieren“.
Die App erzeugt dafür beim ersten Start eine eigene kleine Zertifizierungsstelle (CA) in `~/.config/media-leecher/certs/`.

**Ist das gefährlich?**
Die CA ist auf private Netzadressen beschränkt (Name Constraints). Sie kann keine Zertifikate für echte Webseiten
wie instagram.com oder deine Bank ausstellen. Der private Schlüssel verlässt deinen Rechner nie.

**Muss ich das Zertifikat nach einem Update neu installieren?**
Nein. Die CA liegt außerhalb des App-Ordners in `~/.config/media-leecher/certs/`. Updates, Neuinstallation oder
neu entpackte ZIP ändern sie nicht. Nur wenn dieser Ordner gelöscht wird, entsteht eine neue CA. Das meldet die App
beim Start, dann auf jedem Gerät das alte Profil entfernen und das neue installieren.
Erstelldatum und Ablaufdatum stehen im Terminal und auf der Einrichtungsseite, damit du sie mit dem Profil auf dem Gerät vergleichen kannst.

### 📲 Zertifikat installieren und entfernen

Das Zertifikat heißt **„Media-Leecher lokale CA (Rechnername)“**, die Datei `media-leecher-ca.crt`.
Du bekommst es auf der Einrichtungsseite (`http://<rechner-ip>:8764`, steckt im QR-Code).
Menünamen weichen je nach Version und Hersteller leicht ab. Bei Fragen hilft die Suche in den Einstellungen nach „Zertifikat“.

<details>
<summary><b>iPhone / iPad (iOS, iPadOS)</b></summary>

**Installieren**
1. In **Safari** die Einrichtungsseite öffnen und das Zertifikat laden. Die Frage „Profil laden?“ mit *Erlauben* beantworten.
   (Ein „Öffnen mit …“ gibt es dabei nicht, das Profil landet direkt in den Einstellungen.)
2. **Einstellungen** öffnen, ganz oben steht **„Profil geladen“**: antippen → *Installieren* → Code eingeben.
   Die Warnung „nicht überprüft“ ist bei einem eigenen Zertifikat normal → noch zweimal *Installieren*.
3. **Pflicht:** **Einstellungen → Allgemein → Info** → ganz nach unten → **Zertifikatsvertrauenseinstellungen** →
   Schalter bei „Media-Leecher lokale CA“ einschalten. Ohne diesen Schritt warnt Safari weiter.
   Der Punkt steckt unter *Info*, nicht unter „VPN & Geräteverwaltung“. Fehlt die CA dort trotz installiertem Profil,
   ist das ein bekannter iOS-18-Fehler (vor allem nach einem Update von iOS 16): Profil entfernen, neu starten, neu installieren.

**Entfernen:** Einstellungen → Allgemein → **VPN & Geräteverwaltung** → „Media-Leecher“ → *Profil entfernen*.
</details>

<details>
<summary><b>Android allgemein (Pixel, Motorola, Nokia …)</b></summary>

**Installieren**
1. Zertifikat auf der Einrichtungsseite laden (landet in *Downloads*). Antippen zum Öffnen klappt auf Android meist nicht,
   das Zertifikat muss über die Einstellungen installiert werden:
2. **Einstellungen → Sicherheit und Datenschutz → Weitere Sicherheitseinstellungen → Verschlüsselung und Anmeldedaten →
   Zertifikat installieren → CA-Zertifikat** → *Trotzdem installieren* → Datei `media-leecher-ca.crt` wählen.

**Entfernen:** … Verschlüsselung und Anmeldedaten → **Vertrauenswürdige Anmeldedaten** → Reiter *Nutzer* → „Media-Leecher“ → *Entfernen*.
</details>

<details>
<summary><b>Samsung (One UI)</b></summary>

**Installieren:** Einstellungen → **Sicherheit und Datenschutz → Weitere Sicherheitseinstellungen →
Vom Gerätespeicher installieren → CA-Zertifikat** → *Trotzdem installieren* → Datei wählen.

**Entfernen:** … Weitere Sicherheitseinstellungen → **Sicherheitszertifikate anzeigen** → Reiter *Benutzer* → „Media-Leecher“ → *Entfernen*.
</details>

<details>
<summary><b>Xiaomi, Redmi, POCO (MIUI / HyperOS)</b></summary>

**Installieren:** Einstellungen → **Passwörter und Sicherheit → Datenschutz → Verschlüsselung und Anmeldedaten →
Zertifikat installieren → CA-Zertifikat** → Datei wählen.
(Ältere MIUI: Einstellungen → Weitere Einstellungen → Datenschutz → Verschlüsselung und Anmeldedaten.)

**Entfernen:** … Verschlüsselung und Anmeldedaten → **Vertrauenswürdige Anmeldedaten** → Reiter *Nutzer* → „Media-Leecher“ → *Entfernen*.
</details>

<details>
<summary><b>Firefox auf Android</b></summary>

Firefox auf Android nutzt die Android-Zertifikate erst, wenn du einmal den versteckten Schalter einschaltest:
Einstellungen → **Über Firefox** → fünfmal auf das Firefox-Logo tippen → zurück → **Geheime Einstellungen** →
**„Drittanbieter-CA-Zertifikate verwenden“** einschalten. Vorher das Zertifikat wie oben in Android installieren.
Chrome, Samsung Internet und Edge nutzen die Android-Zertifikate direkt.
</details>

<details>
<summary><b>Windows 10 / 11</b></summary>

**Installieren** (gilt für Edge und Chrome)
1. `media-leecher-ca.crt` doppelklicken → **Zertifikat installieren** → *Aktueller Benutzer*.
2. **Alle Zertifikate in folgendem Speicher speichern** → *Durchsuchen* → **Vertrauenswürdige Stammzertifizierungsstellen**.
3. *Fertig stellen*, Sicherheitswarnung mit *Ja* bestätigen. Browser neu starten.

**Entfernen:** `Win + R` → `certmgr.msc` → Vertrauenswürdige Stammzertifizierungsstellen → Zertifikate →
„Media-Leecher lokale CA“ → Rechtsklick → *Löschen*.
</details>

<details>
<summary><b>macOS</b></summary>

**Installieren** (gilt für Safari und Chrome)
1. `media-leecher-ca.crt` doppelklicken → **Schlüsselbundverwaltung** öffnet sich, in den Schlüsselbund *Anmeldung* hinzufügen.
2. In der Schlüsselbundverwaltung „Media-Leecher lokale CA“ doppelklicken → **Vertrauen** aufklappen →
   „Bei Verwendung dieses Zertifikats“ auf **Immer vertrauen** → Fenster schließen, Passwort eingeben.

**Entfernen:** Schlüsselbundverwaltung → Anmeldung → Zertifikate → „Media-Leecher lokale CA“ → Rechtsklick → *Löschen*.
</details>

<details>
<summary><b>Linux (Mint, Ubuntu, Debian)</b></summary>

**Systemweit installieren** (für Programme, die den System-Speicher nutzen)
```bash
sudo cp media-leecher-ca.crt /usr/local/share/ca-certificates/media-leecher-ca.crt
sudo update-ca-certificates
```
**Chrome / Chromium / Brave** haben unter Linux einen eigenen Speicher:
Einstellungen → Datenschutz und Sicherheit → Sicherheit → **Zertifikate verwalten** → *Zertifizierungsstellen* →
*Importieren* → Haken bei „Diesem Zertifikat zur Identifizierung von Websites vertrauen“.

**Entfernen**
```bash
sudo rm /usr/local/share/ca-certificates/media-leecher-ca.crt
sudo update-ca-certificates --fresh
```
In Chrome: im selben Menü bei „Media-Leecher“ → *Löschen*.

Tipp: Am Rechner selbst brauchst du das Zertifikat oft gar nicht, `https://localhost:8765` reicht, wenn du die Warnung einmal bestätigst.
</details>

<details>
<summary><b>Firefox, Waterfox, LibreWolf (Desktop)</b></summary>

Diese Browser haben einen **eigenen Zertifikatsspeicher** und ignorieren den des Systems (unter Linux immer,
unter Windows/macOS je nach Einstellung).

**Installieren:** Einstellungen → **Datenschutz & Sicherheit** → ganz unten *Zertifikate* → **Zertifikate anzeigen** →
Reiter *Zertifizierungsstellen* → **Importieren** → `media-leecher-ca.crt` → Haken bei
**„Dieser CA vertrauen, um Websites zu identifizieren“** → OK.

**Entfernen:** selbes Fenster → „Media-Leecher“ (unter *Media-Leecher*) auswählen → **Löschen oder Vertrauen entziehen**.
</details>

**Der Browser warnt trotzdem vor einer unsicheren Verbindung.**
- iPhone: Schritt 3 oben prüfen.
- Firefox: eigener Zertifikatsspeicher, dort importiert? Firefox Android: Schalter vergessen?
- Am Rechner in Chrome unter Linux: eigener Speicher, siehe oben.
- Hat sich die IP-Adresse des Rechners geändert (anderes WLAN, VPN)? App neu starten, das Server-Zertifikat deckt dann alle aktuellen
  Netzwerkadressen ab. Die CA bleibt gleich, auf den Geräten musst du nichts neu installieren.
- Im Zweifel die Einrichtungsseite `http://<rechner-ip>:8764` erneut öffnen.

**Geht auch ein „echtes“ Zertifikat, z. B. Let's Encrypt?**
Für eine eigene Domain wäre das möglich und ist für spätere Versionen (z. B. Docker) vorgemerkt.
Für reine Heimnetz-Adressen stellt Let's Encrypt keine Zertifikate aus, darum die eigene CA.

---

## 🔑 Login & Cookies

**Muss ich mich einloggen?**
Nein. Viele öffentliche Inhalte gehen ohne Login. Den Einrichtungsassistenten am Anfang kannst du überspringen (später unter „Konten“ → „Einrichtungsassistent“ wieder starten).
Fehlt für einen Link ein Login, weist die App darauf hin.

**Wie logge ich mich ein?**
Unter „Konten“ beim Dienst auf **Login**. Ein Login-Fenster zeigt die echte Login-Seite des Dienstes, direkt auf dem Gerät,
das du gerade nutzt (iPhone, Android, PC, egal). Die Eingabefelder der Seite erscheinen darüber als normale Felder,
Knöpfe im Bild tippst du direkt an. 2-Faktor-Codes gehen genauso.

**Funktioniert mein Passwort-Manager?**
Ja. Weil die Felder echte Felder auf deinem Gerät sind, füllen iCloud-Schlüsselbund, Bitwarden, 1Password, Firefox & Co. sie aus.
Da die Adresse deines Rechners nicht „instagram.com“ ist, schlägt der Manager den Eintrag evtl. nicht von selbst vor:
am iPhone über der Tastatur auf 🔑 **Passwörter** tippen und den Eintrag suchen.

**Wie funktioniert das Login-Fenster, und was passiert mit meinem Passwort?**
Auf dem Rechner startet ein **Wegwerf-Chromium im RAM**, das Fenster zeigt dir dessen Bild und schickt deine Eingaben hin.
Sobald du eingeloggt bist, gehen nur die **Login-Cookies an dein Gerät**, danach wird der Browser samt Profil gelöscht.
Das Passwort läuft nur durch diesen Wegwerf-Browser und wird nirgends gespeichert.

**Muss ich mich jedes Mal neu einloggen?**
Nein. Ein gültiger Login wird einfach benutzt. Erst wenn er abgelaufen ist, öffnet sich beim nächsten Link das Login-Fenster.
Ist der alte Login doch noch gültig, schließt sich das Fenster sofort von selbst.

**Das Login-Fenster lädt beim ersten Mal lange.**
Beim ersten Login lädt der Rechner einmalig einen eigenen Chromium (ca. 150 MB) in den App-Ordner `.browsers/`.
Der Installer erledigt das normalerweise schon. Startet er nicht, `./install.sh` erneut ausführen und die
Systembibliotheken nachinstallieren lassen.

**Geht es auch ohne Login-Fenster?**
Ja: Cookies mit einer Erweiterung wie „cookies.txt“ exportieren und hochladen, oder bei einigen Diensten Cookie-Werte von Hand
eintragen. Am iPhone lässt sich keine `cookies.txt` exportieren, dort ist das Login-Fenster der Weg.

**Warum kann die App nicht einfach die Cookies aus meinem Browser lesen, wenn ich schon eingeloggt bin?**
Das verhindert der Browser: Eine Webseite darf niemals die Cookies einer anderen Seite lesen,
sonst könnte jede Seite dein Instagram-Konto übernehmen. Darum loggst du dich im Login-Fenster ein.
Der Rechner, auf dem Media-Leecher läuft, wird bewusst **nie** ausgelesen. Logins kommen immer nur vom Gerät, das du gerade nutzt:
Login-Fenster, `cookies.txt` oder Werte von Hand.

**Ich bin im Browser schon eingeloggt. Geht es ohne neuen Login?**
Ja, per **Einmal-Export** mit der Mini-Erweiterung „Login-Brücke“ (App → Konten → „Logins aus diesem Browser übernehmen“).
Eine Webseite darf die Cookies anderer Seiten nicht lesen, deshalb geht das nur über so eine Erweiterung.
- Sie läuft **nicht im Hintergrund**. Sie tut nur etwas, wenn du ihr Fenster öffnest und tippst.
- Sie hat **keine Dauerrechte**: Die Erlaubnis, die Cookies der Dienste zu lesen, wird beim Klick erteilt und direkt danach wieder entzogen.
- Sie gibt die Logins nur an die offene Media-Leecher-Seite im selben Browser. Nichts verlässt das Gerät, der Rechner mit dem Server wird nie ausgelesen.
- Danach entfernst du sie mit „Erweiterung jetzt entfernen“. In Firefox als „temporäres Add-on“ geladen, ist sie beim nächsten Browser-Neustart ohnehin weg.

Wo es geht: Firefox/Waterfox/LibreWolf und Chrome/Brave/Edge am PC. Firefox für Android nur mit einer von Mozilla signierten Fassung
(kostenlos, nicht gelistet, Anleitung in `extension/LIESMICH.md`). iPhone/iPad und Chrome auf Android: keine Erweiterungen möglich,
dort das Login-Fenster nutzen.

**Instagram meldet „ungewöhnliche Anmeldung“.**
Kann beim ersten Login über das Fenster passieren, weil es für Instagram ein neuer Browser ist. In der Instagram-App bestätigen,
dass du das warst. Danach bleibt der Login gültig, bis er abläuft.

**Was machen die Knöpfe unter „Konten“?**
| Knopf | Wann | Was passiert |
|---|---|---|
| **Login** | nicht eingeloggt | Cookies für den Dienst hinterlegen |
| **Logout** | eingeloggt | Login von diesem Gerät entfernen |
| **Cache leeren** | eingeloggt | Verlauf und Vorschauen des Dienstes löschen |
| **Daten löschen** | nicht eingeloggt | alle Reste des Dienstes auf diesem Gerät entfernen |

Abgelaufene Logins entfernt die App automatisch. Handy und PC haben getrennte Logins (jeder Browser für sich).

**Wie teile ich Links direkt an Media-Leecher?**
- **Android:** in Chrome Menü → „App installieren“. Danach steht Media-Leecher im Teilen-Menü.
  Klappt nur mit installiertem Zertifikat (HTTPS).
- **iPhone:** fertiger Kurzbefehl: in der App auf der Startseite „Adresse kopieren“ → „Kurzbefehl hinzufügen“ → Adresse einsetzen.
  Direkt: [Kurzbefehl „Media-Leecher“](https://www.icloud.com/shortcuts/b322c9ecc1b24b6fae10012b34f3c72e). Ändert sich die Adresse, im Kurzbefehl die erste Aktion „Text“ anpassen.

---

## 📥 Downloads

**Welche Seiten gehen?**
Instagram, TikTok, Facebook, X/Twitter, YouTube, Reddit, Threads, Pinterest, Vimeo und
[alles, was yt-dlp](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) oder
[gallery-dl](https://github.com/mikf/gallery-dl/blob/master/docs/supportedsites.md) kann.
Der Dienst wird am Link erkannt, du musst nichts einstellen.

**„Bild + Ton“ oder „Nur Ton“?**
Standard ist das ganze Video. „Nur Ton“ speichert eine MP3. Für beides braucht der Rechner `ffmpeg`.

**Was bedeutet „Höchstens N Dateien“ beim Profil?**
Eine Obergrenze, wie viele Dateien höchstens von einem Profil geladen werden, z. B. die neuesten 50.
Leer = alles. Mit Grenze gibt es auch einen Prozentbalken.

**Und „Nur Neues“?**
Sobald 20 schon bekannte Dateien hintereinander kommen, hört die App auf. Ideal zum Aktualisieren eines Profils.

**Mein Konto wurde kurz gesperrt / „429 Too Many Requests“.**
Instagram mag viele Abrufe in kurzer Zeit nicht. Die App macht schon Pausen, bei großen Profilen trotzdem
lieber in Etappen laden.

**Ein sehr langes Video bricht ab.**
Der Arbeitsordner liegt im RAM (`/dev/shm`, höchstens halb so groß wie dein Arbeitsspeicher).
In `settings.json` `temp_dir` auf einen Ordner auf der Festplatte setzen.

**Plötzlich geht bei einer Plattform nichts mehr.**
Die Plattformen ändern oft etwas. App neu starten, dann aktualisiert sie ihre Download-Werkzeuge still im Hintergrund.
Hilft das nicht: Login unter „Konten“ erneuern.

---

## 🧳 Daten & Datenschutz

**Was bleibt auf dem Rechner?**
Nur das Programm, `settings.json` (Port, Zugriffsschlüssel), das Zertifikat in `~/.config/media-leecher/certs/` und `.browsers/` (Chromium ohne Daten).
**Daten verweilen auf dem Host nur im RAM, Aufenthalt max. 30 Minuten.** Nach dem Abholen werden sie sofort gelöscht,
beim Beenden der App ebenfalls.

**Ein Kumpel nutzt denselben Link. Sieht er meine Sachen?**
Nein. Jeder Browser bekommt beim ersten Öffnen eine eigene, zufällige Geräte-ID. Deine Logins liegen nur in deinem Browser.
Aufträge, Dateien und Login-Fenster sieht nur das Gerät, das sie gestartet hat. Für andere gibt es sie schlicht nicht.
Er kann den Rechner aber zum Laden mitbenutzen, denn der Zugriffsschlüssel ist für alle gleich. Wer das nicht will,
gibt den Link nicht weiter. Einen neuen Schlüssel bekommst du, wenn du `access_key` in `settings.json` leerst und neu startest.

**Und Logins und Verlauf?**
Nur im Browser deines Geräts. Logins gehen für den jeweiligen Download verschlüsselt an den Rechner und werden danach gelöscht.
Beim Login über das Fenster läuft das Passwort nur durch den Wegwerf-Browser im RAM, der danach samt Profil gelöscht wird.

**Was liegt dauerhaft im App-Ordner?**
Das Programm, `settings.json` und `.browsers/` (der leere Chromium fürs Login-Fenster, ohne Profil oder Daten).

**Zeigt die App Werbung oder sammelt sie Daten?**
Nein. Sie blockt aber auch nichts: Werbung, die die Plattformen selbst ausliefern, bleibt.

---

## ⚖️ Rechtliches

**Was darf ich laden?**
**Nur eigene oder frei verfügbare Inhalte.** Fremde Fotos und Videos sind urheberrechtlich geschützt.
Halte dich an die Nutzungsbedingungen der Plattformen. Die Verantwortung liegt bei dir.

**Ist das Projekt offiziell?**
Nein. Media-Leecher ist nicht mit Instagram, Meta, X, TikTok oder einer anderen Plattform verbunden.
