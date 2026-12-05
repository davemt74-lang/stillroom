"""Browser regression for Stillroom's local card library."""

import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAMAAAACCAIAAAASFvFNAAAAFUlEQVR4nGOcFLWLgYGBgYGBiQEGAB3AAaphoEXuAAAAAElFTkSuQmCC"
)
SECOND_PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAADCAIAAAA2iEnWAAAAFElEQVR4nGNUqSplYGBgYmBgQFAAFGwBGVlJhOkAAAAASUVORK5CYII="
)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def open_maker(page):
    expect(page.locator("#save-card")).to_be_enabled(timeout=15000)
    return page.frame_locator("#card-maker-frame")


def save_card(page, name):
    page.locator("#save-card").click()
    page.locator("#card-name").fill(name)
    page.locator("#confirm-save-card").click()
    expect(page.locator("#save-card-dialog")).to_be_hidden(timeout=60000)
    page.locator("#my-cards-link").click()
    expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()


def choose_photo(page, maker, name, content):
    with page.expect_file_chooser() as chooser:
        maker.locator("#add-photo").click()
    chooser.value.set_files({"name": name, "mimeType": "image/png", "buffer": content})
    expect(maker.locator("#photo-file-name")).to_contain_text(name)


def check_templates(page, url):
    page.goto(url + "#my-cards")
    page.get_by_role("button", name="New card", exact=True).click()
    maker = open_maker(page)
    page.locator("#card-maker-size").select_option("4x6")
    maker.locator("#panel-text").fill("The original greeting")
    choose_photo(page, maker, "template-photo.png", PHOTO)
    save_card(page, "Original greeting")

    page.get_by_role("button", name="Save Original greeting as template").click()
    page.locator("#template-name").fill("Reusable layout")
    page.get_by_role("button", name="Save template", exact=True).click()
    expect(page.locator("#template-dialog")).to_be_hidden()
    page.get_by_role("link", name="Templates", exact=True).click()
    expect(page.get_by_role("heading", name="Reusable layout")).to_be_visible()
    page.reload()
    page.get_by_role("button", name="Use template Reusable layout").click()
    maker = open_maker(page)
    expect(page.locator("#card-maker-size")).to_have_value("4x6")
    expect(maker.locator("#panel-text")).to_have_value("The original greeting")
    expect(maker.locator("#photo-file-name")).to_contain_text("template-photo.png")
    maker.locator("#panel-text").fill("A new greeting")
    choose_photo(page, maker, "new-photo.png", SECOND_PHOTO)
    save_card(page, "New greeting")
    expect(page.locator("#my-cards-count")).to_have_text("2 cards")
    page.get_by_role("button", name="Edit Original greeting").click()
    maker = open_maker(page)
    expect(maker.locator("#panel-text")).to_have_value("The original greeting")
    expect(maker.locator("#photo-file-name")).to_contain_text("template-photo.png")
    page.locator("#my-cards-link").click()
    page.get_by_role("link", name="Templates", exact=True).click()
    page.get_by_role("button", name="Rename Reusable layout").click()
    page.locator("#template-name").fill("Celebrations")
    page.get_by_role("button", name="Rename", exact=True).click()
    expect(page.get_by_role("heading", name="Celebrations")).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
    page.get_by_role("button", name="Use template Celebrations").click()
    maker = open_maker(page)
    expect(maker.locator("#panel-text")).to_have_value("The original greeting")
    expect(maker.locator("#photo-file-name")).to_contain_text("template-photo.png")
    page.locator("#my-cards-link").click()
    page.get_by_role("link", name="Templates", exact=True).click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Delete Celebrations").click()
    expect(page.get_by_role("heading", name="No templates yet")).to_be_visible()
    page.get_by_role("link", name="My Cards", exact=True).last.click()
    expect(page.locator("#my-cards-count")).to_have_text("2 cards")
    print("Template persistence, editable reuse, saved-card independence, rename, deletion and mobile layout passed.")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("STILLROOM_CHROMIUM") or None,
                args=["--no-sandbox"],
            )
            try:
                page = browser.new_page(viewport={"width": 1270, "height": 850})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                check_templates(page, f"http://127.0.0.1:{server.server_port}/")
                assert not errors, errors
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
