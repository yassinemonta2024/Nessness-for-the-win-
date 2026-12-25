import pytest

from verification import audit, show_audit, snapshots


def block(key, text, state="In force"):
    return f"""<section id="bloc-{key}" aria-labelledby="title-{key}"
        data-from="2026-10-12T09:30:00Z" data-until="2026-10-12T10:00:00Z">
        <blockquote>{text}</blockquote>
        <footer><span id="title-{key}">Official bulletin · {state} · v13 · {key}</span></footer>
    </section>"""


def test_new_layout_and_evidence(tmp_path):
    archive = block("X", "Old phrase", "Archive")
    active = block("Y", "Cafe\u0301\u00a0  ou <em>thé</em> ?")
    other = block("Z", "تفتح القاعة أبوابها بعد قليل.")
    files = []
    for n, body in enumerate([archive + active, active + archive, archive,
                              active + other, other + archive, active + block("W", "Café ou thé ?")]):
        path = tmp_path / f"case-{n}.html"
        path.write_text(f"""<h1>Snapshot capture-{n}</h1>
            <header>Round R{n} · <time datetime="2026-10-12T09:30:00Z"></time></header>
            <main>{body}</main>""", encoding="utf8")
        files.append(path)

    reports = snapshots(files)
    assert [r["status"] for r in reports] == [
        "FOUND", "FOUND", "ABSENT", "AMBIGUOUS", "FOUND", "FOUND"]
    assert reports[0]["phrase"] == reports[1]["phrase"] == "Café ou thé ?"
    assert reports[0]["capture"] == "capture-0"
    assert reports[0]["round"] == "R0"
    assert reports[2]["phrase"] is reports[3]["phrase"] is None
    assert {c["source"] for c in reports[3]["candidates"]} == {"bloc-Y", "bloc-Z"}
    assert reports[4]["phrase"] == "تفتح القاعة أبوابها بعد قليل."
    first = reports[4]["candidates"][0]
    assert first["source"] == "bloc-Z" and first["version"] == "13"
    assert first["effectivePublication"] == first["start"] == reports[4]["observed"]


HEADER = "visit,truth,views_60s,decoys_60s,challenge_pass,decision\n"


def test_policy_boundaries(tmp_path, capsys):
    log = tmp_path / "visites.csv"
    log.write_text(HEADER + """a,legitimate,12,0,0,allow
b,legitimate,13,0,0,block
c,legitimate,15,0,0,block
d,legitimate,16,0,0,block
e,legitimate,6,2,0,allow
f,legitimate,7,2,0,block
g,legitimate,25,4,1,allow
""")
    result = audit(log)
    assert result["policies"][12]["legitimate"]["blocked"] == 4
    assert result["policies"][15]["legitimate"]["blocked"] == 2
    assert result["policies"][12]["automated"]["rate"] is None
    show_audit(result)
    assert "undefined" in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["a,legitimate,16,0,0,allow", "a,invalid,1,0,0,allow",
                                  "a,automated,1,0,0,allow\na,automated,1,0,0,allow"])
def test_invalid_audit_input(tmp_path, bad):
    log = tmp_path / "bad.csv"
    log.write_text(HEADER + bad)
    with pytest.raises(ValueError):
        audit(log)
