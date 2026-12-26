"""Voice control for DCS: push-to-talk -> Whisper (local) -> command -> UDP -> VoiceControl.lua

    pip install faster-whisper sounddevice pynput rapidfuzz numpy

    python dcs_voice.py --player "YourName" --text     type commands, no microphone
    python dcs_voice.py --player "YourName"            microphone and push-to-talk
    python dcs_voice.py --test AWACS                   speak all commands, get a hit rate (no DCS)
    python dcs_voice.py --replay recordings/<folder>   same recordings, e.g. with another --model
"""
import argparse
import csv
import json
import queue
import re
import socket
import statistics
import sys
import time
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
          "ABORT_INBOUND", "ABORT_HOLDING", "ABORT_LANDING"}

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
        "TAXI": ["request taxi", "ready to taxi"],
        "ABORT_TAXI": ["abort taxi", "cancel taxi"],
        "TAKEOFF": ["request takeoff", "ready for takeoff", "ready for departure"],
        "ABORT_TAKEOFF": ["abort takeoff", "cancel takeoff"],
        "INBOUND": ["inbound", "inbound for landing", "request landing"],
        "ABORT_INBOUND": ["abort inbound", "cancel inbound"],
        "VECTOR": ["request vector", "vector to holding"],
        "HOLDING": ["holding", "established holding"],
        "ABORT_HOLDING": ["abort holding", "leaving holding"],
        "DIRECT_APPROACH": ["direct approach", "straight in approach"],
        "CONFIRM_LANDING": ["confirm landing", "on final"],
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
    for command, phrases in PHRASES[facility].items():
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
        from faster_whisper import WhisperModel

        print(f"Loading {args.model} ({args.device}) ...", flush=True)
        self.model = WhisperModel(args.model, device=args.device,
                                  compute_type="int8" if args.device == "cpu" else "float16")
        self.hotwords = {f: ", ".join(p[0] for p in c.values()) for f, c in PHRASES.items()}
        # The first run is slow. Do it now, not on the first radio call.
        list(self.model.transcribe(np.zeros(SAMPLE_RATE, "float32"), language="en")[0])

    def transcribe(self, audio, facility):
        """Return (text, seconds needed)."""
        start = time.perf_counter()
        segments, _ = self.model.transcribe(audio, language="en", beam_size=5, vad_filter=True,
                                            condition_on_previous_text=False,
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
    args = ap.parse_args()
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
    main()
