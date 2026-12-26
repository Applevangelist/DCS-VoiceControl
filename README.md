# DCS-Sprachsteuerung, Prototyp 0.1

Push-to-Talk -> Whisper (lokal) -> Befehl -> UDP -> MOOSE

## Einrichtung

1. In `DCS World\Scripts\MissionScripting.lua` müssen `require` und `package` freigegeben sein (wie für MOOSE `SOCKET`). Nach jedem DCS-Update prüfen.
2. In der Mission nach `Moose.lua` die Datei `VoiceControl.lua` laden, danach im eigenen Skript:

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
