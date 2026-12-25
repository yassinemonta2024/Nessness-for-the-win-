import sys
import unicodedata

import p6
from terminal import console


ARABIC = "تميل النخلة نحو الماء."


def test_windows_preview(monkeypatch, capsys):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    report = {"status": "INSUFFICIENT_EVIDENCE", "preview": ARABIC, "phrase": None,
              "candidates": [{"reason": "UNKNOWN", "issue": "MISSING_PUBLICATION",
                              "source": "bloc-C", "version": "22705"}]}
    console.show(report)
    result = capsys.readouterr().out
    assert ".ﺀﺎﻤﻟﺍ ﻮﺤﻧ ﺔﻠﺨﻨﻟﺍ ﻞﻴﻤﺗ" in result
    assert "Publication time missing" in result
    assert report["preview"] == ARABIC and report["phrase"] is None
    console.show({"status":"FOUND", "phrase":ARABIC})
    assert console.display_phrase(ARABIC) in capsys.readouterr().out
    assert console.display_phrase(ARABIC, "native") == ARABIC
    assert console.display_phrase("Café noir.") == "Café noir."
    mixed = console.display_phrase("تَمِيل 22705 P6.")
    assert "22705" in mixed and "P6" in mixed
    assert sorted(c for c in mixed if unicodedata.combining(c)) == sorted("َِ")


def test_redirect_keeps_logical_order(monkeypatch, capsys):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    console.show({"status":"FOUND", "phrase":ARABIC}, rtl="visual")
    assert ARABIC in capsys.readouterr().out


def test_terminal_command(monkeypatch, capsys):
    def simulate_chrome(show, url):
        assert url == "https://essths.studrz.com/securite/phrase-fantome"
        show({"status": "FOUND", "phrase": "Café noir."})

    monkeypatch.setattr(p6, "run", simulate_chrome)
    for args in (["p6.py"], ["p6.py", "--auto"]):
        monkeypatch.setattr(sys, "argv", args)
        p6.main()
        assert "Café noir." in capsys.readouterr().out
