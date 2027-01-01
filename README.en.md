# DCS voice control, prototype 0.6

[Deutsch](README.md) | English

[![Video: voice control for DCS with MOOSE](https://img.youtube.com/vi/GCiO07MjWJc/hqdefault.jpg)](https://youtu.be/GCiO07MjWJc)

[Watch the video on YouTube](https://youtu.be/GCiO07MjWJc)

SRS or microphone -> Whisper (local) -> command -> UDP -> MOOSE

## Which option?

The bot comes as a ready-made `VoiceControl.exe` and as a Python script. The recognition and the commands are the same.

| | A: `VoiceControl.exe` | B: Python |
|---|---|---|
| Good for | servers and your own missions with SRS | the same, plus a microphone without SRS, testing, your own phrases |
| Needs | Windows, nothing else | Python 3.12 or newer and some packages |
| Size | about 670 MB unpacked, includes the model | small, downloads the packages and the model the first time |
| Settings | `server.ini` | `server.ini` or command line |

If you just want to talk on the radio, use the EXE. With both options, the bot runs on the same PC as DCS or the DCS server.

## Prepare the mission and SRS (for both options)

1. `require` and `package` must be enabled in `DCS World\Scripts\MissionScripting.lua` (as for MOOSE `SOCKET`). Check this after every DCS update.
2. The class `VOICECONTROL` is part of MOOSE after version 2.10.0 (`Sound/VoiceControl.lua`). Only for older versions, load the file `VoiceControl.lua` from here after `Moose.lua`. Then in your own script:

   ```lua
   voice = VOICECONTROL:New()
   voice:AddAwacs(myawacs)
   voice:AddFlightControl(myatc)
   voice:AddAirboss(myairboss)
   voice:AddCtld(myctld)   -- VOICECONTROL 0.4.0 and later
   voice:AddCsar(mycsar)   -- VOICECONTROL 0.4.0 and later
   voice:Start()
   ```

   Only use the lines for objects that exist in your mission.
3. Switch on the External AWACS Mode in the SRS server and set passwords for blue and red.

## Option A: VoiceControl.exe

1. Download `VoiceControl-windows.zip` from the [releases](https://github.com/Applevangelist/DCS-VoiceControl/releases) and unpack the whole folder, e.g. to `C:\DCS-VoiceControl`.
   The EXE needs the folders `_internal` and `models` next to it.
2. Copy `server.example.ini` to `server.ini` and fill it in, see [server.ini](#serverini).
3. Start `VoiceControl.exe`. It is not signed, so Windows shows a warning on the first start: "More info", then "Run anyway".

It needs no internet as long as `server.ini` has the model `small.en`. For a new version, replace the folder and keep your `server.ini`.

## Option B: Python

1. Download this repository ("Code", then "Download ZIP") or clone it with Git.
2. Install the packages. In the command prompt (cmd) in the project folder, once:

   ```
   py -m venv .venv
   .venv\Scripts\activate
   pip install faster-whisper rapidfuzz numpy sounddevice pynput
   ```

   You only need `sounddevice` and `pynput` to speak into the microphone directly, without SRS.
3. Start the bot, either with `server.ini` or by hand:
   - **With `server.ini`** (like the EXE, for permanent use): copy `server.example.ini` to `server.ini`, fill it in, see [server.ini](#serverini), and start `start_server.bat`.
     It uses the environment `.venv` by itself if there is one, otherwise the normal Python.
   - **By hand:** `python dcs_voice.py --srs 127.0.0.1:5002`. The script asks for the passwords.
     To avoid this, set the environment variables `SRS_BLUE_PASSWORD` and `SRS_RED_PASSWORD`. Never write passwords into the repository.

The first start downloads the Whisper model.
All `python` commands in this manual need the activated environment. In a new window, run `.venv\Scripts\activate` again first.

### Testing without SRS

1. Without a microphone: `python dcs_voice.py --player "Name" --text`, then type e.g. `awacs bogey dope`.
2. With a microphone: `python dcs_voice.py --player "Name"`, see [Keys](#keys).

The name must be exactly the player name in DCS.

## Demo mission

[VoiceControl-Demo.miz](https://github.com/Applevangelist/DCS-VoiceControl/raw/main/demo/VoiceControl-Demo.miz) is a ready-made mission to try it out (Caucasus, Batumi). MOOSE and the script are included, it needs no mods.

1. Prepare the mission and SRS as described [above](#prepare-the-mission-and-srs-for-both-options), step 2 is not needed. The speech output of MOOSE on SRS (`MSRS`) must be set up on this PC.
2. Start the bot (option A or B) and host the mission in multiplayer, all slots are client slots.
3. Get in (F-5E, F-14B, F-16C, F-4E or F/A-18C), tune the frequency in SRS and talk:

| Station | Frequency (AM) | For example |
|---|---|---|
| Batumi Tower | 261 | "request startup", "request taxi", "ready for departure" |
| GCI "Magic" | 255 | "checking in", "picture", "bogey dope" |
| Marshal | 305 | "marking moms", "commencing" |
| LSO | 264 | "radio check" |

## server.ini

Used by `VoiceControl.exe` and `start_server.bat`.

- **Address and passwords:** `srs` is the address of the SRS server. `blue_password` and `red_password` are the passwords of the External AWACS Mode, one side can be left empty.
  They are stored there in plain text, the file stays local.
- **Ports:** 10310 and 10311 are the defaults and match the mission. If they are taken, e.g. with several DCS instances,
  only change `port`, e.g. to 15310, and use the same one in the mission: `voice = VOICECONTROL:New(15310)`.
  The second port is always the next one, here 15311.
  With VOICECONTROL before 0.4.1, also set `voice.infoport = 15311` in the mission, before `voice:Start()`.

  Both are only used locally (127.0.0.1) and do not have to be opened in the firewall.
- **Model and cores:** `model` is the Whisper model, others than `small.en` are downloaded on the first start. `threads` limits the CPU cores. The priority is lower than that of DCS.

If the bot ends, it restarts after 5 to 60 seconds. Stop it with Ctrl+C.
The logs are in `logs/`, one file per day. They contain player names and recognised text and are deleted after `log_days` days.

To start it automatically at logon (adjust the path, no spaces, run once), for the EXE:

```
schtasks /create /tn "DCS VoiceControl" /sc onlogon /tr "C:\DCS-VoiceControl\VoiceControl.exe"
```

For Python, enter `start_server.bat` instead of `VoiceControl.exe`.

## On the radio

It does not matter whether the mission or the bot starts first. The mission reports channels and players to the bot every 5 seconds.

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

To try it in an empty mission, load `TestAwacs.lua` instead of your own `voice` lines (251.000 MHz AM, blue).

### Intercom: CTLD and CSAR

Troops, crates and rescue use the SRS intercom, you need no frequency. The bot (newer than `exe-5`) listens there to everyone who has the F10 menu of CTLD or CSAR.

- Assign a key to **Intercom PTT** in the SRS client. It always uses the intercom, no matter which radio is selected.
- Say "crew" or "chief" before every command, e.g. "Chief, drop troops". Everything else is ignored, and there is no "Say again?" here.
- Keep the hover for 2 to 3 seconds after the call: CTLD checks your position when the call has been recognised.
- Better switch off the hot microphone. If SRS sends for 15 seconds without a pause, the call is ignored. In the Gazelle: DCS options, special, SA342.
- The Ka-50 has no intercom in SRS.

## Measuring the recognition (Python only, without DCS)

`python dcs_voice.py --test AWACS` (also `ATC`, `CARRIER`, or all of them if you leave it out) shows the sentences one after the other.
At the end you get the hit rate, the delay and all errors. The recordings stay local in `recordings/`.

To check the same recordings with another model:
`python dcs_voice.py --replay recordings/<folder> --model medium.en`

"Say again" is harmless, "wrong command" is not: adjust the phrases there first.

## Keys

Only for option B with a microphone and without SRS. With SRS, use your normal SRS push-to-talk keys.

F13 = AWACS, F14 = ATC, F15 = carrier. Map HOTAS buttons to them or change `PTT_KEYS` at the top of `dcs_voice.py`.
If the keys do not work in DCS, start the script with the same rights as DCS.

## Commands

Examples of all commands: [COMMANDS.en.md](COMMANDS.en.md).

The phrases are in `PHRASES` in [dcs_voice.py](dcs_voice.py) (English). You can only change them with option B. If the bot is not sure, you get "Say again?".
Commit, unable and abort only work with `PlayerCapAssignment`, the VID calls only with ROE POLICE or VID, as in the F10 menu.

## Troubleshooting

- Search for `VOICECONTROL` in `dcs.log`.
- The bot stays at `Waiting for the mission ...`: the mission is not running, or the ports in `server.ini` and in the mission are different.
- To see which clients and radios SRS reports and what is transmitted (stop the running bot first, asks for the passwords):
  - EXE, in the command prompt in its folder: `VoiceControl.exe --bot --srs 127.0.0.1:5002 --model models\small.en --debug`
  - Python: `python dcs_voice.py --srs 127.0.0.1:5002 --debug`
  - With other ports, add `--port 15310`
- `signed in as BLUE`, then `no UDP answer` again and again: port and password are correct, but the answers of SRS on UDP do not arrive.
  - Most common cause: `SERVER_IP` in `server.cfg` of the SRS server is set to a fixed address. SRS still accepts TCP everywhere, but UDP only there.
    Close the SRS server, set `SERVER_IP` to `0.0.0.0` and start it again. The clients still connect to the same address as before.
  - If SRS runs on the same PC, use `srs = 127.0.0.1:5002` (with your port) in `server.ini`, not the public IP or a domain name.
  - If you do not hear anything else on SRS either, another program may be using the UDP port: `netstat -ano -p udp | findstr :5002`
  - Else allow the SRS port in the firewall for UDP as well, not only for TCP, and try without VPN.
- The bot understands everything, but there is no spoken answer: The speech output of MOOSE needs the same SRS port, `Port` in `Moose_MSRS.lua`.
  `DCS-SR-ExternalAudio.exe` always sends to `127.0.0.1`, so `SERVER_IP` has to be `0.0.0.0` for this as well.
- Python, `ModuleNotFoundError: No module named ...`: The packages are missing in the Python that is used, usually in an empty `.venv`. Run step 2 of option B.

## License

Copyright (C) 2026 Applevangelist. GNU General Public License v3, like MOOSE, see `LICENSE`. No warranty.
This project contains no SRS code. The Python packages have their own licenses and are installed separately.
Only `VoiceControl.exe` includes them, together with Whisper, Opus and other software. Licenses and source code: [licenses/THIRD-PARTY.md](licenses/THIRD-PARTY.md).

The EXE contains some Intel and Microsoft libraries whose source code is not open. This permission is added to the GPL, so that everybody
may still pass it on:

> Additional permission under GNU GPL version 3 section 7
>
> If you modify this Program, or any covered work, by linking or combining it with the Intel oneAPI Math Kernel Library (oneMKL),
> the Intel OpenMP Runtime Library or the Microsoft Visual C++ and Universal C Runtime (or a modified version of those libraries),
> containing parts covered by the license terms of those libraries, the licensors of this Program grant you additional permission
> to convey the resulting work. The Corresponding Source for a non-source form of such a combination does not need to include
> the source code of those libraries.

The GPL applies unchanged to everything else. If you modify the program, you may leave out this permission in your version.
