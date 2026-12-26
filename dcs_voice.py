"""Voice control for DCS: push-to-talk -> Whisper (local) -> command -> UDP -> VoiceControl.lua

    pip install faster-whisper sounddevice pynput rapidfuzz numpy

    python dcs_voice.py --player "YourName" --text     type commands, no microphone
    python dcs_voice.py --player "YourName"            microphone and push-to-talk
"""
import argparse
import json
import queue
import re
import socket
import sys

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


def run_voice(sender, args):
    import numpy as np
    import sounddevice as sd
    from faster_whisper import WhisperModel
    from pynput import keyboard

    print(f"Loading {args.model} ...")
    model = WhisperModel(args.model, device=args.device,
                         compute_type="int8" if args.device == "cpu" else "float16")
    hotwords = {f: ", ".join(p[0] for p in c.values()) for f, c in PHRASES.items()}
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
            segments, _ = model.transcribe(audio, language="en", beam_size=5, vad_filter=True,
                                           condition_on_previous_text=False,
                                           hotwords=hotwords[facility])
            text = " ".join(s.text.strip() for s in segments)
            if text:
                sender.handle(text, facility)
            else:
                print(f"[{facility}] no speech heard")


def main():
    ap = argparse.ArgumentParser(description="Voice control for DCS")
    ap.add_argument("--player", required=True, help="your player name exactly as in DCS")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=10310)
    ap.add_argument("--text", action="store_true", help="type instead of speaking")
    ap.add_argument("--model", default="small.en", help="tiny.en, base.en, small.en, ...")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--mic", type=int, help="microphone number, see: python -m sounddevice")
    args = ap.parse_args()
    sender = Sender(args.host, args.port, args.player)
    try:
        run_text(sender) if args.text else run_voice(sender, args)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
