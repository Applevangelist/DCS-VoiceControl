# DCS voice control, prototype 0.2

[Deutsch](README.md) | English

SRS or microphone -> Whisper (local) -> command -> UDP -> MOOSE

## Setup

1. `require` and `package` must be enabled in `DCS World\Scripts\MissionScripting.lua` (as for MOOSE `SOCKET`). Check this after every DCS update.
2. The class `VOICECONTROL` is part of MOOSE after version 2.10.0 (`Sound/VoiceControl.lua`). Only for older versions, load the file `VoiceControl.lua` from here after `Moose.lua`. Then in your own script:

   ```lua
   voice = VOICECONTROL:New(10310)
   voice:AddAwacs(myawacs)
   voice:AddFlightControl(myatc)
   voice:AddAirboss(myairboss)
   voice:Start()
   ```

   Only use the lines for objects that exist in your mission.
3. `pip install faster-whisper sounddevice pynput rapidfuzz numpy`

## Test

1. Without a microphone: `python dcs_voice.py --player "Name" --text`, then type e.g. `awacs bogey dope`.
2. With a microphone: `python dcs_voice.py --player "Name"`. The first start downloads the Whisper model.

The name must be exactly the player name in DCS. The script and the mission run on the same PC.

## Via SRS (for all players)

1. Switch on the External AWACS Mode in the SRS server and set passwords for blue and red.
2. Start the mission with `VOICECONTROL`. It reports channels and players to the script every 5 seconds.
3. On the same PC as DCS: `python dcs_voice.py --srs 127.0.0.1:5002`
   The script asks for the passwords. To avoid this, set the environment variables `SRS_BLUE_PASSWORD` and `SRS_RED_PASSWORD`.
   Never write passwords into the repository.

Players talk on SRS as usual. Frequency and modulation decide who is called (AWACS, tower, marshal, LSO).
The frequencies come from the MOOSE objects. If two facilities share a channel, there is a warning in `dcs.log`. Stations of the same airbase may share a frequency.

- Only players are heard, not the TTS voices.
- If FLIGHTCONTROL has its own frequencies for ground, approach or departure, the bot listens there, too.
- A call on the wrong frequency is not carried out. The station that was called gives the right one, e.g. "contact Batumi Tower on 261".
  Cancellations ("abort ...") and information such as ATIS work on every frequency of the airbase. The answer comes on the frequency that was used.
- FLIGHTCONTROL does not repeat spoken calls with the TTS voice of the pilot. It still does for calls via the F10 menu.
- In single player, SRS may not know the coalition. In this case, "Coalition Audio Security" must be off in the SRS server.
- Calls with "cleared" are taken as a readback and do not trigger anything.
- Other readbacks to the tower are ignored silently, too, e.g. "taxi to runway ...", "contacting tower ..." or "holding short ...".
  A request in the same call counts: "holding short, ready for departure" requests the takeoff.
- There is no "Say again?" on the LSO frequency.
- `--debug` shows which clients and radios SRS reports and what is transmitted.
- `--threads 4` limits the CPU cores. The priority is lower than that of DCS.

To try it in an empty mission, load `TestAwacs.lua` instead of your own `voice` lines (251.000 MHz AM, blue).

## Running it on a server

**Without Python:** Unpack `VoiceControl-windows.zip` from the [releases](https://github.com/Applevangelist/DCS-VoiceControl/releases). It contains the model `small.en` and needs no internet.
Then continue as below, but with `VoiceControl.exe` instead of `start_server.bat`. The EXE is not signed, Windows shows a warning on the first start.

1. Copy `server.example.ini` to `server.ini` and enter the SRS passwords. They are stored there in plain text, the file stays local.
2. The ports in `server.ini` have to match the mission, before `voice:Start()`:

   ```lua
   voice = VOICECONTROL:New(15310)
   voice.infoport = 15311
   ```

   Both are only used locally (127.0.0.1) and do not have to be opened in the firewall. The defaults are 10310 and 10311.
   They are often taken on servers with several DCS instances.
3. Start `start_server.bat`. If the bot ends, it restarts after 5 to 60 seconds. Stop it with Ctrl+C.
4. The logs are in `logs/`, one file per day. They contain player names and recognised text and are deleted after `log_days` days.

To start it automatically at logon (adjust the path, no spaces, run once):

```
schtasks /create /tn "DCS VoiceControl" /sc onlogon /tr "C:\DCS-VoiceControl\start_server.bat"
```

## Measuring the recognition (without DCS)

`python dcs_voice.py --test AWACS` (also `ATC`, `CARRIER`, or all of them if you leave it out) shows the sentences one after the other.
At the end you get the hit rate, the delay and all errors. The recordings stay local in `recordings/`.

To check the same recordings with another model:
`python dcs_voice.py --replay recordings/<folder> --model medium.en`

"Say again" is harmless, "wrong command" is not: adjust the phrases there first.

## Keys

F13 = AWACS, F14 = ATC, F15 = carrier. Map HOTAS buttons to them or change `PTT_KEYS` at the top of `dcs_voice.py`.
If the keys do not work in DCS, start the script with the same rights as DCS.

## Commands

All phrases are in `PHRASES` in `dcs_voice.py` (English). If the bot is not sure, you get "Say again?".
Commit, unable and abort only work with `PlayerCapAssignment`, the VID calls only with ROE POLICE or VID, as in the F10 menu.

## Troubleshooting

Search for `VOICECONTROL` in `dcs.log`.

## License

Copyright (C) 2026 Applevangelist. GNU General Public License v3, like MOOSE, see `LICENSE`. No warranty.
This project contains no SRS code. The Python packages are installed separately and have their own licenses.
