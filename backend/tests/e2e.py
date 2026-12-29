"""Browser walkthrough of the core workflow against a built frontend and the TEST-ONLY AI stub.

    python -m tests.e2e [screenshot-dir]     (needs: pip install playwright; playwright install chromium)
"""

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

from app import ocr

from . import fake_ollama, samples

BACKEND = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def drag_select(page, locator):
    box = locator.bounding_box()
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + 1, y)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] - 1, y, steps=8)
    page.mouse.up()


def main(shots: Path):
    shots.mkdir(parents=True, exist_ok=True)
    ai = fake_ollama.start()
    port, data = free_port(), tempfile.mkdtemp()
    env = os.environ | {
        "KNOWVIYA_DATA_DIR": data,
        "KNOWVIYA_AI_BASE_URL": f"http://127.0.0.1:{ai.server_port}",
        "KNOWVIYA_AI_MODEL": fake_ollama.MODEL,
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
        cwd=BACKEND,
        env=env,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                httpx.get(f"{base}/api/openapi.json", trust_env=False)
                break
            except httpx.HTTPError:
                time.sleep(0.25)
        pdf = Path(data) / "Plants.pdf"
        pdf.write_bytes(samples.pdf())
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 850})
            problems = []
            page.on("pageerror", lambda e: problems.append(str(e)))
            page.on("console", lambda m: m.type == "error" and "401" not in m.text and problems.append(m.text))
            page.goto(base)
            page.screenshot(path=shots / "1-sign-in.png")
            page.get_by_role("button", name="Create an account").click()
            page.get_by_label("Your name").fill("Asha")
            page.get_by_label("Email").fill("asha@example.com")
            page.get_by_label("Password").fill("test-password-123")
            page.get_by_role("button", name="Create account").click()

            page.locator("input[type=file]").set_input_files(str(pdf))
            page.get_by_role("link", name="Plants").click()

            line = page.locator(".textLayer span", has_text="Chlorophyll is the pigment").first
            expect(line).to_be_visible()
            drag_select(page, line)
            page.get_by_role("toolbar").get_by_role("button", name="Explain").click()
            tutor = page.locator(".tutor")
            expect(tutor.locator(".answer").first).to_contain_text("Stub explanation")
            expect(page.locator(".pdf-mark").first).to_be_visible()

            tutor.locator(".sources button").first.click()
            expect(page.locator(".textLayer span.flash").first).to_be_visible()

            tutor.locator(".chips").get_by_role("button", name="Diagram").click()
            expect(tutor.locator(".diagram svg")).to_be_visible(timeout=20000)
            expect(tutor.locator(".diagram svg")).to_contain_text("Chlorophyll")
            page.screenshot(path=shots / "2-explain.png")

            tutor.locator(".chips").get_by_role("button", name="Quiz me").click()
            quiz = tutor.locator(".quiz")
            expect(quiz.locator("fieldset")).to_have_count(3)
            assert "Stub explanation 1" not in page.content(), "answer leaked before submitting"
            for i in range(3):
                quiz.locator("fieldset").nth(i).get_by_text("Right" if i < 2 else "Wrong one", exact=True).click()
            quiz.get_by_role("button", name="Check answers").click()
            expect(quiz).to_contain_text("You got 2 of 3. Saved.")
            page.screenshot(path=shots / "3-quiz.png")

            tutor.get_by_label("Follow-up question").fill("Why are leaves green?")
            tutor.get_by_role("button", name="Ask").click()
            expect(tutor.locator(".asked").last).to_have_text("Why are leaves green?")

            page.get_by_role("tab", name="Notes").click()
            page.get_by_label("New note").fill("Green light is mostly reflected.")
            page.get_by_role("button", name="Save note").click()
            expect(page.locator(".notes li")).to_have_count(1)

            page.reload()  # everything must come back from the server
            expect(page.locator(".pdf-mark").first).to_be_visible()
            page.locator(".pdf-mark").first.click()
            expect(page.locator(".tutor .quiz")).to_contain_text("You got 2 of 3")
            expect(page.locator(".tutor .diagram svg")).to_be_visible(timeout=20000)

            page.set_viewport_size({"width": 390, "height": 780})
            page.reload()
            expect(page.locator(".textLayer span").first).to_be_visible()
            page.screenshot(path=shots / "4-phone.png")
            assert page.locator(".desk").evaluate("e => e.scrollWidth <= e.clientWidth"), "page wider than phone"
            page.locator(".pdf-mark").first.click()
            expect(page.locator(".tutor .answer").first).to_be_visible()
            expect(page.locator(".tutor-pane")).to_be_visible()
            assert page.locator(".quiz label").evaluate_all("els => els.every(e => getComputedStyle(e).position === 'static')")
            page.screenshot(path=shots / "6-phone-tutor.png")

            # Phase 2: concepts -> practice -> mastery -> flashcard -> review -> progress
            page.set_viewport_size({"width": 1366, "height": 850})
            page.reload()
            page.get_by_role("tab", name="Concepts").click()
            page.get_by_role("button", name="Find concepts").click()
            page.locator(".doc-panel").get_by_role("button", name="Photosynthesis").click()
            tutor = page.locator(".tutor")
            expect(tutor).to_contain_text("Understand first")
            tutor.get_by_role("button", name="Practise").click()
            expect(tutor.locator(".quiz fieldset")).to_have_count(3)
            for i in range(3):
                tutor.locator(".quiz fieldset").nth(i).get_by_text("Right" if i < 2 else "Wrong one", exact=True).click()
            tutor.get_by_role("button", name="Check answers").click()
            expect(tutor).to_contain_text("Likely mix-up: Stub mix-up")
            expect(tutor).to_contain_text("Estimate 50% from 3 first-time answers")
            tutor.get_by_role("button", name="Make flashcard").last.click()
            expect(tutor.get_by_role("button", name="Flashcard saved")).to_be_visible()
            page.screenshot(path=shots / "7-concept.png")
            tutor.get_by_role("button", name="Teach me this", exact=True).last.click()
            expect(tutor.locator(".answer")).to_contain_text("Stub explanation")

            page.goto(f"{base}/#/review")
            page.get_by_role("button", name="Show answer").click()
            page.screenshot(path=shots / "8-review.png")
            page.get_by_role("button", name="Good").click()
            expect(page.locator("main")).to_contain_text("Nothing to review now")
            page.goto(f"{base}/#/progress")
            expect(page.locator("table")).to_contain_text("Photosynthesis")
            expect(page.locator(".diagram svg")).to_contain_text("Chlorophyll", timeout=20000)
            page.screenshot(path=shots / "9-progress.png")
            page.get_by_role("link", name="Photosynthesis").first.click()
            expect(page.locator(".tutor h2")).to_have_text("Photosynthesis")

            # reflowed text path
            page.set_viewport_size({"width": 1366, "height": 850})
            page.goto(f"{base}/#/")
            notes = Path(data) / "Notes.txt"
            notes.write_bytes(samples.text())
            word = Path(data) / "Chapter.docx"
            word.write_bytes(samples.word())
            page.locator("input[type=file]").set_input_files([str(notes), str(word)])
            expect(page.get_by_role("link", name="Chapter")).to_be_visible()  # every chosen file uploads
            page.get_by_role("link", name="Notes").click()
            drag_select(page, page.locator(".reflow p").nth(1))
            page.get_by_role("toolbar").get_by_role("button", name="Simply").click()
            expect(page.locator(".reflow mark").first).to_be_visible()
            expect(page.locator(".tutor .answer")).to_contain_text("Stub explanation")
            page.screenshot(path=shots / "5-text.png")
            # code keeps its layout and can be highlighted
            page.goto(f"{base}/#/")
            code = Path(data) / "Rate.py"
            code.write_text("def rate(light, co2):\n    return min(light, co2)\n")
            page.locator("input[type=file]").set_input_files(str(code))
            page.get_by_role("link", name="Rate", exact=True).click()
            expect(page.locator(".reflow pre")).to_contain_text("return min")
            page.locator(".reflow pre").click(click_count=3, position={"x": 40, "y": 25})  # select the first line
            page.get_by_role("toolbar").get_by_role("button", name="Explain").click()
            expect(page.locator(".reflow mark").first).to_be_visible()
            page.screenshot(path=shots / "11-code.png")
            # a photo of a page: OCR text must be selectable in the viewer
            if ocr.command():
                page.goto(f"{base}/#/")
                photo = Path(data) / "Snapshot.png"
                photo.write_bytes(samples.page_image("PNG"))
                page.locator("input[type=file]").set_input_files(str(photo))
                page.get_by_role("link", name="Snapshot").click(timeout=60000)
                line = page.locator(".textLayer span", has_text="Chlorophyll").first
                expect(line).to_be_visible()
                drag_select(page, line)
                page.get_by_role("toolbar").get_by_role("button", name="Explain").click()
                expect(page.locator(".tutor .answer")).to_contain_text("Stub explanation")
                expect(page.locator(".pdf-mark").first).to_be_visible()
                page.screenshot(path=shots / "10-photo.png")
            browser.close()
            assert not problems, problems
        print("E2E passed")
    finally:
        server.terminate()
        server.wait()
        ai.shutdown()


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "test-results"))
