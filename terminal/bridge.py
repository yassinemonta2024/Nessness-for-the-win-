"""Chrome Native Messaging, Windows. Un seul bulletin par invocation."""
import json
import os
import re
import secrets
import struct
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from multiprocessing.connection import Client, Listener
from pathlib import Path

HOST = "com.nessness.p6.once"
DEFAULT_EXTENSION_ID = "mgokpamdfpedhikeggibhhiicmgdicgm"
LIMIT = 256 * 1024


def send(message):
    raw = json.dumps(message, ensure_ascii=False).encode()
    sys.stdout.buffer.write(struct.pack("<I", len(raw)) + raw)
    sys.stdout.buffer.flush()


def receive():
    def exact(count):
        data = bytearray()
        while len(data) < count:
            chunk = os.read(sys.stdin.fileno(), count - len(data))
            if not chunk:
                raise EOFError
            data.extend(chunk)
        return data
    size, = struct.unpack("<I", exact(4))
    if not 0 < size <= LIMIT:
        raise ValueError("Invalid message size")
    return json.loads(exact(size))


def native(address, key, origin):
    if origin != sys.argv[4]:
        raise ValueError("Unexpected extension origin")
    with Client(address, authkey=bytes.fromhex(key)) as conn:
        if conn.recv_bytes(32) != b"read-once":
            return
        send({"action": "read-once"})
        # Le terminal peut être fermé avant la fin de la vérification.
        inbox = []
        def wait_for_browser():
            try:
                inbox.append(receive())
            except (EOFError, struct.error):
                pass
        reader = threading.Thread(target=wait_for_browser, daemon=True)
        reader.start()
        while reader.is_alive():
            reader.join(0.2)
            if conn.poll():
                return
        if not inbox:
            return
        data = inbox[0]
        conn.send_bytes(json.dumps(data, ensure_ascii=False).encode())
        send({"action": "done"})


@contextmanager
def host_folder():
    # Chrome peut encore avoir ce dossier comme répertoire de travail
    # pendant la fermeture du lanceur natif, après le dernier message.
    temp = tempfile.TemporaryDirectory(prefix="p6-")
    try:
        yield temp.name
    finally:
        for delay in (0, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6):
            if delay:
                time.sleep(delay)
            try:
                temp.cleanup()
                break
            except OSError as exc:
                if getattr(exc, "winerror", None) not in (32, 33):
                    raise
        else:
            print(f"Chrome is still using the temporary folder {temp.name}", file=sys.stderr)


@contextmanager
def register(extension_id, address, key):
    import winreg
    if not re.fullmatch("[a-p]{32}", extension_id):
        raise ValueError("Invalid Chrome extension ID (expected 32 letters from a to p)")
    origin = f"chrome-extension://{extension_id}/"
    registry = "Software\\Google\\Chrome\\NativeMessagingHosts\\" + HOST
    with host_folder() as folder:
        launcher = Path(folder) / "p6.cmd"
        manifest = Path(folder) / "host.json"
        # Chrome ajoute l’origine comme premier argument du lanceur.
        launcher.write_text(
            f'@echo off\n"{sys.executable}" -I "{Path(__file__).resolve()}" "{address}" {key.hex()} "{origin}" "%~1"\n',
            encoding="mbcs")
        manifest.write_text(json.dumps(dict(name=HOST, description="Local P6 reader",
            path=str(launcher), type="stdio", allowed_origins=[origin])), encoding="utf8")
        try:
            existing = winreg.QueryValue(winreg.HKEY_CURRENT_USER, registry)
        except FileNotFoundError:
            existing = None
        if existing and Path(existing).exists():
            raise ValueError("P6 is already running. Close the other P6 terminal.")
        winreg.SetValue(winreg.HKEY_CURRENT_USER, registry, winreg.REG_SZ, str(manifest))
        try:
            yield
        finally:
            if winreg.QueryValue(winreg.HKEY_CURRENT_USER, registry) == str(manifest):
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, registry)


def is_current_official(label):
    fields = [part.strip().casefold() for part in label.split("·")]
    return len(fields) == 4 and fields[:2] in (
        ["bulletin officiel", "en vigueur"],
        ["official bulletin", "in force"],
    )


def decide(data):
    """Sélection finale dans Python à partir des blocs, sans phrase présélectionnée."""
    if "candidates" not in data:
        return {"status": data["status"]}
    if data.get("mode") != "live" or not data["candidates"]:
        raise ValueError("A live bulletin is required")
    now = datetime.fromisoformat(data["observed"])
    phrases = set()
    incomplete = False
    for c in data["candidates"]:
        if c["reason"] == "ELIGIBLE":
            if c["publicationFallback"]:
                # Les anciennes versions de l'extension recopiaient le début de validité.
                c["published"] = None
            publication = c["start"] if c["publicationFallback"] else c["published"]
            if not datetime.fromisoformat(c["start"]) <= now < datetime.fromisoformat(c["end"]):
                c["reason"] = "OUTSIDE_INTERVAL"
            elif c["publicationFallback"] and not is_current_official(c.get("label", "")):
                c.update(reason="UNKNOWN", issue="MISSING_PUBLICATION")
            elif datetime.fromisoformat(publication) > now:
                c["reason"] = "UNPUBLISHED"
            else:
                c["effectivePublication"] = publication
                phrases.add(c["phrase"])
        incomplete |= c["reason"] == "UNKNOWN"
    status = ("INSUFFICIENT_EVIDENCE" if incomplete else "ABSENT" if not phrases
              else "AMBIGUOUS" if len(phrases) > 1 else "FOUND")
    previews = phrases | {c.get("preview") or c.get("phrase") for c in data["candidates"]
                          if c["reason"] == "UNKNOWN"} - {None, ""}
    return dict(data, status=status, phrase=next(iter(phrases)) if status=="FOUND" else None,
                preview=next(iter(previews)) if incomplete and len(previews)==1 else None)


def request(listener, timeout=15):
    with listener.accept() as conn:
        conn.send_bytes(b"read-once")
        if not conn.poll(timeout):
            raise TimeoutError("Timed out waiting for the bulletin")
        return decide(json.loads(conn.recv_bytes(LIMIT)))


def open_chrome(url):
    import winreg
    app = r"Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = Path(winreg.QueryValue(hive, app).strip('"'))
        except FileNotFoundError:
            continue
        if path.is_file() and path.name.lower() == "chrome.exe":
            subprocess.Popen([str(path), url])
            return
    print("Open this address in Chrome", url)


def run(show, url):
    if sys.platform != "win32":
        raise ValueError("The local Chrome reader requires Windows.")
    extension_id = os.environ.get("P6_EXTENSION_ID", "").strip() or DEFAULT_EXTENSION_ID
    address = r"\\.\pipe\nessness-" + secrets.token_hex(16)
    key = secrets.token_bytes(32)
    with register(extension_id, address, key):
        with Listener(address, family="AF_PIPE", authkey=key) as listener:
            print("Sign in to Studrz in Chrome, complete verification and expand Other publications.")
            print("Waiting for a visible bulletin. Press Ctrl+C to cancel.")
            open_chrome(url)
            while True:
                try:
                    report = request(listener, timeout=330)
                except (EOFError, BrokenPipeError, ConnectionResetError):
                    print("Page changed. Return to the bulletin in Chrome.", url)
                    continue
                show(report)
                return


if __name__ == "__main__":
    if os.name == "nt":
        import msvcrt
        for stream in (sys.stdin, sys.stdout):
            msvcrt.setmode(stream.fileno(), os.O_BINARY)
    native(*sys.argv[1:4])
