"""Optional local integration test. Run with python -m tests.browser."""
import json
from pathlib import Path
import shutil
import threading
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright, expect

from holdfast import artifact, model, server


def check(page, url, directory):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    verdict = page.locator("#verdict")
    expect(verdict).to_have_text("Release passed")
    expect(page.locator("meter")).to_have_count(10)
    page.locator("#example").select_option("32")
    expect(page.locator("#reason")).to_contain_text("Latency regression")

    def upload(name, raw):
        with page.expect_file_chooser() as chooser:
            page.locator("#upload").click()
        chooser.value.set_files(dict(name=name, mimeType="application/zip", buffer=raw))

    small = artifact.build(1, 17, model.dataset()).blob
    upload("small.zip", small)
    expect(page.locator("#reason")).to_contain_text("Accuracy regression")
    expect(page.locator("#label")).to_contain_text(model.digest(small)[:12])
    page.get_by_text("Changes", exact=True).click()
    page.get_by_label("Filter predictions").select_option(label="New errors")
    count = page.locator("#panel tr:visible").count() - 1
    assert count >= 128
    page.locator('[data-panel="timing"]').click()
    expect(page.locator("#panel tr")).to_have_count(18)
    page.get_by_text("Provenance", exact=True).click()
    expect(page.locator("#panel")).to_contain_text(model.digest(small))
    with page.expect_download() as result:
        page.locator("#save").click()
    path = directory / "decision.json"
    result.value.save_as(path)
    report = json.loads(path.read_bytes())
    assert report["verdict"] == "block" and report["candidate"]["sha256"] == model.digest(small)
    assert count == sum(c["before"] == c["truth"] for c in report["changes"])
    for raw, error in [(b"bad", "archive.header"), (bytes(artifact.LIMIT+1), "archive.size")]:
        upload("bad.zip", raw)
        expect(page.locator("#status")).to_contain_text(error)
        expect(page.locator("#report")).to_be_hidden()
    page.set_viewport_size({"width": 390, "height": 844})
    good = artifact.build(9, 17, model.dataset()).blob
    upload("candidate.zip", good)
    expect(verdict).to_have_text("Release passed")
    expect(page.locator("#label")).to_contain_text("candidate.zip")
    with page.expect_response("**/audit") as response:
        page.locator("#retry").click()
    assert response.value.status == 200
    expect(verdict).to_be_visible()
    for tab in page.locator("nav button").all():
        tab.click()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors
    print(json.dumps(dict(chromium=page.context.browser.version, new_errors=count,
                         upload=True, export=True, rejected=2, recovery=True, mobile_tabs=4,
                         page_errors=errors), sort_keys=True))


if __name__ == "__main__":
    blob = artifact.build(8, 17, model.dataset()).blob
    with server.create(blob, model.digest(blob), 0) as httpd, TemporaryDirectory() as d:
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=shutil.which("chromium"))
                check(browser.new_page(), "http://" + httpd.host, Path(d))
                browser.close()
        finally:
            httpd.shutdown()
            thread.join()
