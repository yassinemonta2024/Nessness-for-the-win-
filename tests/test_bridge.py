import json
import secrets
import struct
import subprocess
import sys
from multiprocessing.connection import Listener
from pathlib import Path
from unittest.mock import patch

import pytest
from terminal import bridge


def sample():
    return dict(mode="live", observed="2026-12-17T23:30:00Z", candidates=[
        dict(start="2026-12-17T23:30:00Z", end="2026-12-18T00:00:00Z",
             published="2026-12-17T23:24:00Z", publicationFallback=False,
             reason="ELIGIBLE", phrase="تفتح القاعة أبوابها بعد قليل.")])


def test_live_decisions():
    assert bridge.decide(sample())["status"] == "FOUND"
    data = sample()
    data["candidates"][0]["publicationFallback"] = True
    assert bridge.decide(data)["status"] == "INSUFFICIENT_EVIDENCE"
    data = sample()
    data["candidates"][0]["published"] = "2026-12-17T23:31:00Z"
    assert bridge.decide(data)["status"] == "ABSENT"
    data = sample()
    data["observed"] = data["candidates"][0]["end"]
    assert bridge.decide(data)["status"] == "ABSENT"
    data = sample()
    data["candidates"].append(dict(data["candidates"][0], phrase="Autre"))
    assert bridge.decide(data)["status"] == "AMBIGUOUS"


def test_locked_launcher_cleanup():
    locked = OSError("Launcher still exiting")
    locked.winerror = 32
    with patch.object(bridge.tempfile, "TemporaryDirectory") as temp, patch.object(bridge.time, "sleep"):
        cleanup = temp.return_value.cleanup
        cleanup.side_effect = [locked, locked, None]
        with bridge.host_folder():
            pass
        assert cleanup.call_count == 3


@pytest.mark.skipif(sys.platform != "win32", reason="Windows directory lock")
def test_cleanup_while_windows_host_exits():
    with bridge.host_folder() as folder:
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.25)"], cwd=folder)
    assert proc.wait(timeout=5) == 0
    assert not Path(folder).exists()


def test_date_issue_preview_is_not_confirmed():
    data = sample()
    c = data["candidates"][0]
    c.update(reason="UNKNOWN", issue="CONFLICTING_DATES", preview=c.pop("phrase"))
    result = bridge.decide(data)
    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["preview"] == c["preview"] and result["phrase"] is None
    data["candidates"].append(dict(c, preview="Autre"))
    assert bridge.decide(data)["preview"] is None


def test_saved_extension_id(monkeypatch):
    monkeypatch.delenv("P6_EXTENSION_ID", raising=False)
    with patch.object(bridge.sys, "platform", "win32"), patch.object(bridge, "register") as register, \
            patch.object(bridge, "Listener"), patch.object(bridge, "open_chrome"), patch.object(bridge, "request"):
        bridge.run(lambda report: None, "https://essths.studrz.com/securite/phrase-fantome")
        assert register.call_args.args[0] == "mgokpamdfpedhikeggibhhiicmgdicgm"


def test_automatic_read_after_navigation(monkeypatch):
    url = "https://essths.studrz.com/securite/phrase-fantome"
    monkeypatch.setenv("P6_EXTENSION_ID", "a"*32)
    result = []
    with patch.object(bridge.sys, "platform", "win32"), patch.object(bridge,"register") as register, \
            patch.object(bridge,"Listener"), patch.object(bridge,"open_chrome") as launch, \
            patch.object(bridge,"request", side_effect=[EOFError,bridge.decide(sample())]):
        bridge.run(result.append, url)
        launch.assert_called_once_with(url)
        assert register.call_args.args[0] == "a"*32
        assert len(result)==1 and result[0]["status"]=="FOUND"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Native Messaging")
def test_windows_host():
    import winreg
    address = r"\\.\pipe\test-p6-" + secrets.token_hex(16)
    key = secrets.token_bytes(32)
    registry = {}
    def query(root, name):
        if name not in registry:
            raise FileNotFoundError
        return registry[name]
    def store(root, name, kind, value):
        registry[name] = value
    with patch.object(winreg, "QueryValue", query), patch.object(winreg, "SetValue", store), \
            patch.object(winreg, "DeleteKey", lambda root, name: registry.pop(name)):
        with bridge.register("a"*32, address, key), Listener(address, authkey=key) as listener:
            manifest = json.loads(Path(next(iter(registry.values()))).read_text())
            origin, = manifest["allowed_origins"]
            with subprocess.Popen([manifest["path"], origin, "--parent-window=0"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
                raw = json.dumps(sample(), ensure_ascii=False).encode()
                proc.stdin.write(struct.pack("<I",len(raw))+raw)
                proc.stdin.flush()
                assert bridge.request(listener)["phrase"] == sample()["candidates"][0]["phrase"]
                out, _ = proc.communicate(timeout=5)
                for action in ["read-once", "done"]:
                    size, = struct.unpack("<I", out[:4])
                    assert json.loads(out[4:4+size]) == {"action":action}
                    out = out[4+size:]
                assert not out and proc.returncode == 0
        assert not registry
