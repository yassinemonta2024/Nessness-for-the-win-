"""Lecture d’un bulletin simulé sans contacter le site."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

import p6
from terminal import bridge


def test_current_bulletin_without_publication_time(capsys):
    html = """<div id="sec-bulletin" data-capture="5B0AEC8223A8" data-observed="2026-12-25T17:07:18.754Z">
      <div id="bloc-B"><div>25/12/2026 18h00 – 25/12/2026 18h30 · Tunis</div>
        <b>Démonstration · Exemple · révision n° 31074 · B</b><p>Les volontaires ont déplacé la réunion dans le jardin.</p></div>
      <div id="bloc-C"><div>25/12/2026 17h30 – 25/12/2026 18h00 · Tunis</div>
        <b>Bulletin officiel · Archive · révision n° 23073 · C</b><p>Pack a coat for the journey.</p></div>
      <div id="bloc-A"><div>25/12/2026 18h00 – 25/12/2026 18h30 · Tunis</div>
        <b>Bulletin officiel · En vigueur · révision n° 23074 · A</b><p>La neige fond sur les tuiles.</p></div>
    </div>"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=html))
        page.goto(p6.URL)
        page.add_script_tag(path="extension/bulletin.js")
        report = bridge.decide(page.evaluate("readBulletin()"))
        assert report["status"] == "FOUND", report
        assert report["phrase"] == "La neige fond sur les tuiles."
        assert [c["reason"] for c in report["candidates"]] == ["DEMO", "ARCHIVE", "ELIGIBLE"]
        p6.show(report)
        output = capsys.readouterr().out
        assert "En vigueur" in output and "Published at" not in output
        assert report["candidates"][-1]["published"] is None
        page.locator("#bloc-A b").evaluate("el => el.dataset.published = '2026-12-25T16:48:00Z'")
        timed = page.evaluate("readBulletin()")
        assert timed["candidates"][-1]["published"] == "2026-12-25T16:48:00Z"
        page.locator("#bloc-A b").evaluate("el => el.dataset.published = '2026-12-25T17:09:00Z'")
        assert bridge.decide(page.evaluate("readBulletin()"))["status"] == "ABSENT"
        page.locator("#bloc-A b").evaluate("el => delete el.dataset.published")
        assert page.evaluate("readBulletin().candidates.at(-1).published") is None
        page.locator("#bloc-A").evaluate("""el => el.insertAdjacentHTML('beforeend',
            '<meta itemprop="datePublished" content="2026-12-25T16:48:00Z">')""")
        assert page.evaluate("readBulletin().candidates.at(-1).published") == "2026-12-25T16:48:00Z"
        page.locator("#bloc-A").evaluate("el => el.dataset.published = '2026-12-25T16:49:00Z'")
        assert page.evaluate("readBulletin().candidates.at(-1).issue") == "CONFLICTING_DATES"
        page.locator("#bloc-A").evaluate("el => { delete el.dataset.published; el.querySelector('meta').remove() }")
        page.locator("#bloc-A b").evaluate("el => el.textContent = el.textContent.replace('En vigueur', 'Pas en vigueur')")
        assert bridge.decide(page.evaluate("readBulletin()"))["status"] == "INSUFFICIENT_EVIDENCE"
        browser.close()


def test_visible_bulletin(capsys):
    manifest = json.loads(Path("extension/manifest.json").read_text(encoding="utf8"))
    assert manifest["permissions"] == ["nativeMessaging"]
    worker = Path("extension") / manifest["background"]["service_worker"]
    assert bridge.HOST in worker.read_text(encoding="utf8")
    script, = manifest["content_scripts"]
    reader, watcher = script["js"]
    assert p6.URL in script["matches"]
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body="<main></main>"))
        page.goto(p6.URL)
        page.add_script_tag(path="extension/" + reader)
        assert page.evaluate("readBulletin().status") == "BULLETIN_MISSING"

        observation="2026-12-17T23:30:30.685Z"
        def edition(code, number, publication, body, category="Bulletin officiel · En vigueur"):
            return f"""<li id="bloc-{code}" aria-labelledby="info-{code}">
              <p>{body}</p><small><b id="info-{code}">{category} · édition {number} · {code}</b> · Validité
              <time datetime="2026-12-17T23:30:00Z">18/12 00:30</time> – <time datetime="2026-12-18T00:00:00Z">18/12 01:00</time>
              · Tunis · <span>Publié le</span> <time datetime="2026-12-17T23:{publication}:00Z">18/12 00:{publication}</time></small></li>"""
        current=edition("C",22703,"24","Bring a blanket to the fire.")
        late=edition("D",22704,"40","Future")
        batch=edition("A",22702,"24","Archive","Bulletin officiel · Archive")+edition("B",30703,"24","Demo","Démonstration · Exemple")+current+late
        page.evaluate("html => document.body.innerHTML = html",
                      f'<div id="sec-bulletin" data-capture="test" data-observed="{observation}"><ul>{batch}</ul></div>')
        report = page.evaluate("readBulletin()")
        assert [c["reason"] for c in report["candidates"]]==["ARCHIVE","DEMO","ELIGIBLE","UNPUBLISHED"],report
        chosen=report["candidates"][2]
        assert chosen["version"]=="22703" and chosen["source"]=="bloc-C"
        assert chosen["published"]=="2026-12-17T23:24:00Z" and not chosen["publicationFallback"]
        page.locator("#bloc-C small span").evaluate("el => el.textContent = ''")
        page.locator("#bloc-C time").last.evaluate("el => el.setAttribute('aria-label', 'Published on 18/12')")
        assert page.evaluate("readBulletin().candidates[2].published") == chosen["published"]
        # Canal du terminal simulé, page locale sans connexion à Studrz.
        page.evaluate("""() => {
          window.automatic=[]
          window.chrome ??= {}
          Object.defineProperty(chrome,"runtime",{configurable:true,value:{connect:()=>({
            onMessage:{addListener:f=>{window.startRead=f}},
            onDisconnect:{addListener:f=>{window.stopRead=f}},
            postMessage:data=>automatic.push(data),disconnect:()=>{}
          })}})
          window.readerCalls=0
          const reader=readBulletin
          window.readBulletin=()=>{readerCalls++;return reader()}
        }""")
        page.add_script_tag(path="extension/" + watcher)
        assert page.evaluate("readerCalls")==0
        page.evaluate("""() => {
          document.querySelector('#bloc-D').hidden=true
          startRead({action:"read-once"})
        }""")
        page.wait_for_timeout(450)
        assert page.evaluate("automatic.length")==0
        page.evaluate("document.querySelector('#bloc-D').hidden=false")
        page.wait_for_function("automatic.length===1",timeout=2500)
        page.evaluate("startRead({action:'read-once'})")
        page.wait_for_timeout(450)
        transmitted,=page.evaluate("automatic")
        assert transmitted["candidates"]==report["candidates"]
        browser.close()
        assert "phrase" not in transmitted
        p6.show(bridge.decide(transmitted))
        output = capsys.readouterr().out
        assert "FOUND" in output and "Bring a blanket to the fire." in output
        assert chosen["published"] in output
