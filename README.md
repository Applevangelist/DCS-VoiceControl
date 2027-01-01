# DCS-Sprachsteuerung, Prototyp 0.6

Deutsch | [English](README.en.md)

[![Video: Sprachsteuerung für DCS mit MOOSE](https://img.youtube.com/vi/GCiO07MjWJc/hqdefault.jpg)](https://youtu.be/GCiO07MjWJc)

[Video auf YouTube ansehen](https://youtu.be/GCiO07MjWJc)

SRS oder Mikrofon -> Whisper (lokal) -> Befehl -> UDP -> MOOSE

## Welche Variante?

Es gibt den Bot als fertige `VoiceControl.exe` und als Python-Skript. Die Erkennung und die Befehle sind gleich.

| | A: `VoiceControl.exe` | B: Python |
|---|---|---|
| Geeignet für | Server und eigene Missionen mit SRS | dasselbe, dazu Mikrofon ohne SRS, Testen, eigene Phrasen |
| Voraussetzung | Windows, sonst nichts | Python 3.12 oder neuer und einige Pakete |
| Größe | entpackt etwa 670 MB, Modell liegt bei | klein, lädt Pakete und Modell beim ersten Mal herunter |
| Einstellungen | `server.ini` | `server.ini` oder Befehlszeile |

Wer nur funken will, nimmt die EXE. In beiden Fällen läuft der Bot auf demselben PC wie DCS bzw. der DCS-Server.

## Mission und SRS vorbereiten (für beide Varianten)

1. In `DCS World\Scripts\MissionScripting.lua` müssen `require` und `package` freigegeben sein (wie für MOOSE `SOCKET`). Nach jedem DCS-Update prüfen.
2. Die Klasse `VOICECONTROL` gehört nach MOOSE 2.10.0 zu MOOSE (`Sound/VoiceControl.lua`). Nur bei älteren Versionen nach `Moose.lua` die Datei `VoiceControl.lua` von hier laden. Danach im eigenen Skript:

   ```lua
   voice = VOICECONTROL:New()
   voice:AddAwacs(myawacs)
   voice:AddFlightControl(myatc)
   voice:AddAirboss(myairboss)
   voice:AddCtld(myctld)   -- ab VOICECONTROL 0.4.0
   voice:AddCsar(mycsar)   -- ab VOICECONTROL 0.4.0
   voice:Start()
   ```

   Nur die Zeilen für Objekte übernehmen, die es in der Mission gibt.
3. Im SRS-Server den External AWACS Mode einschalten und Passwörter für Blau und Rot setzen.

## Variante A: VoiceControl.exe

1. `VoiceControl-windows.zip` aus den [Releases](https://github.com/Applevangelist/DCS-VoiceControl/releases) herunterladen und den ganzen Ordner entpacken, z. B. nach `C:\DCS-VoiceControl`.
   Die EXE braucht die Ordner `_internal` und `models` daneben.
2. `server.example.ini` nach `server.ini` kopieren und ausfüllen, siehe [server.ini](#serverini).
3. `VoiceControl.exe` starten. Sie ist nicht signiert, deshalb warnt Windows beim ersten Start: "Weitere Informationen", dann "Trotzdem ausführen".

Internet braucht sie nicht, solange in `server.ini` das Modell `small.en` steht. Für eine neue Version den Ordner ersetzen und die eigene `server.ini` behalten.

## Variante B: Python

1. Dieses Repo herunterladen ("Code", dann "Download ZIP") oder mit Git klonen.
2. Pakete installieren. In der Eingabeaufforderung (cmd) im Projektordner, einmalig:

   ```
   py -m venv .venv
   .venv\Scripts\activate
   pip install faster-whisper rapidfuzz numpy sounddevice pynput
   ```

   `sounddevice` und `pynput` braucht nur, wer ohne SRS direkt ins Mikrofon spricht.
3. Bot starten, entweder mit `server.ini` oder von Hand:
   - **Mit `server.ini`** (wie die EXE, für den Dauerbetrieb): `server.example.ini` nach `server.ini` kopieren, ausfüllen, siehe [server.ini](#serverini), und `start_server.bat` starten.
     Die Datei nimmt die Umgebung `.venv` von selbst, wenn es sie gibt, sonst das normale Python.
   - **Von Hand:** `python dcs_voice.py --srs 127.0.0.1:5002`. Das Skript fragt nach den Passwörtern.
     Ohne Nachfrage: Umgebungsvariablen `SRS_BLUE_PASSWORD` und `SRS_RED_PASSWORD`. Passwörter nie ins Repo schreiben.

Der erste Start lädt das Whisper-Modell herunter.
Alle `python`-Befehle in dieser Anleitung gehen nur mit aktivierter Umgebung, in einem neuen Fenster also zuerst wieder `.venv\Scripts\activate`.

### Ohne SRS testen

1. Ohne Mikrofon: `python dcs_voice.py --player "Name" --text`, dann z. B. `awacs bogey dope` tippen.
2. Mit Mikrofon: `python dcs_voice.py --player "Name"`, siehe [Tasten](#tasten).

Der Name muss genau dem Spielernamen in DCS entsprechen.

## Demomission

[VoiceControl-Demo.miz](https://github.com/Applevangelist/DCS-VoiceControl/raw/main/demo/VoiceControl-Demo.miz) ist eine fertige Mission zum Ausprobieren (Kaukasus, Batumi). MOOSE und das Skript sind enthalten, Mods braucht sie nicht.

1. Mission und SRS wie [oben](#mission-und-srs-vorbereiten-für-beide-varianten) vorbereiten, Schritt 2 entfällt. Die Sprachausgabe von MOOSE über SRS (`MSRS`) muss auf diesem PC eingerichtet sein.
2. Den Bot starten (Variante A oder B) und die Mission im Mehrspieler hosten, alle Plätze sind Client-Slots.
3. Einsteigen (F-5E, F-14B, F-16C, F-4E oder F/A-18C), in SRS die Frequenz einstellen und funken:

| Stelle | Frequenz (AM) | Zum Beispiel |
|---|---|---|
| Batumi Tower | 261 | "request startup", "request taxi", "ready for departure" |
| GCI "Magic" | 255 | "checking in", "picture", "bogey dope" |
| Marshal | 305 | "marking moms", "commencing" |
| LSO | 264 | "radio check" |

## server.ini

Gilt für `VoiceControl.exe` und `start_server.bat`.

- **Adresse und Passwörter:** `srs` ist die Adresse des SRS-Servers. `blue_password` und `red_password` sind die Passwörter des External AWACS Mode, eine Seite kann leer bleiben.
  Sie stehen dort im Klartext, die Datei bleibt lokal.
- **Ports:** 10310 und 10311 sind der Standard und passen zur Mission. Sind sie belegt, z. B. bei mehreren DCS-Instanzen,
  nur `port` ändern, z. B. auf 15310, und denselben in der Mission angeben: `voice = VOICECONTROL:New(15310)`.
  Der zweite Port ist immer der nächste, hier also 15311.
  Mit VOICECONTROL vor 0.4.1 in der Mission zusätzlich `voice.infoport = 15311` setzen, vor `voice:Start()`.

  Beide sind nur lokal (127.0.0.1) und brauchen keine Freigabe in der Firewall.
- **Modell und Kerne:** `model` ist das Whisper-Modell, andere als `small.en` werden beim ersten Start heruntergeladen. `threads` begrenzt die Kerne, die Priorität liegt unter der von DCS.

Endet der Bot, startet er nach 5 bis 60 Sekunden neu. Beenden mit Strg+C.
Logs liegen in `logs/`, pro Tag eine Datei. Sie enthalten Spielernamen und erkannten Text und werden nach `log_days` Tagen gelöscht.

Automatisch bei der Anmeldung starten (Pfad anpassen, ohne Leerzeichen, einmalig ausführen), für die EXE:

```
schtasks /create /tn "DCS VoiceControl" /sc onlogon /tr "C:\DCS-VoiceControl\VoiceControl.exe"
```

Für Python `start_server.bat` statt `VoiceControl.exe` eintragen.

## Funken

Ob zuerst die Mission oder der Bot startet, ist egal. Die Mission meldet dem Bot alle 5 Sekunden Kanäle und Spieler.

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

In einer leeren Mission zum Ausprobieren: `TestAwacs.lua` statt der eigenen `voice`-Zeilen laden (251.000 MHz AM, Blau).

### Intercom: CTLD und CSAR

Truppen, Kisten und Rettung laufen über das Intercom von SRS, eine Frequenz ist nicht nötig. Der Bot (neuer als `exe-5`) hört dort bei allen mit, die das F10-Menü von CTLD oder CSAR haben.

- Im SRS-Client eine Taste für **Intercom PTT** belegen. Sie sendet immer auf das Intercom, egal welches Funkgerät gewählt ist.
- Vor jedem Befehl steht "Crew" oder "Chief", z. B. "Chief, drop troops". Alles andere wird ignoriert, "Say again?" gibt es hier nicht.
- Nach dem Ruf noch 2 bis 3 Sekunden ruhig schweben: CTLD prüft die Position erst, wenn der Ruf erkannt ist.
- Hot Mic besser abschalten. Sendet SRS 15 Sekunden ohne Pause, wird der Spruch ignoriert. In der Gazelle: DCS-Optionen, Spezial, SA342.
- Die Ka-50 hat in SRS kein Intercom.

## Erkennung messen (nur Python, ohne DCS)

`python dcs_voice.py --test AWACS` (auch `ATC`, `CARRIER` oder ohne Angabe alle) zeigt die Sätze nacheinander an.
Am Ende stehen Trefferquote, Verzögerung und alle Fehler da. Die Aufnahmen bleiben lokal in `recordings/`.

Dieselben Aufnahmen mit einem anderen Modell prüfen:
`python dcs_voice.py --replay recordings/<Ordner> --model medium.en`

"Say again" ist harmlos, "wrong command" nicht: dort zuerst die Phrasen anpassen.

## Tasten

Nur für Variante B mit Mikrofon ohne SRS. Mit SRS gelten die normalen Sendetasten von SRS.

F13 = AWACS, F14 = ATC, F15 = Carrier. HOTAS-Tasten darauf legen oder `PTT_KEYS` oben in `dcs_voice.py` ändern.
Reagieren die Tasten in DCS nicht, das Skript mit denselben Rechten starten wie DCS.

## Befehle

Beispiele für alle Befehle: [COMMANDS.md](COMMANDS.md).

Die Phrasen stehen in `PHRASES` in [dcs_voice.py](dcs_voice.py) (Englisch). Ändern lassen sie sich nur in Variante B. Bei Unsicherheit kommt "Say again?".
Commit, Unable und Abort gehen nur mit `PlayerCapAssignment`, die VID-Meldungen nur bei ROE POLICE oder VID, wie im F10-Menü.

## Fehlersuche

- In `dcs.log` nach `VOICECONTROL` suchen.
- Der Bot bleibt bei `Waiting for the mission ...`: Die Mission läuft nicht oder die Ports in `server.ini` und Mission sind verschieden.
- Zeigen, welche Clients und Funkgeräte SRS meldet und was gefunkt wird (vorher den laufenden Bot beenden, fragt nach den Passwörtern):
  - EXE, in der Eingabeaufforderung im Ordner: `VoiceControl.exe --bot --srs 127.0.0.1:5002 --model models\small.en --debug`
  - Python: `python dcs_voice.py --srs 127.0.0.1:5002 --debug`
  - Bei anderen Ports zusätzlich `--port 15310`
- `signed in as BLUE`, danach immer wieder `no UDP answer`: Port und Passwort stimmen, aber die Antworten von SRS über UDP kommen nicht an.
  - Häufigste Ursache: In der `server.cfg` des SRS-Servers steht bei `SERVER_IP` eine feste Adresse. SRS nimmt TCP dann trotzdem überall an, UDP aber nur dort.
    SRS-Server beenden, `SERVER_IP` auf `0.0.0.0` setzen, neu starten. Die Clients verbinden sich weiter mit der gewohnten Adresse.
  - Läuft SRS auf demselben PC, in `server.ini` `srs = 127.0.0.1:5002` (mit dem eigenen Port) eintragen, nicht die öffentliche IP oder einen Domainnamen.
  - Hört man auch sonst nichts über SRS, benutzt vielleicht ein anderes Programm den UDP-Port: `netstat -ano -p udp | findstr :5002`
  - Sonst den SRS-Port in der Firewall auch für UDP freigeben, nicht nur für TCP, und es ohne VPN versuchen.
- Der Bot versteht alles, aber man hört keine Antwort: Die Sprachausgabe von MOOSE braucht denselben SRS-Port, `Port` in `Moose_MSRS.lua`.
  `DCS-SR-ExternalAudio.exe` sendet immer an `127.0.0.1`, auch dafür muss `SERVER_IP` auf `0.0.0.0` stehen.
- Python, `ModuleNotFoundError: No module named ...`: Die Pakete fehlen in dem Python, das benutzt wird, meist in einer leeren `.venv`. Schritt 2 von Variante B ausführen.

## Lizenz

Copyright (C) 2026 Applevangelist. GNU General Public License v3, wie MOOSE, siehe `LICENSE`. Ohne Gewähr.
Das Projekt enthält keinen Code von SRS. Die Python-Pakete haben ihre eigenen Lizenzen und werden getrennt installiert.
Nur `VoiceControl.exe` bringt sie mit, dazu Whisper, Opus und weitere Software. Lizenzen und Quellcode: [licenses/THIRD-PARTY.md](licenses/THIRD-PARTY.md).

Die EXE enthält einige Bibliotheken von Intel und Microsoft, deren Quellcode nicht offen ist. Damit jeder sie trotzdem weitergeben darf,
gilt zusätzlich zur GPL diese Erlaubnis (verbindlich ist der englische Text):

> Additional permission under GNU GPL version 3 section 7
>
> If you modify this Program, or any covered work, by linking or combining it with the Intel oneAPI Math Kernel Library (oneMKL),
> the Intel OpenMP Runtime Library or the Microsoft Visual C++ and Universal C Runtime (or a modified version of those libraries),
> containing parts covered by the license terms of those libraries, the licensors of this Program grant you additional permission
> to convey the resulting work. The Corresponding Source for a non-source form of such a combination does not need to include
> the source code of those libraries.

Für alles andere gilt die GPL unverändert. Wer das Programm ändert, darf diese Erlaubnis in seiner Fassung weglassen.
