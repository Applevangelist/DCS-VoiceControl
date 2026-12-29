"""Runs VoiceControl.exe against the SRS stand-in with real speech and Whisper. Used by the GitHub workflow."""
import json, os, pathlib, socket, subprocess, time
import av, numpy as np, pytest
import test_srs as t, srs_client, dcs_voice

EXE = os.environ.get("VOICE_EXE")
pytestmark = pytest.mark.skipif(not EXE, reason="VOICE_EXE not set")

def opus(path):
    audio = (dcs_voice.load_wav(path) * 32767).astype("<i2")
    audio = np.pad(audio, (0, -len(audio) % 640))
    e = av.CodecContext.create("libopus", "w"); e.sample_rate = 16000; e.layout = "mono"; e.format = "s16"
    e.options = {"application": "voip", "frame_duration": "40"}; e.open(); out = []
    for i in range(0, len(audio), 640):
        f = av.AudioFrame.from_ndarray(audio[None, i:i + 640], "s16", "mono"); f.sample_rate = 16000; f.pts = i
        out += [bytes(p) for p in e.encode(f)]
    return out

def test_speech_to_command():
    exe = pathlib.Path(EXE).resolve()
    srv = t.Server(pw={"secret%1": 2}); port, info = t.free(), t.free()
    (exe.parent / "server.ini").write_text(f"[voice]\nsrs = 127.0.0.1:{srv.port}\nport = {port}\ninfo_port = {info}\nblue_password = secret%1\n")
    mission = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); mission.bind(("127.0.0.1", port)); mission.settimeout(1)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    message = json.dumps({"type": "channels", "players": ["Alice", 16777472], "channels": [
        {"id": "AWACS1", "kind": "AWACS", "side": 2, "freq": 251, "mod": 0},
        {"id": "Batumi Ground", "kind": "ATC", "side": 2, "freq": 262, "mod": 0}]}).encode()
    # No internet for the model: it must come from the package.
    env = dict(os.environ, HF_HUB_OFFLINE="1", HF_HOME=str(exe.parent / "no_cache"))
    p = subprocess.Popen([str(exe)], env=env, stdin=subprocess.DEVNULL)
    try:
        def online():
            try: out.sendto(message, ("127.0.0.1", info))
            except OSError: pass
            time.sleep(.5)
            return p.poll() is not None or (srv.ep and any(c["Coalition"] == 2 for c in srv.cl.values()))
        assert t.wait(online, 180) and p.poll() is None
        alice = t.peer(srv, "Alice", 2, 16777472); time.sleep(.5)
        for n, path in enumerate(sorted(pathlib.Path(os.environ["VOICE_SPEECH"]).glob("*.wav"))):
            _, kind, command = path.stem.split("-")
            t.say(srv, alice, opus(path), [251e6 if kind == "AWACS" else 262e6], 16777472, first=1 + n * 1000, real=.005)
            end = time.time() + 60; got = None
            while got is None and time.time() < end:
                try: got = json.loads(mission.recv(4096))
                except TimeoutError: pass
            assert got == {"unitid": 16777472, "player": "Alice", "cmd": command, "channel": "AWACS1" if kind == "AWACS" else "Batumi Ground"}
    finally:
        if os.name == "nt": subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        else: p.kill()
        p.wait(20)
    log = "".join(f.read_text(encoding="utf-8") for f in (exe.parent / "logs").glob("*.log"))
    assert "signed in as BLUE" in log and "secret%1" not in log
