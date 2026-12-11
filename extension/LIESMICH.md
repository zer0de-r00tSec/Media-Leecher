# Media-Leecher Login-Brücke (Browser-Erweiterung)

Gibt auf Knopfdruck die Logins von Instagram, Facebook, X, TikTok, YouTube, Reddit, Threads, Pinterest und Vimeo
aus **diesem** Browser an die geöffnete Media-Leecher-Seite **im selben Browser**. Die App legt sie dort im
localStorage ab, wie bei jedem anderen Login.

- Einmal-Export: kein Hintergrund-Skript, keine Dauerrechte. Die Lese-Erlaubnis für die Dienste wird beim Klick
  angefragt und direkt nach dem Übergeben wieder entzogen. Danach „Erweiterung jetzt entfernen“.
- Liest nur die Cookies dieser Dienste, nur wenn du im Popup tippst.
- Übergibt sie nur an einen Tab, der sich als Media-Leecher ausweist (HTTPS, `application-name`).
- Speichert selbst nichts, sendet nichts ins Netz.
- Der Rechner, auf dem Media-Leecher läuft, wird nie ausgelesen.

## Installieren

**Chrome, Brave, Edge (PC):** Ordner entpacken → `chrome://extensions` → „Entwicklermodus“ an →
„Entpackte Erweiterung laden“ → diesen Ordner wählen.

**Firefox, Waterfox, LibreWolf (PC), zum Ausprobieren:** `about:debugging` → „Dieser Firefox“ →
„Temporäres Add-on laden“ → `manifest.json`. Bleibt bis zum Neustart des Browsers.

**Firefox dauerhaft und Firefox für Android:** Firefox installiert nur von Mozilla signierte Erweiterungen.
Das Signieren ist kostenlos und privat („nicht gelistet“, erscheint nicht im Add-on-Store):
1. Auf https://addons.mozilla.org/developers/ mit einem Firefox-Konto anmelden.
2. „Neues Add-on einreichen“ → **„Auf eigener Website“** (nicht gelistet) → die ZIP hochladen.
3. Nach der automatischen Prüfung (meist Minuten) die signierte `.xpi` herunterladen.
4. PC: `.xpi` in Firefox öffnen → Hinzufügen.
   Android: Firefox → Einstellungen → Über Firefox → 5× aufs Logo tippen → zurück →
   „Add-on aus Datei installieren“ → `.xpi` wählen.

**Nicht möglich:** iPhone/iPad (Safari-Erweiterungen nur als App im App Store) und Chrome auf Android.
Dort ist das Login-Fenster in der App mit Passwort-Manager der Weg.

## Benutzen
Media-Leecher in diesem Browser öffnen → Erweiterungs-Symbol (Android: Menü → Erweiterungen) →
„Media-Leecher Login-Brücke“ → „Erlauben“ → Dienste ankreuzen → „Ausgewählte übergeben“ → „Erweiterung jetzt entfernen“.
(Chrome schließt das Fenster beim „Erlauben“ manchmal. Dann einfach noch einmal aufs Symbol tippen.)
