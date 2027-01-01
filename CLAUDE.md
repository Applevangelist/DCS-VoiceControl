# DCS-VoiceControl

Sprachsteuerung für DCS World. Spieler funken normal über SRS, der Bot erkennt den Befehl lokal mit Whisper und ruft in der Mission dieselben MOOSE-Methoden auf wie das F10-Menü. Bedienung und Einrichtung stehen in `README.md`.

## Ablauf

```
Spieler -> SRS-Client -> SRS-Server -> srs_client.py (Opus, UDP) -> Whisper -> Parser
        -> JSON per UDP 127.0.0.1:10310 -> VoiceControl.lua -> AWACS / FLIGHTCONTROL / AIRBOSS / CTLD / CSAR
VoiceControl.lua -> JSON per UDP 127.0.0.1:10311 -> Bot (Kanäle und Spieler, alle 5 s)
```

## Dateien

- `VoiceControl.lua`: MOOSE-Klasse `VOICECONTROL`, läuft in der Mission. Das Original liegt in MOOSE (`Sound/VoiceControl.lua`), hier eine identische Kopie für ältere MOOSE-Versionen und die Tests. Immer beide ändern. Braucht `require` und `package` desanitized.
- `dcs_voice.py`: Phrasen, Parser, Whisper, SRS-Brücke. Modi: `--srs`, Mikrofon, `--text`, `--test`, `--replay`, dazu `--debug`.
- `srs_client.py`: SRS-Client, der nur zuhört.
- `server.py`, `start_server.bat`, `server.example.ini`: Dauerbetrieb mit Neustart und Tageslog.
- `.github/workflows/exe.yml`: baut `VoiceControl.exe` (`server.py` samt Bot, PyInstaller) unter Windows, testet sie mit echter Sprache und Whisper und legt sie als Release-Entwurf ab.
- `licenses/`: Lizenztexte für die EXE. `collect.py` legt sie beim Bauen ins Paket und bricht ab, wenn eine Bibliothek in `THIRD-PARTY.md` fehlt.
  `av` und `ctranslate2` sind deshalb auf feste Versionen gesetzt.
- Die EXE enthält kein FFmpeg (x264 und x265 stehen unter GPL und vertragen sich nicht mit den Intel-Bibliotheken in `ctranslate2`).
  Aus dem Paket `av` kommt nur die Opus-DLL als `opus.dll` mit, `srs_client.py` ruft sie direkt auf. Ohne die Datei (Python-Weg) dekodiert PyAV.
- Für die geschlossenen Bibliotheken von Intel und Microsoft in der EXE steht in beiden READMEs eine Zusatzerlaubnis nach Abschnitt 7 der GPLv3.
  Fremden GPL-Code deshalb nicht ins Paket nehmen, für den kann sie nicht gelten.
- `TestAwacs.lua`: AWACS-Attrappe für eine leere Mission (251.000 MHz AM, Blau).
- `demo/VoiceControl-Demo.miz`: Demomission mit eingebettetem MOOSE und Skript. Sie enthält eine eigene Kopie der Klasse, bei Änderungen an `VOICECONTROL` neu bauen.
- `tests/`: laufen ohne DCS, SRS und Whisper gegen nachgebaute Gegenstellen. `test_exe.py` läuft nur mit `VOICE_EXE`.

## Nachrichten

- Bot an Mission: `{"unitid", "player", "channel", "cmd"}`. Im Mikrofon- und Textmodus `{"player", "facility", "cmd"}`.
- Mission an Bot: `{"type": "channels", "channels": [{"id", "kind", "side", "freq" in MHz, "mod"}], "players": [Namen und Objekt-IDs]}`.
- `kind`: AWACS, ATC, MARSHAL, LSO, CREW. CREW ist das Intercom einer Maschine (`mod` 2, `unit` = Objekt-ID), der Befehl entscheidet zwischen CTLD und CSAR. Marshal und LSO gehören beide zu AIRBOSS (`CARRIER` in Lua).

## Neuer Befehl

1. Phrase in `PHRASES` (`dcs_voice.py`), bei Marshal und LSO auch `CHANNEL_PHRASES` prüfen.
2. Gleicher Befehlsname mit Methode in `VOICECONTROL.Commands` (`VoiceControl.lua`).
3. Beispiel in `COMMANDS.md` und `COMMANDS.en.md` ergänzen. Ein Test vergleicht beide Listen mit den Phrasen.
4. Aufruf: AWACS bekommt die GROUP, FLIGHTCONTROL den Gruppennamen, AIRBOSS den Unit-Namen.

## Entscheidungen, die bleiben sollen

- Empfangenen Text nie als Code ausführen (kein `loadstring`). Nur Befehle aus der festen Tabelle.
- Beide UDP-Ports nur auf 127.0.0.1. Bot und DCS laufen auf derselben Maschine.
- Die Standardports 10310 und 10311 stehen auch in der MOOSE-Klasse. Nur an beiden Stellen zusammen ändern. Der zweite ist immer `port` + 1, in der Klasse (ab 0.4.1) wie im Bot, außer `infoport` bzw. `info_port` ist gesetzt.
- Die Mission nie blockieren: Sockets mit `settimeout(0)`, Erkennung immer außerhalb von DCS.
- Die Frequenz bestimmt die Stelle, nicht der gesprochene Name. Kanäle sind eindeutig, sonst Warnung in `dcs.log`.
- Den Sprecher bestimmt SRS, nicht das gesprochene Callsign. SRS nutzt die Laufzeit-ID (`Unit.getObjectID`), nicht die Unit-ID der Mission. Der Name ist nur Reserve.
- Nur Spieler aus der Mission werden verarbeitet. So hört der Bot die TTS-Antworten von AWACS und Tower nicht.
- Im Einzelspieler meldet SRS die Koalition 0 (Spectator) und wechselnde Namen. Dann zählt nur die Objekt-ID.
- Lieber "Say again?" als ein falscher Befehl. Abbrüche, Check-out und Emergency brauchen 92 statt 80 Punkte.
- "cleared" gilt als Readback und löst nichts aus. Auf LSO gibt es kein "Say again?".
- Weitere Readbacks auf ATC-Frequenzen (`ATC_READBACK`) unterdrücken nur "Say again?". Eine Anfrage im selben Spruch wird ausgeführt.
- FLIGHTCONTROL kann eigene Frequenzen für Ground, Approach und Departure haben (`stations`, ab 0.9.0). Jede wird ein eigener Kanal mit `station`.
- Falsche Station: Der Ruf wird nicht ausgeführt, die gerufene Stelle nennt die richtige (`_IsWrongStation`). Ausnahmen stehen in `AnyStation`.
- Antworten von FLIGHTCONTROL kommen auf der Frequenz, auf der gerufen wurde (`_CallOnStation`).
- Teilen sich Stationen eines Platzes eine Frequenz, sind sie ein Kanal. Es antwortet die zuständige Station unter ihrem Namen.
- Der Spieler hat schon selbst gesprochen, daher schweigt die TTS-Stimme des Piloten bei Sprachrufen (`_CallWithoutPilotVoice`).
- Pro Koalition eine SRS-Verbindung mit eigenem Passwort, je 11 Kanäle.
- Intercom hören: Der Bot trägt die Maschine als `IntercomUnitId` in einen Funkkanal ein, höchstens 11 pro Verbindung.
- Auf dem Intercom braucht jeder Befehl "Crew" oder "Chief" direkt davor (`CREW_KEYWORDS`), nur Füllwörter dürfen dazwischen. Nie "Say again?".
  "unload" und "on load" zählen als "drop", sonst würde "unload crates" laden.
- `temperature=0` und `MAX_TOKENS` bei Whisper nicht entfernen: Geräusch hielt die Erkennung sonst über 40 s auf.
- Die C-130 braucht keine Befehle für Fracht, sie hat einen Schalter im Cockpit.
- SRS steht unter GPLv3: keinen Code übernehmen, nur nach `PROTOCOL.md` im SRS-Repo arbeiten. SkyEye (MIT) taugt als Vorlage.
- Passwörter nur in `server.ini` oder Umgebungsvariablen, nie im Repo, im Log oder als Argument.
- Code und Kommentare auf Englisch, README auf Deutsch (`README.md`) und Englisch (`README.en.md`), beide immer zusammen ändern. Lua im MOOSE-Stil.

## Stand 27.12.2026

Mit echtem DCS und SRS bestätigt, im Einzelspieler unter Windows:
- Ganze Kette mit der Attrappe und danach mit einem echten MOOSE-AWACS.
- TTS-Stimme des AWACS wird ignoriert.
- AWACS-Phrasen: 13 von 13 richtig (`small.en`, CPU), im Mittel 1,4 s, mit laufendem DCS 2,2 s bei einem Spruch.

Noch nicht in echt getestet:
- Multiplayer, mehrere Sprecher gleichzeitig, Rot und Blau zusammen.
- FLIGHTCONTROL und AIRBOSS, auch die Erkennung ihrer Phrasen.
- `start_server.bat`, `server.py` und der Autostart unter Windows.

Am 31.12.2026 mit echtem DCS und SRS bestätigt: Intercom, Schlüsselwort, CTLD (Truppen absetzen, Ladung anzeigen) und CSAR (Vermisste anzeigen). Kisten, Truppen aufnehmen und die CSAR-Signale noch nicht.

## Offene Punkte

1. Auf dem Server (16 Kerne, keine GPU) in Betrieb nehmen. Dort reichen `faster-whisper rapidfuzz numpy`.
2. Phrasen und Schwellen anhand der Logs nachziehen (Zeilen mit `SAY_AGAIN`, falsche Befehle).
3. Klären: Die Clientliste im SRS-Server zeigte den Bot als Spectator, obwohl die Anmeldung als Blau bestätigt war.
4. Ideen: "Say again" gesprochen über SRS, PLAYERTASK als weitere Stelle.

Geplant, erst nach dem Test mit einer Instanz auf dem Server:

5. Ein Bot für mehrere Server. Mehrere DCS-Instanzen auf einem Rechner, jede mit eigenem SRS-Server (eigene IP und eigener Port).
   Whisper nur einmal laden, `server.ini` mit einem Abschnitt pro Server, eine gemeinsame Warteschlange. Vorher anhand der Logs prüfen, ob die Verzögerung reicht.
6. Nur ein fester Port pro Instanz statt zwei. Der Bot meldet sich regelmäßig bei der Mission, sie schickt Kanäle und Spieler an den Absender zurück.
   Damit entfällt `infoport`. Betrifft auch die MOOSE-Klasse. Zusammen mit Punkt 5 umsetzen.

Bewusst nicht: ein DCS-Plugin mit Hook oder DLL. Die Klasse kommt mit MOOSE, geredet wird über UDP, und gestartet wird der Bot über die Windows-Aufgabenplanung.
Die Erkennung bleibt ein eigener Prozess: Ein Absturz soll nicht den Server beenden, und die Priorität bleibt unter der von DCS.

## Tests

```
pip install pytest lupa rapidfuzz numpy av
python -m pytest tests
```

Mit `MOOSE_PATH` (Checkout von MOOSE, Branch develop) werden auch die Methodennamen gegen den echten Code geprüft. Bisher nur unter Linux gelaufen.
