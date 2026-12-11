# Ganze Profile laden

Lädt alle Medien eines Profils von **Instagram**, **X/Twitter** oder **Facebook**. **Empfohlen am Rechner**, weil ein ganzes Profil als ZIP-Datei kommt.

## Ablauf
1. Im Tab **„Konten“** für die Plattform anmelden (Cookies), sonst geht nur Öffentliches.
2. Tab **„Profil“**: Profil-Link einfügen, z. B. `https://www.instagram.com/name/`, `https://x.com/name`, `https://www.facebook.com/name`.
3. Auswählen, was geladen wird (Instagram: Beiträge, Reels, Stories, Highlights …).
4. **Albumname** wählen: Anzeigename des Profils (z. B. „Max Muster“, Fallback Accountname), Accountname oder eigener Name.
5. **„Profil laden“**. Danach kannst du die Seite schließen oder das Handy sperren, der PC lädt fertig.
6. Zurück in der App steht **„✓ Download fertig“**:
   - **ZIP herunterladen**: `<Album>.zip` mit einem Ordner `<Album>/`. Am Rechner einfach entpacken. Auf Android in „Dateien“ entpacken, dann erscheint der Ordner in der Galerie als Album.
   - **In Fotos sichern** (Handy): holt die Dateien aufs Handy und öffnet das Teilen-Menü, dort „Bilder sichern“ (20 pro Tipp). Auf dem iPhone landen sie unter „Zuletzt“. Eine Web-App darf keine Fotoalben anlegen.
   - **Jetzt vom PC löschen**, sonst löscht der PC alles automatisch **2 Stunden** nach Ende.

## Speicher auf dem PC
- Bis **2 GB** liegt alles im RAM (`/dev/shm`). Wird das Profil größer, wechselt die App **während des Laufs** automatisch auf die Platte (`/tmp`). Bereits Geladenes bleibt im RAM, Neues geht auf die Platte.
- Vorab schätzen geht nicht zuverlässig: Instagram & Co. nennen Dateigrößen erst beim Laden, und eine Vorab-Abfrage aller Beiträge wären doppelt so viele Anfragen (Bot-Gefahr). Deshalb wird live gemessen.
- Login-Cookies, Cache und halb geladene Dateien bleiben immer im RAM, nie auf der Platte.
- Die ZIP wird beim Herunterladen direkt gestreamt, also nicht extra gepackt. Sie braucht keinen zusätzlichen Platz.
- Wird auch die Platte knapp (unter 1 GB frei), pausiert der Download: bisherigen Teil als ZIP holen, dann „Weiter laden“.
- Beim Neustart der App wird alles Übriggebliebene gelöscht.

## Nur Neues & Fortsetzen
- Wenn du die ZIP herunterlädst oder in Fotos sicherst, merkt sich dein Gerät die Dateien. **„Erneut / fortsetzen“** im Verlauf überspringt die.
- **„Nur Neues“** (Standard): Nach 20 bekannten Dateien in Folge wird der Rest übersprungen. Ideal zum Aktualisieren.

## Einstellungen (`settings.json`, optional)
```json
"profile_ram_limit_mb": 2048,
"profile_keep_minutes": 120,
"profile_disk_dir": "",
"profile_sleep": {"download": "1.0-3.0", "request": "2.0-5.0", "extractor": "2.0-4.0", "429": "180"}
```

## Rate-Limits
Immer nur ein Profil gleichzeitig, zufällige Pausen, bei „429 Too Many Requests“ automatisch 3 Minuten warten. Der PC lädt nacheinander, nicht parallel, damit er nicht als Bot auffällt.

## Grenzen
- Facebook wird von gallery-dl am wenigsten stabil unterstützt (vor allem Fotos/Alben).
- Massen-Downloads können gegen die Regeln der Plattformen verstoßen, schlimmstenfalls wird das Konto vorübergehend gesperrt.
