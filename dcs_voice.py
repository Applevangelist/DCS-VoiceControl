"""Voice control for DCS: push-to-talk -> Whisper (local) -> command -> UDP -> VoiceControl.lua

    pip install faster-whisper sounddevice pynput rapidfuzz numpy

    python dcs_voice.py --player "YourName" --text     type commands, no microphone
    python dcs_voice.py --player "YourName"            microphone and push-to-talk
    python dcs_voice.py --srs 127.0.0.1:5002           listen on SRS, for all players
    python dcs_voice.py --test AWACS                   speak all commands, get a hit rate (no DCS)
    python dcs_voice.py --replay recordings/<folder>   same recordings, e.g. with another --model
"""
import argparse
import csv
import faulthandler
import getpass
import json
import os
import queue
import re
import socket
import statistics
import sys
import threading
import time
import types
import wave
from pathlib import Path

from rapidfuzz import fuzz

# One push-to-talk key per "radio". Map HOTAS buttons to these keys.
# Names as in pynput: f13, ctrl_r, scroll_lock, ... or a single character.
PTT_KEYS = {"f13": "AWACS", "f14": "ATC", "f15": "CARRIER"}

SAMPLE_RATE = 16000
MIN_SCORE = 80      # below this: "say again"
MIN_MARGIN = 4      # best command must beat the second best by this much
STRICT_SCORE = 92   # for commands that are annoying to trigger by mistake
STRICT = {"CHECK_OUT", "ABORT", "EMERGENCY", "ABORT_TAXI", "ABORT_TAKEOFF",
          "ABORT_INBOUND", "ABORT_HOLDING", "ABORT_LANDING", "DROP_CRATES", "DROP_TROOPS"}

# Command names must match VOICECONTROL.Commands in VoiceControl.lua.
PHRASES = {
    "AWACS": {
        "CHECK_IN": ["check in", "checking in"],
        "CHECK_OUT": ["check out", "checking out"],
        "PICTURE": ["picture", "request picture"],
        "BOGEY_DOPE": ["bogey dope", "bogie dope", "bogey dove"],
        "DECLARE": ["declare"],
        "SHOW_TASK": ["show task", "say task", "request tasking"],
        "INFO": ["awacs info", "say info"],
        "COMMIT": ["commit", "committing"],
        "UNABLE": ["unable"],
        "ABORT": ["abort", "aborting"],
        "VID_HOSTILE": ["hostile", "identified hostile"],
        "VID_NEUTRAL": ["neutral", "identified neutral"],
        "VID_FRIENDLY": ["friendly", "identified friendly"],
    },
    "ATC": {
        "RADIO_CHECK": ["radio check"],
        "AIRBASE_INFO": ["airbase info", "airfield information"],
        "ATIS": ["atis", "request atis", "request weather"],
        "TRAFFIC": ["request traffic", "traffic information"],
        "STARTUP": ["request startup", "request engine start"],
        "TAXI": ["request taxi", "ready to taxi"],
        "ABORT_TAXI": ["abort taxi", "cancel taxi"],
        "TAKEOFF": ["request takeoff", "ready for takeoff", "ready for departure"],
        "ABORT_TAKEOFF": ["abort takeoff", "cancel takeoff"],
        "INBOUND": ["inbound", "inbound for landing"],
        "INBOUND_VISUAL": ["inbound visual", "visual approach", "inbound for visual approach"],
        "ABORT_INBOUND": ["abort inbound", "cancel inbound"],
        "VECTOR": ["request vector", "vector to holding"],
        "HOLDING": ["holding", "established holding"],
        "ABORT_HOLDING": ["abort holding", "leaving holding"],
        "DIRECT_APPROACH": ["direct approach", "straight in approach", "request landing", "airfield in sight"],
        "CONFIRM_LANDING": ["confirm landing", "confirm approach", "confirming approach", "on final"],
        "ABORT_LANDING": ["abort landing", "going around"],
        "PARKING": ["request parking", "reserve parking"],
        "CANCEL_PARKING": ["cancel parking"],
        "ARRIVED": ["arrived at parking", "on the blocks"],
    },
    "CARRIER": {
        "MARSHAL": ["request marshal", "marking moms", "marshal inbound"],
        "COMMENCE": ["commencing", "request commence"],
        "REFUELING": ["request refueling", "request tanker"],
        "SPINNING": ["spinning", "request spin"],
        "EMERGENCY": ["emergency landing", "declaring emergency"],
        "LSO_RADIO_CHECK": ["paddles radio check", "lso radio check"],
        "MARSHAL_RADIO_CHECK": ["marshal radio check"],
        "CARRIER_INFO": ["carrier info", "say brc"],
        "WEATHER": ["weather report", "say weather"],
        "STATUS": ["my status", "say status"],
        "GRADES": ["my grades", "say grades"],
    },
}

# Intercom of a helicopter (CTLD and CSAR).
CREW_PHRASES = {
    "LOAD_CRATES": ["load crates", "load the crates", "load all"],
    "DROP_CRATES": ["drop crates", "drop the crates"],
    "DROP_TROOPS": ["drop troops", "drop the troops", "ropes ropes ropes", "rope rope rope"],
    "EXTRACT_TROOPS": ["extract troops", "extract the troops"],
    "BUILD_CRATES": ["build crates", "build the crates"],
    "REPAIR": ["repair crates", "start repair"],
    "CARGO": ["say cargo", "cargo status"],
    "OWN_SMOKE": ["drop smoke", "pop smoke"],
    "BEACON": ["drop beacon", "drop a beacon"],
    "SURVIVORS": ["list survivors", "active rescues"],
    "ON_BOARD": ["who is on board", "passenger status"],
    "SIGNAL_FLARE": ["request flare", "request signal flare"],
    "SIGNAL_SMOKE": ["request smoke", "request signal smoke"],
    "STROBE": ["request strobe", "request infrared strobe"],
}
# The intercom also carries normal talk, so every command needs one of these words before it: crew, chief or crew chief.
# The others are what Whisper sometimes hears instead.
CREW_KEYWORDS = {"crew", "chief", "crews", "cru", "krew", "chiefs"}
# "Unload" is close to "load" and often heard as "on load": make it a different word.
UNLOAD = re.compile(r"\b(unload|offload|(on|un|off) load)\b")
# Only these may stand between keyword and command, so "the chief said we drop troops" does nothing.
CREW_FILLERS = {"please", "now", "ok", "okay", "uh", "um", "lets", "go", "ahead", "and"}

# On SRS the frequency tells who is called. Marshal and LSO are two channels of one carrier.
CHANNEL_PHRASES = {
    "AWACS": PHRASES["AWACS"],
    "ATC": PHRASES["ATC"],
    "MARSHAL": {**{c: p for c, p in PHRASES["CARRIER"].items() if c != "LSO_RADIO_CHECK"},
                "MARSHAL_RADIO_CHECK": ["radio check", "marshal radio check"]},
    "LSO": {"LSO_RADIO_CHECK": ["radio check", "paddles radio check"],
            "STATUS": PHRASES["CARRIER"]["STATUS"],
            "GRADES": PHRASES["CARRIER"]["GRADES"]},
    "CREW": CREW_PHRASES,
}
VOCABULARY = {**PHRASES, **CHANNEL_PHRASES}

# A readback, not a request: "cleared for takeoff" must not request takeoff again.
READBACK = {"cleared"}
# With these words an unknown call gets no "say again".
ACKNOWLEDGE = {"roger", "copy", "copies", "wilco", "thanks", "thank"}
# On ATC frequencies: "holding short" is not "holding". A request in the same call still counts.
HOLD_SHORT = re.compile(r"\bhold(ing)? (short|position)\b")
# Readbacks that contain no request. They get no "say again".
ATC_READBACK = re.compile(
    r"\b(hold(ing)? (short|position)|taxi(ing)? (to|via|runway)|contact(ing)?|switch(ing)?|monitor(ing)?"
    r"|(going|over) to|frequency change|vacat(e|ing)|(down|up)wind|startup approved|qnh|inbound traffic"
    r"|when ready|turn(ing)? to final|clearance cancell?ed)\b")
# "Hold position, we got inbound traffic" is not "inbound", "request takeoff again when ready" is no request yet.
NO_REQUEST = re.compile(r"\b(inbound traffic|request (your )?takeoff (again )?when ready|request takeoff again when|turn(ing)? to final)\b")
CHATTY = {"LSO"}       # never "say again" here: ball calls are no commands
MAX_TOKENS = 80        # enough for 15 seconds of fast speech
MAX_WAIT = 10          # seconds; older calls are dropped if recognition falls behind

# Said before each command in the test, as on the radio.
TEST_PREFIX = {"AWACS": "Darkstar, Enfield one one,",
               "ATC": "Batumi Tower, Enfield one one,",
               "CARRIER": "Mother, Enfield one one,"}


def normalize(text):
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("'", ""))
    text = re.sub(r"\btake off\b", "takeoff", text)
    return re.sub(r"\s+", " ", text).strip()


def find(words, facility):
    """All commands that are similar enough, best first: (rank, score, command, start, end)."""
    hits = []
    for command, phrases in VOCABULARY[facility].items():
        options = []
        for phrase in phrases:
            n = len(phrase.split())
            # Compare with every run of words of the same length (+/- 1).
            for size in {max(1, n - 1), n, n + 1}:
                for i in range(len(words) - size + 1):
                    score = fuzz.ratio(" ".join(words[i:i + size]), phrase)
                    # More words count more: "abort holding" must beat "holding".
                    options.append((score + 10 * n, score, command, i, i + size))
        options = [o for o in options if o[1] >= MIN_SCORE]
        if options:
            hits.append(max(options))
    return sorted(hits, reverse=True)


def parse(text, facility):
    """Return (command, score). The command is None if nothing is certain enough."""
    words = normalize(text).split()
    hits = find(words, facility)
    if not hits:
        return None, 0
    rank, score, command, start, end = hits[0]
    if command in STRICT and score < STRICT_SCORE:
        return None, score
    if len(hits) > 1 and rank - hits[1][0] < MIN_MARGIN:
        return None, score
    # A second command in the remaining words: do not guess which one was meant.
    for rest in (words[:start], words[end:]):
        if any(h[2] != command for h in find(rest, facility)):
            return None, score
    return command, score


class Sender:
    def __init__(self, host, port, player):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.address = (host, port)
        self.player = player

    def handle(self, text, facility):
        command, score = parse(text, facility)
        print(f'[{facility}] "{text}" -> {command or "SAY_AGAIN"} ({score:.0f})', flush=True)
        packet = {"player": self.player, "facility": facility, "cmd": command or "SAY_AGAIN"}
        self.sock.sendto(json.dumps(packet).encode("utf-8"), self.address)


def run_text(sender):
    print("Type e.g.: awacs bogey dope | atc request taxi | carrier request marshal")
    for line in sys.stdin:
        first, _, rest = line.strip().partition(" ")
        if first.upper() in PHRASES and rest:
            sender.handle(rest, first.upper())
        elif first:
            print("Start with awacs, atc or carrier.")


class Recognizer:
    def __init__(self, args):
        import numpy as np
        if getattr(sys, "frozen", False):
            # The EXE has no PyAV (FFmpeg). faster_whisper imports it, but only needs it to read audio files.
            sys.modules.setdefault("av", types.ModuleType("av"))
        from faster_whisper import WhisperModel

        print(f"Loading {args.model} ({args.device}) ...", flush=True)
        self.model = WhisperModel(args.model, device=args.device, cpu_threads=args.threads,
                                  compute_type="int8" if args.device == "cpu" else "float16")
        self.hotwords = {f: ", ".join(p[0] for p in c.values()) for f, c in VOCABULARY.items()}
        self.hotwords["CREW"] = "Crew, Chief, " + self.hotwords["CREW"]
        # The first run is slow. Do it now, not on the first radio call.
        list(self.model.transcribe(np.zeros(SAMPLE_RATE, "float32"), language="en")[0])

    def transcribe(self, audio, facility):
        """Return (text, seconds needed)."""
        start = time.perf_counter()
        segments, _ = self.model.transcribe(audio, language="en", beam_size=5, vad_filter=True,
                                            condition_on_previous_text=False,
                                            # Without these two, noise can keep Whisper busy for 40 seconds.
                                            temperature=0, max_new_tokens=MAX_TOKENS,
                                            hotwords=self.hotwords[facility])
        text = " ".join(s.text.strip() for s in segments)
        return text, time.perf_counter() - start


def save_wav(path, audio):
    import numpy as np
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())


def load_wav(path):
    import numpy as np
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, SAMPLE_RATE):
            raise SystemExit(f"{path}: need mono, 16 bit, {SAMPLE_RATE} Hz")
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").astype("float32") / 32768


def record_until_enter(mic):
    import numpy as np
    import sounddevice as sd
    chunks = []
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=mic,
                        callback=lambda data, *_: chunks.append(data[:, 0].copy())):
        input("     ... recording, Enter = stop ")
    return np.concatenate(chunks) if chunks else np.zeros(0, "float32")


def check_recording(recognizer, audio, facility, command):
    text, seconds = recognizer.transcribe(audio, facility)
    heard, score = parse(text, facility)
    result = "OK" if heard == command else "WRONG" if heard else "SAY_AGAIN"
    print(f'     {result:9} "{text}" -> {heard or "-"} ({score:.0f}), {seconds:.1f} s', flush=True)
    return {"facility": facility, "command": command, "result": result, "heard": heard or "",
            "text": text, "score": round(score), "seconds": round(seconds, 2)}


def report(rows, folder, args):
    if not rows:
        print("Nothing recorded.")
        return
    path = folder / f"result_{Path(args.model).name}_{args.device}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    def count(result, part):
        return sum(row["result"] == result for row in part)

    print(f"\n=== {args.model} on {args.device} ===")
    for facility in PHRASES:
        part = [row for row in rows if row["facility"] == facility]
        if part:
            print(f"{facility:8} {count('OK', part)}/{len(part)} correct, "
                  f"{count('SAY_AGAIN', part)} say again, {count('WRONG', part)} wrong command")
    times = [row["seconds"] for row in rows]
    print(f"Delay    median {statistics.median(times):.1f} s, longest {max(times):.1f} s")
    for row in rows:
        if row["result"] != "OK":
            print(f'  {row["facility"]} {row["command"]}: heard "{row["text"]}" '
                  f'-> {row["heard"] or "say again"}')
    print(f"Saved in {path}")


def run_test(args):
    recognizer = Recognizer(args)
    facilities = list(PHRASES) if args.test == "ALL" else [args.test]
    todo = [(f, c, p[0]) for f in facilities for c, p in PHRASES[f].items()]
    folder = Path("recordings") / time.strftime("%Y%m%d_%H%M%S")
    folder.mkdir(parents=True)
    print("Enter = start, Enter = stop, s = skip, q = finish and show the result")
    rows = []
    try:
        for number, (facility, command, phrase) in enumerate(todo, 1):
            print(f'\n{number}/{len(todo)}  Say: "{TEST_PREFIX[facility]} {phrase}"')
            answer = input("     Enter/s/q: ").strip().lower()
            if answer == "q":
                break
            if answer == "s":
                continue
            audio = record_until_enter(args.mic)
            # The file name holds the expected command, --replay reads it from there.
            save_wav(folder / f"{number:02}-{facility}-{command}.wav", audio)
            rows.append(check_recording(recognizer, audio, facility, command))
    except (KeyboardInterrupt, EOFError):
        print()
    report(rows, folder, args)


def run_replay(args):
    folder = Path(args.replay)
    files = []
    for path in sorted(folder.glob("*.wav")):
        parts = path.stem.split("-")
        if len(parts) == 3 and parts[2] in PHRASES.get(parts[1], {}):
            files.append((path, parts[1], parts[2]))
    if not files:
        raise SystemExit(f"No test recordings in {folder}")
    recognizer = Recognizer(args)
    rows = []
    for path, facility, command in files:
        print(f"\n{path.name}")
        rows.append(check_recording(recognizer, load_wav(path), facility, command))
    report(rows, folder, args)


def lower_priority():
    """Let DCS win when both want the CPU."""
    if os.name != "nt":
        os.nice(5)
        return
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL


def decide_crew(text):
    """Command said on the intercom, or None. Never "say again": most of it is not meant for the bot."""
    words = UNLOAD.sub("drop", normalize(text)).split()
    calls = [i for i, word in enumerate(words) if word in CREW_KEYWORDS]
    if not calls:
        return None
    # Only the last call counts, so a corrected command replaces the first one.
    words = words[calls[-1] + 1:]
    command, _ = parse(" ".join(words), "CREW")
    if command and any(h[2] == command and CREW_FILLERS.issuperset(words[:h[3]]) for h in find(words, "CREW")):
        return command
    return None


def decide(text, kind):
    """Command to send for a radio call, or None to stay silent."""
    if kind == "CREW":
        return decide_crew(text)
    words = set(normalize(text).split())
    if not words or words & READBACK:
        return None
    call = normalize(text)
    readback = kind == "ATC" and ATC_READBACK.search(call)
    if kind == "ATC":
        told_to_wait = HOLD_SHORT.search(call)
        call = NO_REQUEST.sub(" ", HOLD_SHORT.sub(" ", call))
    command, _ = parse(call, kind)
    # "Hold position, one flight inbound" repeats what the tower said about others.
    if kind == "ATC" and command == "INBOUND" and told_to_wait:
        return None
    if command:
        return command
    return None if readback or words & ACKNOWLEDGE or kind in CHATTY else "SAY_AGAIN"


class SrsBridge:
    """SRS voice in, commands for VoiceControl.lua out. The mission tells us channels and players."""

    def __init__(self, args, passwords, recognizer):
        self.args = args
        self.passwords = passwords       # {side: password}
        self.recognizer = recognizer
        self.clients = {side: [] for side in passwords}
        self.players = set()             # object ids and names from the mission
        self.jobs = queue.Queue()
        self.missing = set()
        self.shown = None                # last printed channels and players
        self.ignored = set()             # speakers already reported as unknown
        self.out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.info = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.info.bind(("127.0.0.1", args.info_port))
        except OSError as error:
            raise SystemExit(f"UDP port {args.info_port} is not available, choose another one: "
                             f"{error}") from None

    def on_mission(self, message):
        self.players = set(message.get("players") or [])
        channels = [{"id": c["id"], "kind": c["kind"], "side": c["side"],
                     "freq": round(c["freq"] * 1e6), "mod": c["mod"], "unit": c.get("unit", 0)}
                    for c in message.get("channels") or [] if c["kind"] in CHANNEL_PHRASES]
        names = sorted(p for p in self.players if isinstance(p, str))
        shown = ([(c["id"], c["freq"], c["mod"]) for c in channels], names)
        if shown != self.shown:
            self.shown = shown
            text = ", ".join(f"{i} intercom" if m == 2 else f"{i} {f / 1e6:.3f} {'FM' if m == 1 else 'AM'}"
                             for i, f, m in shown[0])
            print(f"Mission: channels {text or 'none'} | players {', '.join(names) or 'none'}",
                  flush=True)
        for side in {c["side"] for c in channels} - {0} - set(self.passwords) - self.missing:
            self.missing.add(side)
            print(f"No password for {'RED' if side == 1 else 'BLUE'}, its channels are not heard.")
        for side, clients in self.clients.items():
            mine = [c for c in channels if c["side"] in (0, side)]
            parts = [mine[i:i + 11] for i in range(0, len(mine), 11)]
            while len(clients) < len(parts):
                from srs_client import SRSClient
                host, port = self.args.srs
                client = SRSClient(host, port, side, self.passwords[side], self.on_call,
                                   debug=getattr(self.args, "debug", False))
                clients.append(client)
                client.set_channels(parts[len(clients) - 1])
                client.start()
            for i, client in enumerate(clients):
                part = parts[i] if i < len(parts) else []
                if part != client.channels:
                    client.set_channels(part)

    def listen_mission(self):
        while True:
            try:
                message = json.loads(self.info.recv(65535))
                if message.get("type") == "channels":
                    self.on_mission(message)
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                print(f"Bad message from the mission: {error!r}")
            except ConnectionResetError:
                continue

    def on_call(self, client, channel, speaker, frames):
        # Only players. This also keeps the bot from hearing the TTS answers of AWACS and tower.
        known = speaker["unit_id"] in self.players
        if speaker["side"] == 0:
            # SRS does not know the side: rely on the unit, and let one connection answer.
            if channel["side"] == 0 and client.side != max(self.clients):
                return
        else:
            known = known or speaker["name"] in self.players
        if known:
            print(f'[{channel["id"]}] {speaker["name"]}: call received', flush=True)
            self.jobs.put((time.monotonic(), channel, speaker, frames))
        elif speaker["name"] not in self.ignored:
            self.ignored.add(speaker["name"])
            print(f'[{channel["id"]}] {speaker["name"]} is not a player in the mission, ignored '
                  f'(unit {speaker["unit_id"]})',
                  flush=True)

    def work(self, job):
        from srs_client import FRAME_SECONDS, MAX_SECONDS, decode_opus
        received, channel, speaker, frames = job
        if time.monotonic() - received > MAX_WAIT:
            print(f'{speaker["name"]}: call dropped, recognition is too slow')
            return
        audio = decode_opus(frames)
        if len(audio) < 0.4 * SAMPLE_RATE:
            print(f'[{channel["id"]}] {speaker["name"]}: call too short', flush=True)
            return
        if channel["kind"] == "CREW" and len(frames) >= MAX_SECONDS / FRAME_SECONDS:
            print(f'[{channel["id"]}] {speaker["name"]}: open microphone, ignored', flush=True)
            return
        text, seconds = self.recognizer.transcribe(audio, channel["kind"])
        command = decide(text, channel["kind"])
        print(f'[{channel["id"]}] {speaker["name"]}: "{text}" -> {command or "-"} '
              f"({seconds:.1f} s)", flush=True)
        if command:
            packet = {"unitid": speaker["unit_id"], "player": speaker["name"],
                      "channel": channel["id"], "cmd": command}
            self.out.sendto(json.dumps(packet).encode("utf-8"), (self.args.host, self.args.port))

    def run(self):
        threading.Thread(target=self.listen_mission, daemon=True).start()
        print(f"Mission ports: commands {self.args.port}, channels {self.args.info_port}", flush=True)
        print("Waiting for the mission ... Ctrl+C ends.", flush=True)
        while True:
            try:
                job = self.jobs.get(timeout=0.5)  # timeout keeps Ctrl+C working
            except queue.Empty:
                continue
            try:
                self.work(job)
            except Exception as error:  # one bad call must not end the bot
                print(f"Error in a call: {error!r}", flush=True)


def run_srs(args):
    passwords = {side: os.environ[name] for side, name in
                 ((2, "SRS_BLUE_PASSWORD"), (1, "SRS_RED_PASSWORD")) if os.environ.get(name)}
    if not passwords:
        for side, name in ((2, "BLUE"), (1, "RED")):
            password = getpass.getpass(f"SRS External AWACS password {name} (Enter = none): ")
            if password:
                passwords[side] = password
    if not passwords:
        raise SystemExit("No password, nothing to do.")
    lower_priority()
    SrsBridge(args, passwords, Recognizer(args)).run()


def server_address(text):
    host, _, port = text.rpartition(":")
    try:
        return (host, int(port)) if host else (text, 5002)
    except ValueError:
        raise argparse.ArgumentTypeError("use host:port") from None


def run_voice(sender, args):
    import numpy as np
    import sounddevice as sd
    from pynput import keyboard

    recognizer = Recognizer(args)
    jobs = queue.Queue()
    state = {"facility": None, "key": None, "chunks": []}

    def on_audio(data, frames, time_info, status):
        if state["facility"]:
            state["chunks"].append(data[:, 0].copy())

    def key_name(key):
        return getattr(key, "name", None) or (getattr(key, "char", None) or "").lower()

    def on_press(key):
        name = key_name(key)
        if state["facility"] is None and name in PTT_KEYS:
            state.update(chunks=[], key=name, facility=PTT_KEYS[name])

    def on_release(key):
        if state["facility"] and key_name(key) == state["key"]:
            facility, chunks = state["facility"], state["chunks"]
            state.update(facility=None, key=None, chunks=[])
            jobs.put((facility, chunks))

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                        device=args.mic, callback=on_audio), \
            keyboard.Listener(on_press=on_press, on_release=on_release):
        print("Ready: " + ", ".join(f"{k} = {f}" for k, f in PTT_KEYS.items()) + ". Ctrl+C ends.")
        while True:
            try:
                facility, chunks = jobs.get(timeout=0.5)  # timeout keeps Ctrl+C working
            except queue.Empty:
                continue
            audio = np.concatenate(chunks) if chunks else np.zeros(0, "float32")
            if len(audio) < 0.3 * SAMPLE_RATE:
                continue
            text, _ = recognizer.transcribe(audio, facility)
            if text:
                sender.handle(text, facility)
            else:
                print(f"[{facility}] no speech heard")


def main():
    ap = argparse.ArgumentParser(description="Voice control for DCS")
    ap.add_argument("--player", help="your player name exactly as in DCS")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=10310)
    ap.add_argument("--text", action="store_true", help="type instead of speaking")
    ap.add_argument("--model", default="small.en", help="tiny.en, base.en, small.en, ...")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--mic", type=int, help="microphone number, see: python -m sounddevice")
    ap.add_argument("--test", nargs="?", const="ALL", type=str.upper,
                    choices=["ALL", *PHRASES], help="measure the hit rate with your voice")
    ap.add_argument("--replay", metavar="FOLDER", help="check the recordings of a test again")
    ap.add_argument("--srs", metavar="HOST:PORT", type=server_address,
                    help="listen on this SRS server instead of the microphone")
    ap.add_argument("--debug", action="store_true", help="show what SRS reports (with --srs)")
    ap.add_argument("--info-port", type=int,
                    help="port on which the mission reports its channels (default: --port plus one)")
    ap.add_argument("--threads", type=int, default=4, help="CPU cores for the recognition")
    args = ap.parse_args()
    if args.info_port is None:
        args.info_port = args.port + 1  # as in VOICECONTROL:New()
    if args.srs:
        try:
            return run_srs(args)
        except KeyboardInterrupt:
            print("Ended with Ctrl+C.")
            return None
    if args.test:
        return run_test(args)
    if args.replay:
        return run_replay(args)
    if not args.player:
        ap.error("--player is needed")
    sender = Sender(args.host, args.port, args.player)
    try:
        run_text(sender) if args.text else run_voice(sender, args)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    faulthandler.enable()  # a crash inside a library prints where it happened
    main()
