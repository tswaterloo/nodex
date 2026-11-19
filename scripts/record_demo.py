"""Render the captioned 32-second auction walkthrough from the actual offline demo."""

from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def record(tmp: Path) -> None:
    scenes = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1280, "height": 900}, offline=True)
        page.set_content((DOCS / "index.html").read_text())
        page.screenshot(
            path=DOCS / "replay-preview.png",
            clip={"x": 0, "y": 0, "width": 1280, "height": 705},
        )
        page.evaluate("""() => {
          const cap = document.createElement('div');
          cap.id = 'caption';
          cap.style.cssText = 'position:fixed;bottom:0;left:0;width:100%;background:#142d28;color:#fff;padding:19px 35px;z-index:10;font:600 22px/1.4 system-ui;border-top:3px solid #b3d499';
          document.body.append(cap);
        }""")

        def shot(selector, caption, seconds, scroll=None):
            if scroll:
                page.locator(scroll).evaluate(
                    "e => window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 22)"
                )
            page.evaluate(
                "text => document.getElementById('caption').textContent = text", caption
            )
            focus = page.locator(selector)
            focus.evaluate(
                "e => { e.style.outline = '3px solid #b56432'; e.style.outlineOffset = '3px' }"
            )
            filename = f"scene-{len(scenes)}.png"
            page.screenshot(path=tmp / filename)
            focus.evaluate("e => { e.style.outline = ''; e.style.outlineOffset = '' }")
            scenes.append((filename, seconds))

        shot(
            "#bid",
            "March 2025. Three past summers suggest a maximum bid of $3,553.39.",
            4,
        )
        page.get_by_role("button", name="Submit bid").click()
        page.locator("#priorQuote button").click()
        shot(
            "#priorQuote",
            "The first round cleared at $4,959.63. Try that price as the second bid.",
            5,
            ".deskbar",
        )
        page.get_by_role("button", name="Submit bid").click()
        shot(
            "#tickets",
            "Round 6 cleared at $5,020.99. Both bids missed. The trader stayed flat.",
            4,
            "#audit",
        )
        page.locator("#restart").click()
        page.locator("#weight").fill("10")
        shot(
            "#bid",
            "Replay as a physical buyer. A 10% weight on the costliest days raises the limit to $4,976.28.",
            5,
            ".deskbar",
        )
        page.get_by_role("button", name="Submit bid").click()
        shot(
            "#book",
            "The contract lost $2,594, but the buyer’s ten-day average cost fell from $237 to $73.",
            6,
            ".deskbar",
        )
        page.locator("#bestDay").click()
        shot(
            "#dayCash",
            "July 25 alone returned $686.74 for 1 MW. Inspect the hourly settlement.",
            3,
            ".books",
        )
        page.locator("#hourDetail summary").click()
        shot(
            "#hourMath",
            "At 17:00, congestion paid $191.62 against $194.54 of physical basis.",
            5,
            "#hourDetail",
        )
        browser.close()
    timeline = "".join(
        f"file '{filename}'\nduration {seconds}\n" for filename, seconds in scenes
    )
    timeline += f"file '{scenes[-1][0]}'\n"
    (tmp / "timeline.txt").write_text(timeline)
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "timeline.txt",
            "-vf",
            "fps=24,format=yuv420p",
            "-t",
            "32",
            "-c:v",
            "libx264",
            "-crf",
            "19",
            "-movflags",
            "+faststart",
            str(DOCS / "auction-replay.mp4"),
        ],
        cwd=tmp,
        check=True,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        record(Path(directory))
