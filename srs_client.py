"""Minimal listen-only client for DCS-SimpleRadioStandalone (SRS).

Written from PROTOCOL.md in the SRS repository. Contains no SRS code.
"""
import ctypes
import json
import secrets
import socket
import string
import struct
import threading
import time
from pathlib import Path

AM, FM, INTERCOM, DISABLED = 0, 1, 2, 3
MSG_UPDATE, MSG_PING, MSG_SYNC, MSG_RADIO_UPDATE = 0, 1, 2, 3
MSG_CLIENT_DISCONNECT, MSG_VERSION_MISMATCH, MSG_EAM_PASSWORD = 5, 6, 7

VERSION = "2.1.0.2"
RADIOS = 11            # the server expects exactly this many
GUID_LENGTH = 22
TRAILER = 57           # unit id 4, packet number 8, hops 1, two GUIDs
PING_SECONDS = 10
DEAD_SECONDS = 42      # without any UDP from the server
GAP_SECONDS = 0.4      # silence that ends a transmission
MAX_SECONDS = 15       # longer calls are cut
FRAME_SECONDS = 0.04


SIDES = {0: "SPECTATOR", 1: "RED", 2: "BLUE"}
MODULATIONS = {0: "AM", 1: "FM", 2: "INTERCOM", 4: "HAVEQUICK", 5: "SATCOM", 6: "MIDS", 7: "SINCGARS"}


def radio_text(freq, mod, encryption=0):
    return f"{freq / 1e6:.3f} {MODULATIONS.get(mod, mod)}" + (f" ENCRYPTED {encryption}" if encryption else "")


class NoUdpAnswer(OSError):
    """TCP works, but the server does not answer our pings on UDP."""


def udp_hint(address):
    """What to check if UDP does not work. address is (IP of the server, port)."""
    # The server accepts TCP on all addresses, but UDP only on SERVER_IP.
    host, port = address
    if host.startswith("127.") or host == "::1":
        return (f"SRS: signed in, but nothing comes back on UDP. Set SERVER_IP to 0.0.0.0 in server.cfg "
                f"of the SRS server and restart it. If it is 0.0.0.0 already, check if another "
                f"program uses UDP port {port}, or if an antivirus program blocks UDP.")
    return (f"SRS: signed in, but nothing comes back on UDP from {host}. If SRS runs on this PC, "
            f"use srs = 127.0.0.1:{port} and SERVER_IP 0.0.0.0 in server.cfg of the SRS server. Else allow port {port} for UDP in the firewall, not "
            f"only for TCP, and try without VPN.")


def new_guid():
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(GUID_LENGTH))


def parse_voice(data):
    """Return a dict, or None if this is not a valid voice packet."""
    if len(data) < 73:
        return None
    _, audio_length, freq_length = struct.unpack_from("<HHH", data)
    if freq_length < 10 or freq_length % 10 or len(data) != 6 + audio_length + freq_length + TRAILER:
        return None
    pos = 6 + audio_length
    radios = [struct.unpack_from("<dBB", data, p) for p in range(pos, pos + freq_length, 10)]
    unit_id, number, hops = struct.unpack_from("<IQB", data, pos + freq_length)
    origin = data[-2 * GUID_LENGTH:-GUID_LENGTH].decode("ascii", "replace")
    return {"audio": data[6:pos], "radios": radios, "unit_id": unit_id,
            "number": number, "hops": hops, "origin": origin}


OPUS_DLL = Path(__file__).with_name("opus.dll")   # only in the EXE, which has no PyAV


def decode_opus(frames):
    """Decode raw Opus packets to 16 kHz mono float32."""
    return decode_libopus(frames, OPUS_DLL) if OPUS_DLL.exists() else decode_pyav(frames)


def decode_libopus(frames, dll):
    """Uses the Opus library directly."""
    import numpy as np
    opus = ctypes.CDLL(str(Path(dll).resolve()))
    opus.opus_decoder_create.restype = ctypes.c_void_p
    opus.opus_decoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    opus.opus_decoder_destroy.restype = None
    opus.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
    opus.opus_decode_float.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32,
                                       ctypes.POINTER(ctypes.c_float), ctypes.c_int, ctypes.c_int]
    error = ctypes.c_int()
    decoder = opus.opus_decoder_create(16000, 1, ctypes.byref(error))
    if error.value or not decoder:
        raise RuntimeError(f"Opus error {error.value}")
    out = []
    size = 1920  # 120 ms, the longest packet possible
    buffer = (ctypes.c_float * size)()
    try:
        for frame in frames:
            # An empty packet means "lost" to Opus, it would make up sound for it.
            count = opus.opus_decode_float(decoder, frame, len(frame), buffer, size, 0) if frame else 0
            if count > 0:  # negative: one broken frame must not lose the whole call
                out.append(np.ctypeslib.as_array(buffer)[:count].copy())
    finally:
        opus.opus_decoder_destroy(decoder)
    return np.concatenate(out) if out else np.zeros(0, "float32")


def decode_pyav(frames):
    """Uses PyAV (comes with faster-whisper)."""
    import av
    import numpy as np
    codec = av.CodecContext.create("opus", "r")
    codec.sample_rate = 48000
    codec.layout = "mono"
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    out = []
    for frame in frames:
        try:
            decoded = codec.decode(av.Packet(frame))
        except av.FFmpegError:
            continue  # one broken frame must not lose the whole call
        for part in decoded:
            out += [r.to_ndarray()[0] for r in resampler.resample(part)]
    out += [r.to_ndarray()[0] for r in resampler.resample(None)] if out else []
    return np.concatenate(out).astype("float32") if out else np.zeros(0, "float32")


class SRSClient:
    """One connection for one coalition and up to 11 channels.

    channels: list of dicts with id, freq (Hz), mod. The intercom of an aircraft has mod INTERCOM and unit (its unit id in SRS).
    on_call(client, channel, speaker, frames) runs in the receiver thread. speaker has name, side, unit_id.
    """

    def __init__(self, host, port, side, password, on_call, name="VOICECONTROL", debug=False):
        self.address = (host, port)
        self.side = side
        self.password = password
        self.on_call = on_call
        self.name = name
        self.debug = debug
        self.noted = {}        # debug lines already printed
        self.guid = new_guid()
        self.channels = []
        self.peers = {}        # GUID -> {name, side, unit_id}
        self.calls = {}        # (GUID, channel id) -> call in progress
        self.tcp = self.udp = None
        self.last_udp = 0
        self.hinted = False
        self.stopped = threading.Event()
        self.send_lock = threading.Lock()

    # --- control connection -------------------------------------------------
    def _info(self):
        def radio(freq=1.0, mod=DISABLED, unit=0):
            return {"freq": float(freq), "modulation": mod, "enc": False, "encKey": 0,
                    "secFreq": 1.0, "retransmit": False, "IntercomUnitId": unit}
        radios = [radio(c["freq"], c["mod"], c.get("unit", 0)) for c in self.channels[:RADIOS]]
        radios += [radio() for _ in range(RADIOS - len(radios))]
        return {"ClientGuid": self.guid, "Name": self.name, "Seat": 0, "Coalition": self.side,
                "AllowRecord": False, "LatLngPosition": {"lat": 0.0, "lng": 0.0, "alt": 0.0},
                "RadioInfo": {"radios": radios, "unit": "External AWACS", "unitId": 100000002,
                              "ambient": {"vol": 1.0, "abType": ""},
                              "iff": {"control": 2, "status": 0, "mode1": -1, "mode2": -1,
                                      "mode3": -1, "mode4": False, "mic": -1}}}

    def _send(self, kind, **extra):
        line = json.dumps({"Version": VERSION, "MsgType": kind, "Client": self._info(), **extra})
        with self.send_lock:
            self.tcp.sendall(line.encode("utf-8") + b"\n")

    def set_channels(self, channels):
        if channels == self.channels:
            return
        self.channels = channels
        if self.tcp:
            try:
                self._send(MSG_RADIO_UPDATE)
            except OSError:
                pass  # the reader notices the lost connection and reconnects

    def _note(self, key, text):
        """Print a debug line, but only when it changed."""
        if self.debug and self.noted.get(key) != text:
            self.noted[key] = text
            print(f"DEBUG {SIDES[self.side]}: {text}", flush=True)

    def _remember(self, info):
        guid = info.get("ClientGuid")
        if not guid or guid == self.guid:
            return
        peer = self.peers.setdefault(guid, {"name": "", "side": 0, "unit_id": 0})
        peer["name"] = info.get("Name") or peer["name"]
        peer["side"] = info.get("Coalition", 0)
        radio = info.get("RadioInfo")  # missing in partial updates
        if radio:
            peer["unit_id"] = radio.get("unitId", 0)
            peer["radios"] = ", ".join(
                radio_text(x["freq"], x["modulation"], x.get("encKey") if x.get("enc") else 0)
                for x in radio.get("radios") or [] if x and x.get("modulation") != DISABLED)
        self._note(guid, f'SRS client "{peer["name"]}" {SIDES.get(peer["side"], peer["side"])}, '
                         f'unit {peer["unit_id"]}, radios: {peer.get("radios") or "none"}')

    def _on_message(self, message):
        kind = message.get("MsgType")
        client = message.get("Client") or {}
        if kind == MSG_SYNC:
            for info in message.get("Clients") or []:
                self._remember(info)
        elif kind in (MSG_UPDATE, MSG_RADIO_UPDATE):
            self._remember(client)
        elif kind == MSG_CLIENT_DISCONNECT:
            self.peers.pop(client.get("ClientGuid"), None)
        elif kind == MSG_VERSION_MISMATCH:
            print("SRS: the server refuses our protocol version", flush=True)
        elif kind == MSG_EAM_PASSWORD:
            side = "BLUE" if self.side == 2 else "RED"
            if client.get("Coalition") == self.side:
                print(f"SRS: signed in as {side}", flush=True)
                self._send(MSG_RADIO_UPDATE)
            else:
                print(f"SRS: {side} refused. Wrong password, or External AWACS Mode is off.",
                      flush=True)

    def _read_tcp(self, tcp):
        try:
            with tcp.makefile("rb") as lines:
                for line in lines:
                    try:
                        self._on_message(json.loads(line))
                    except (ValueError, AttributeError, TypeError):
                        continue
        except OSError:
            pass

    # --- voice --------------------------------------------------------------
    def _channel_for(self, packet):
        for freq, mod, encryption in packet["radios"]:
            for channel in self.channels:
                if mod == INTERCOM:  # has no frequency, the aircraft counts
                    if channel["mod"] == INTERCOM and channel["unit"] == packet["unit_id"]:
                        return channel
                elif abs(channel["freq"] - freq) < 500 and channel["mod"] == mod and not encryption:
                    return channel
        return None

    def _on_voice(self, data, now):
        packet = parse_voice(data)
        if not packet or not packet["audio"]:
            self._note("bad", f"unreadable voice packet, {len(data)} bytes: {data[:6].hex()}")
            return
        peer = self.peers.get(packet["origin"])
        if self.debug:
            who = f'"{peer["name"]}" {SIDES.get(peer["side"])}' if peer else "unknown client"
            self._note("voice" + packet["origin"], f"voice from {who} on "
                       + ", ".join(radio_text(*x) for x in packet["radios"]))
        # Side 0: in single player SRS may not know the side. The caller checks the unit then.
        if not peer or peer["side"] not in (self.side, 0):
            return
        channel = self._channel_for(packet)
        if not channel:
            return
        call = self.calls.setdefault((packet["origin"], channel["id"]),
                                     {"channel": channel, "peer": peer, "frames": {}, "last": now})
        call["last"] = now
        # By number: sorts late packets and drops copies that came over a relay.
        if len(call["frames"]) < MAX_SECONDS / FRAME_SECONDS:
            call["frames"].setdefault(packet["number"], packet["audio"])

    def _finish_calls(self, now):
        for key in [k for k, c in self.calls.items() if now - c["last"] > GAP_SECONDS]:
            call = self.calls.pop(key)
            frames = [call["frames"][n] for n in sorted(call["frames"])]
            self.on_call(self, call["channel"], dict(call["peer"]), frames)

    # --- life cycle ---------------------------------------------------------
    def _session(self):
        self.peers.clear()
        self.calls.clear()
        reader = None
        try:
            self.tcp = socket.create_connection(self.address, timeout=10)
            self.tcp.settimeout(None)
            self.udp = socket.socket(self.tcp.family, socket.SOCK_DGRAM)
            self.server = self.tcp.getpeername()[:2]
            self.udp.connect(self.tcp.getpeername())
            self.udp.settimeout(0.1)
            reader = threading.Thread(target=self._read_tcp, args=(self.tcp,), daemon=True)
            reader.start()
            self._send(MSG_SYNC)
            self._send(MSG_EAM_PASSWORD, ExternalAWACSModePassword=self.password)
            self.last_udp, next_ping = time.monotonic(), 0
            while not self.stopped.is_set() and reader.is_alive():
                now = time.monotonic()
                if now >= next_ping:
                    # The server sends no voice before it knows our UDP address from a ping.
                    self.udp.send(self.guid.encode("ascii"))
                    if next_ping:
                        self._send(MSG_PING)
                    next_ping = now + (PING_SECONDS if next_ping else 1)
                if now - self.last_udp > DEAD_SECONDS:
                    raise NoUdpAnswer("no UDP answer")
                try:
                    data = self.udp.recv(2048)
                    self.last_udp = now = time.monotonic()
                    if len(data) == GUID_LENGTH:
                        self._note("ping", "server answers on UDP")
                    else:
                        self._on_voice(data, now)
                except (TimeoutError, ConnectionResetError, ConnectionRefusedError):
                    now = time.monotonic()
                self._finish_calls(now)
        finally:
            tcp, udp, self.tcp, self.udp = self.tcp, self.udp, None, None
            for sock in (tcp, udp):
                if sock:
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    sock.close()
            if reader:
                reader.join(2)

    def run(self):
        wait = 1
        while not self.stopped.is_set():
            started = time.monotonic()
            hint = False
            try:
                self._session()
                reason = "connection closed"
            except OSError as error:
                reason = str(error)
                hint = isinstance(error, NoUdpAnswer)
            if self.stopped.is_set():
                return
            wait = 1 if time.monotonic() - started > 60 else min(wait * 2, 30)
            print(f"SRS: {reason}. Next try in {wait} s.", flush=True)
            if hint and not self.hinted:
                self.hinted = True  # once is enough
                print(udp_hint(self.server), flush=True)
            self.stopped.wait(wait)

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def stop(self):
        self.stopped.set()
