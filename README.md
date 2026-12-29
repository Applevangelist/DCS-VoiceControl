# DCS-Sprachsteuerung, Prototyp 0.2

Deutsch | [English](README.en.md)

SRS oder Mikrofon -> Whisper (lokal) -> Befehl -> UDP -> MOOSE

## Einrichtung

1. In `DCS World\Scripts\MissionScripting.lua` müssen `require` und `package` freigegeben sein (wie für MOOSE `SOCKET`). Nach jedem DCS-Update prüfen.
2. Die Klasse `VOICECONTROL` gehört nach MOOSE 2.10.0 zu MOOSE (`Sound/VoiceControl.lua`). Nur bei älteren Versionen nach `Moose.lua` die Datei `VoiceControl.lua` von hier laden. Danach im eigenen Skript:

   ```lua
   voice = VOICECONTROL:New(10310)
   voice:AddAwacs(myawacs)
   voice:AddFlightControl(myatc)
   voice:AddAirboss(myairboss)
   voice:Start()
   ```

   Nur die Zeilen für Objekte übernehmen, die es in der Mission gibt.
3. `pip install faster-whisper sounddevice pynput rapidfuzz numpy`

## Test

1. Ohne Mikrofon: `python dcs_voice.py --player "Name" --text`, dann z. B. `awacs bogey dope` tippen.
2. Mit Mikrofon: `python dcs_voice.py --player "Name"`. Der erste Start lädt das Whisper-Modell herunter.

Der Name muss genau dem Spielernamen in DCS entsprechen. Skript und Mission laufen auf demselben PC.

## Über SRS (für alle Spieler)

1. Im SRS-Server den External AWACS Mode einschalten und Passwörter für Blau und Rot setzen.
2. Mission mit `VOICECONTROL` starten. Sie meldet dem Skript alle 5 Sekunden Kanäle und Spieler.
3. Auf demselben PC wie DCS: `python dcs_voice.py --srs 127.0.0.1:5002`
   Das Skript fragt nach den Passwörtern. Ohne Nachfrage: Umgebungsvariablen `SRS_BLUE_PASSWORD` und `SRS_RED_PASSWORD`.
   Passwörter nie ins Repo schreiben.

Die Spieler funken normal über SRS. Frequenz und Modulation bestimmen, wer gerufen wird (AWACS, Tower, Marshal, LSO).
Die Frequenzen kommen aus den MOOSE-Objekten. Teilen sich zwei Stellen einen Kanal, steht eine Warnung in `dcs.log`. Stationen desselben Platzes dürfen sich eine Frequenz teilen.

- Gehört werden nur Spieler, nicht die TTS-Stimmen.
- Hat FLIGHTCONTROL eigene Frequenzen für Ground, Approach oder Departure, wird auch dort zugehört.
- Ein Ruf auf der falschen Frequenz wird nicht ausgeführt. Die gerufene Stelle nennt die richtige, z.B. "contact Batumi Tower on 261".
  Abbrüche ("abort ...") und Abfragen wie ATIS gelten auf jeder Frequenz des Platzes. Die Antwort kommt dort, wo gerufen wurde.
- FLIGHTCONTROL wiederholt gesprochene Rufe nicht mit der TTS-Stimme des Piloten. Bei Rufen über das F10-Menü spricht sie weiter.
- Im Einzelspieler kennt SRS die Koalition unter Umständen nicht. Dann muss im SRS-Server "Coalition Audio Security" aus sein.
- Sprüche mit "cleared" gelten als Readback und lösen nichts aus.
- Auch andere Readbacks beim Tower bleiben still, z.B. "taxi to runway ...", "contacting tower ..." oder "holding short ...".
  Eine Anfrage im selben Spruch zählt: "holding short, ready for departure" fragt den Start an.
- Auf der LSO-Frequenz gibt es kein "Say again?".
- `--debug` zeigt, welche Clients und Funkgeräte SRS meldet und was gefunkt wird.
- `--threads 4` begrenzt die Kerne, die Priorität liegt unter der von DCS.

In einer leeren Mission zum Ausprobieren: `TestAwacs.lua` statt der eigenen `voice`-Zeilen laden (251.000 MHz AM, Blau).

## Dauerbetrieb auf dem Server

**Ohne Python:** `VoiceControl-windows.zip` aus den [Releases](https://github.com/Applevangelist/DCS-VoiceControl/releases) entpacken. Das Modell `small.en` liegt bei, Internet braucht es nicht.
Dann wie unten, nur mit `VoiceControl.exe` statt `start_server.bat`. Die EXE ist nicht signiert, Windows warnt beim ersten Start.

1. `server.example.ini` nach `server.ini` kopieren und die SRS-Passwörter eintragen. Sie stehen dort im Klartext, die Datei bleibt lokal.
2. Die Ports in `server.ini` müssen zur Mission passen, vor `voice:Start()`:

   ```lua
   voice = VOICECONTROL:New(15310)
   voice.infoport = 15311
   ```

   Beide sind nur lokal (127.0.0.1) und brauchen keine Freigabe in der Firewall. Ohne Angabe gelten 10310 und 10311.
   Auf Servern mit mehreren DCS-Instanzen sind die oft belegt.
3. `start_server.bat` starten. Endet der Bot, startet er nach 5 bis 60 Sekunden neu. Beenden mit Strg+C.
4. Logs liegen in `logs/`, pro Tag eine Datei. Sie enthalten Spielernamen und erkannten Text und werden nach `log_days` Tagen gelöscht.

Automatisch bei der Anmeldung starten (Pfad anpassen, ohne Leerzeichen, einmalig ausführen):

```
schtasks /create /tn "DCS VoiceControl" /sc onlogon /tr "C:\DCS-VoiceControl\start_server.bat"
```

## Erkennung messen (ohne DCS)

`python dcs_voice.py --test AWACS` (auch `ATC`, `CARRIER` oder ohne Angabe alle) zeigt die Sätze nacheinander an.
Am Ende stehen Trefferquote, Verzögerung und alle Fehler da. Die Aufnahmen bleiben lokal in `recordings/`.

Dieselben Aufnahmen mit einem anderen Modell prüfen:
`python dcs_voice.py --replay recordings/<Ordner> --model medium.en`

"Say again" ist harmlos, "wrong command" nicht: dort zuerst die Phrasen anpassen.

## Tasten

F13 = AWACS, F14 = ATC, F15 = Carrier. HOTAS-Tasten darauf legen oder `PTT_KEYS` oben in `dcs_voice.py` ändern.
Reagieren die Tasten in DCS nicht, das Skript mit denselben Rechten starten wie DCS.

## Befehle

Alle Phrasen stehen in `PHRASES` in `dcs_voice.py` (Englisch). Bei Unsicherheit kommt "Say again?".
Commit, Unable und Abort gehen nur mit `PlayerCapAssignment`, die VID-Meldungen nur bei ROE POLICE oder VID, wie im F10-Menü.

## Fehlersuche

In `dcs.log` nach `VOICECONTROL` suchen.

## Lizenz

Copyright (C) 2026 Applevangelist. GNU General Public License v3, wie MOOSE, siehe `LICENSE`. Ohne Gewähr.
Das Projekt enthält keinen Code von SRS. Die Python-Pakete werden getrennt installiert und haben ihre eigenen Lizenzen.
