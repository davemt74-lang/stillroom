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


def select_collection(page, kind, name):
    select = page.locator("#" + kind + "-collection-filter")
    select.select_option(label=name)
    expect(select.locator("option:checked")).to_have_text(name)


def create_collection(page, kind, name):
    page.locator("#" + kind + "-collection-new").click()
    page.locator("#collection-name").fill(name)
    page.locator("#collection-confirm").click()
    expect(page.locator("#collection-dialog")).to_be_hidden()
    expect(page.locator("#" + kind + "-collection-filter option:checked")).to_have_text(name)


def check_collections(page):
    create_collection(page, "cards", "Holidays")
    expect(page.get_by_role("heading", name="No cards in this collection")).to_be_visible()
    select_collection(page, "cards", "All cards")
    page.get_by_label("Move Original greeting to collection").select_option(label="Holidays")
    expect(page.get_by_label("Move Original greeting to collection").locator("option:checked")).to_have_text("Holidays")
    select_collection(page, "cards", "Holidays")
    expect(page.locator("#my-cards-count")).to_have_text("1 card")
    expect(page.get_by_role("heading", name="New greeting", exact=True)).to_have_count(0)

    create_collection(page, "cards", "Travel")
    page.locator("#cards-collection-new").click()
    page.locator("#collection-name").fill("holidays")
    page.locator("#collection-confirm").click()
    expect(page.locator("#collection-error")).to_contain_text("already exists")
    page.locator("#collection-cancel").click()
    select_collection(page, "cards", "All cards")
    page.get_by_label("Move Original greeting to collection").select_option(label="Travel")
    expect(page.get_by_label("Move Original greeting to collection").locator("option:checked")).to_have_text("Travel")
    select_collection(page, "cards", "Holidays")
    expect(page.get_by_role("heading", name="No cards in this collection")).to_be_visible()
    select_collection(page, "cards", "Travel")
    expect(page.locator("#my-cards-count")).to_have_text("1 card")
    page.locator("#cards-collection-rename").click()
    page.locator("#collection-name").fill("Trips")
    page.locator("#collection-confirm").click()
    expect(page.locator("#cards-collection-filter option:checked")).to_have_text("Trips")
    page.reload()
    select_collection(page, "cards", "Trips")
    expect(page.get_by_role("heading", name="Original greeting")).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#cards-collection-delete").click()
    expect(page.locator("#my-cards-count")).to_have_text("2 cards")
    select_collection(page, "cards", "Unfiled")
    expect(page.locator("#my-cards-count")).to_have_text("2 cards")
    page.get_by_label("Move Original greeting to collection").select_option(label="Holidays")
    expect(page.locator("#my-cards-count")).to_have_text("1 card")
    select_collection(page, "cards", "Holidays")
    expect(page.get_by_role("heading", name="Original greeting")).to_be_visible()

    page.locator("#saved-link").click()
    with page.expect_file_chooser() as chooser:
        page.locator("#gallery-upload").click()
    chooser.value.set_files({"name": "portrait.png", "mimeType": "image/png", "buffer": PHOTO})
    expect(page.locator("#save")).to_be_enabled()
    page.locator("#photo-name").fill("Portrait")
    page.locator("#save").click()
    expect(page.locator("#toast-text")).to_contain_text("Saved to Saved Photos")
    page.locator("#saved-link").click()
    expect(page.get_by_role("heading", name="Portrait", exact=True)).to_be_visible()
    create_collection(page, "photos", "Holidays")
    select_collection(page, "photos", "All photos")
    page.get_by_label("Move Portrait to collection").select_option(label="Holidays")
    expect(page.get_by_label("Move Portrait to collection").locator("option:checked")).to_have_text("Holidays")
    page.reload()
    select_collection(page, "photos", "Holidays")
    expect(page.locator("#gallery-count")).to_have_text("1 photo")
    with page.expect_file_chooser() as chooser:
        page.locator("#gallery-upload").click()
    chooser.value.set_files({"name": "another.png", "mimeType": "image/png", "buffer": SECOND_PHOTO})
    expect(page.locator("#save")).to_be_enabled()
    page.locator("#photo-name").fill("Another portrait")
    page.locator("#save").click()
    expect(page.locator("#toast-text")).to_contain_text("Saved to Saved Photos")
    page.locator("#saved-link").click()
    expect(page.locator("#gallery-count")).to_have_text("2 photos")
    page.set_viewport_size({"width": 320, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#photos-collection-delete").click()
    expect(page.get_by_role("heading", name="Portrait", exact=True)).to_be_visible()
    select_collection(page, "photos", "Unfiled")
    # The chosen filter must survive the asynchronous folder deletion.
    expect(page.locator("#photos-collection-filter").locator("option").filter(has_text="Holidays")).to_have_count(0)
    expect(page.locator("#photos-collection-filter option:checked")).to_have_text("Unfiled")
    expect(page.locator("#gallery-count")).to_have_text("2 photos")
    page.locator("#my-cards-link").click()
    select_collection(page, "cards", "Holidays")
    expect(page.get_by_role("heading", name="Original greeting", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
    page.get_by_role("button", name="New card", exact=True).click()
    open_maker(page).locator("#panel-text").fill("Party!")
    save_card(page, "Party card")
    expect(page.locator("#my-cards-count")).to_have_text("2 cards")
    expect(page.get_by_role("heading", name="Original greeting", exact=True)).to_be_visible()
    print("Photo and card collections, moves, rename, reload, folder deletion with item retention, independent catalogues and mobile controls passed.")


def check_gallery_links(page):
    expect(page.get_by_role("link", name="Public gallery", exact=True)).to_have_attribute("href",
        "https://stillroom-card-viewer.clearstork19.chatgpt.site/profile")
    expect(page.get_by_role("link", name="Digital cards", exact=True)).to_have_attribute("href",
        "https://stillroom-card-viewer.clearstork19.chatgpt.site/digital-cards")
    expect(page.get_by_role("link", name="Personalize digital card for Original greeting")).to_have_count(0)
    page.get_by_role("link", name="View profile for Original greeting").click()
    expect(page.locator("#card-profile-frame")).to_be_visible()
    expect(page.locator("#profile-gallery")).to_be_hidden()
    expect(page.locator("#profile-digital")).to_be_hidden()
    page.evaluate("""async () => {
        const cards = await storage("readonly", store => store.getAll(), "cards");
        const card = cards.find(entry => entry.name === "Original greeting");
        await rememberCardPublication(card, { url: publisherOrigin + "/c/" + "a".repeat(24) + "/" + "b".repeat(32),
            protectedVideos: false, publishedEdit: card.updated });
    }""")
    page.reload()
    expect(page.locator("#profile-gallery")).to_be_visible()
    expect(page.locator("#profile-gallery")).to_have_attribute("href",
        "https://stillroom-card-viewer.clearstork19.chatgpt.site/profile#collections")
    digital_url = "https://stillroom-card-viewer.clearstork19.chatgpt.site/digital-cards?card=" + "b" * 32
    expect(page.locator("#profile-digital")).to_be_visible()
    expect(page.locator("#profile-digital")).to_have_attribute("href", digital_url)
    page.evaluate("location.hash = '#my-cards'")
    expect(page.get_by_role("link", name="Personalize digital card for Original greeting")).to_have_attribute("href", digital_url)
    expect(page.get_by_role("link", name="Personalize digital card for Party card")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
    print("Public gallery settings, digital card manager and published-card contextual links passed.")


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
                check_collections(page)
                check_gallery_links(page)
                assert not errors, errors
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
