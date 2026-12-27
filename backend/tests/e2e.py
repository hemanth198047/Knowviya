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

            # reflowed text path
            page.set_viewport_size({"width": 1366, "height": 850})
            page.goto(f"{base}/#/")
            notes = Path(data) / "Notes.txt"
            notes.write_bytes(samples.text())
            page.locator("input[type=file]").set_input_files(str(notes))
            page.get_by_role("link", name="Notes").click()
            drag_select(page, page.locator(".reflow p").nth(1))
            page.get_by_role("toolbar").get_by_role("button", name="Simply").click()
            expect(page.locator(".reflow mark").first).to_be_visible()
            expect(page.locator(".tutor .answer")).to_contain_text("Stub explanation")
            page.screenshot(path=shots / "5-text.png")
            browser.close()
            assert not problems, problems
        print("E2E passed")
    finally:
        server.terminate()
        server.wait()
        ai.shutdown()


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "test-results"))
