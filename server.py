"""Runs the voice bot on a server: restarts it after a crash and writes a log file.

Settings are in server.ini, see server.example.ini. Start with start_server.bat.
VoiceControl.exe is this script with everything it needs. It starts itself again with --bot
to run dcs_voice.py. All other arguments after --bot go there, e.g. --bot --replay <folder>.
"""
import configparser
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # running as VoiceControl.exe
HERE = Path(sys.executable if FROZEN else __file__).resolve().parent
FIRST_WAIT, LONGEST_WAIT = 5, 60   # seconds before a restart
STABLE = 60                        # ran at least this long: start with the short wait again


class Log:
    """One file per day, old files are deleted. Everything is also shown in the window."""

    def __init__(self, folder, days):
        self.folder, self.days, self.today, self.file = Path(folder), days, None, None
        self.folder.mkdir(parents=True, exist_ok=True)

    def write(self, text):
        now = datetime.datetime.now()
        if self.today != now.date():
            if self.file:
                self.file.close()
            self.today = now.date()
            self.file = open(self.folder / f"voice_{self.today:%Y%m%d}.log", "a", encoding="utf-8")
            oldest = self.today - datetime.timedelta(days=self.days - 1)
            for path in self.folder.glob("voice_*.log"):
                if path.name < f"voice_{oldest:%Y%m%d}.log":
                    path.unlink(missing_ok=True)
        line = f"{now:%Y-%m-%d %H:%M:%S} {text}"
        print(line, flush=True)
        self.file.write(line + "\n")
        self.file.flush()


def load_settings(path):
    if not path.exists():
        raise SystemExit(f"{path.name} is missing. Copy server.example.ini to {path.name} and fill it in.")
    ini = configparser.ConfigParser(interpolation=None)  # passwords may contain %
    ini.read(path, encoding="utf-8-sig")
    if not ini.has_section("voice"):
        raise SystemExit(f"{path.name}: section [voice] is missing.")
    voice = ini["voice"]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    found = False
    for key, name in (("blue_password", "SRS_BLUE_PASSWORD"), ("red_password", "SRS_RED_PASSWORD")):
        if voice.get(key, "").strip():
            env[name] = voice[key].strip()
        found = found or bool(env.get(name))
    if not found:
        raise SystemExit(f"{path.name}: set blue_password, red_password or both.")
    try:
        port = voice.getint("port", 10310)
        info_port = voice.getint("info_port", port + 1)  # as in VOICECONTROL:New()
    except ValueError:
        raise SystemExit(f"{path.name}: port and info_port must be numbers.") from None
    if port == info_port or not all(1024 <= p <= 65535 for p in (port, info_port)):
        raise SystemExit(f"{path.name}: port and info_port must differ, from 1024 to 65535.")
    # A model that lies next to the program is used without internet.
    model = voice.get("model", "small.en")
    if (HERE / "models" / model / "model.bin").exists():
        model = str(HERE / "models" / model)
    command = [sys.executable, "--bot" if FROZEN else str(HERE / "dcs_voice.py"),
               "--srs", voice.get("srs", "127.0.0.1:5002"),
               "--model", model,
               "--threads", str(voice.getint("threads", 4)),
               "--port", str(port), "--info-port", str(info_port)]
    return command, env, max(1, voice.getint("log_days", 7))


def supervise(command, env, log):
    wait = FIRST_WAIT
    child = None
    try:
        while True:
            log.write("--- starting the bot")
            started = time.monotonic()
            child = subprocess.Popen(command, env=env, cwd=HERE, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     encoding="utf-8", errors="replace")
            for line in child.stdout:
                log.write(line.rstrip())
            code = child.wait()
            if time.monotonic() - started >= STABLE:
                wait = FIRST_WAIT
            log.write(f"--- the bot ended (code {code}), next start in {wait} s")
            time.sleep(wait)
            wait = min(wait * 2, LONGEST_WAIT)
    except KeyboardInterrupt:
        if child and child.poll() is None:
            child.terminate()
            child.wait()
        log.write("--- stopped by Ctrl+C")


def main():
    if sys.argv[1:2] == ["--bot"]:
        import faulthandler
        import dcs_voice
        faulthandler.enable()
        del sys.argv[1]
        return dcs_voice.main()
    try:
        settings = load_settings(HERE / "server.ini")
        log = Log(HERE / "logs", settings[2])
    except (SystemExit, OSError, configparser.Error, ValueError) as error:
        if not FROZEN or not sys.stdin or not sys.stdin.isatty():
            raise
        print(error)
        input("Press Enter to close.")  # else the window is gone before anyone can read it
        return 1
    return supervise(settings[0], settings[1], log)


if __name__ == "__main__":
    sys.exit(main())
