"""Check the built dashboard's layout at the screen sizes people use.

Opens both tabs (and the phone menu, where it shows) at 27 phone, tablet and
laptop sizes, then at every width from 280 to 1600px in 20px steps, so sizes
not on the list (a Surface Pro at 960px, say) are covered too, then every
drug's MIC and zone diameter charts at the narrowest phone widths, hovering
each bar and the Overview chart at the narrowest. Fails if
anything runs off the side of the screen, text is cut off or runs into other
text or a picture, or the MIC chart ends up below the drug table.
It checks the layout, not the content: the deploy runs it on the release build.

    make screens                              # builds, serves and checks, in Chrome's engine
    make screens BROWSERS="chromium webkit"   # also Safari's engine, as on iPhones
    uv run --with playwright python tests/screens.py --url https://dashboard.resistancedb.org/

Not collected by pytest (no test_ prefix): it needs a browser, so it runs
from the Makefile and in the deploy workflow, before the site is published.
"""
from __future__ import annotations

import argparse
import contextlib
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

# Name, CSS width and height, pixel ratio. Current best-sellers first, then
# older and unusual sizes (the narrowest phones, foldables, phones on their
# side, tablets, laptops). Width is what matters for the layout.
DEVICES = [
    ("iPhone 15 / 16", 393, 852, 3),
    ("iPhone 16 Pro", 402, 874, 3),
    ("iPhone 16 Plus", 430, 932, 3),
    ("iPhone 16 Pro Max", 440, 956, 3),
    ("Galaxy S24 / S25", 360, 780, 3),
    ("Galaxy S24 Ultra", 384, 824, 3.75),
    ("Galaxy A15 / A35", 384, 854, 2.8),
    ("Pixel 8 / 9", 412, 915, 2.6),
    ("iPhone 14", 390, 844, 3),
    ("iPhone 13 mini", 375, 812, 3),
    ("iPhone 11", 414, 896, 2),
    ("iPhone SE / 8", 375, 667, 2),
    ("iPhone SE (1st)", 320, 568, 2),
    ("Galaxy S8", 360, 740, 3),
    ("Galaxy A55", 360, 800, 3),
    ("Galaxy Z Flip", 360, 880, 3),
    ("Galaxy Fold (folded)", 280, 653, 3),
    ("Galaxy Z Fold (open)", 690, 880, 2.6),
    ("iPhone SE landscape", 667, 375, 2),
    ("iPhone 16 landscape", 852, 393, 3),
    ("Pixel 8 landscape", 915, 412, 2.6),
    ("Pro Max landscape", 932, 430, 3),
    ("iPad mini", 768, 1024, 2),
    ("iPad Air", 820, 1180, 2),
    ("iPad landscape", 1024, 768, 2),
    ("Laptop 1280", 1280, 800, 1),
    ("Laptop 1440", 1440, 900, 2),
]
PAGES = [("overview", ""), ("resistance", "?tab=resistance")]
# Every width in between, so no size falls through the gaps in the list.
SWEEP = range(280, 1601, 20)
# Every drug's charts (MIC and zone diameter) and the chart tooltips at the
# narrowest phone widths, where labels and tooltips run out of room first.
DRUG_WIDTHS = (280, 320, 393)

# Runs in the page; returns what is wrong with the layout as it stands.
CHECK = """() => {
  const vw = document.documentElement.clientWidth;
  const label = (el) => `${el.tagName.toLowerCase()}.${el.className || ''} "${(el.textContent || '').trim().slice(0, 30)}"`;
  const scrollsSideways = (el) => {
    for (let p = el.parentElement; p; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (/(auto|scroll)/.test(s.overflowX) && p.scrollWidth > p.clientWidth) return true;
    }
    return false;
  };
  const problems = [];
  if (document.documentElement.scrollWidth > vw + 1) problems.push(`page is ${document.documentElement.scrollWidth}px wide on a ${vw}px screen`);
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (!r.width || !r.height || cs.visibility === 'hidden') continue;
    // Off the side of the screen, unless inside a box meant to scroll sideways.
    if ((r.right > vw + 1 || r.left < -1) && !scrollsSideways(el)) problems.push(`off screen: ${label(el)} (${Math.round(r.left)} to ${Math.round(r.right)})`);
    // Text cut off by its own box.
    if (!el.children.length && /(hidden|clip)/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 1) problems.push(`cut off: ${label(el)}`);
  }
  // Text running into other text or a picture: a column too narrow for what is in it.
  const boxes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement;
    if (!n.textContent.trim() || getComputedStyle(el).visibility === 'hidden') continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    for (const r of range.getClientRects()) if (r.width > 1 && r.height > 1) boxes.push({ el, r });
  }
  for (const img of document.querySelectorAll('img')) {
    const r = img.getBoundingClientRect();
    if (r.width && r.height) boxes.push({ el: img, r });
  }
  const menu = (el) => Boolean(el.closest('.site-menu-panel')); // the open menu covers the page on purpose
  const seen = new Set();
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      if (a.el === b.el || menu(a.el) !== menu(b.el)) continue;
      const x = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
      const y = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      // More than a sliver: glyph boxes of neighbouring lines may touch.
      if (x > 2 && y > 0.25 * Math.min(a.r.height, b.r.height)) {
        const text = `overlap: ${label(a.el)} and ${label(b.el)}`;
        if (!seen.has(text)) { seen.add(text); problems.push(text); }
      }
    }
  }
  const ticks = [...document.querySelectorAll('.tick-x')].map((t) => t.getBoundingClientRect()).filter((r) => r.width);
  if (ticks.some((a, i) => ticks.slice(i + 1).some((b) => a.right > b.left + 1 && b.right > a.left + 1 && a.bottom > b.top && b.bottom > a.top)))
    problems.push('axis labels overlap');
  const chart = document.querySelector('.mic-detail'), table = document.querySelector('.mic-table-wrap');
  if (chart && table && chart.getBoundingClientRect().top > table.getBoundingClientRect().top + 1)
    problems.push('MIC chart is below the drug table');
  return problems;
}"""


def check(url: str, browsers: list[str], shots: Path | None) -> int:
    failed = 0
    with sync_playwright() as p:
        for engine in browsers:
            browser = getattr(p, engine).launch()
            print(f"{engine} {browser.version}")
            for name, w, h, ratio in DEVICES:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=ratio,
                                          is_mobile=w < 1100, has_touch=w < 1100)
                page = ctx.new_page()
                views = [(view, query) for view, query in PAGES] + [("menu", "")]
                for view, query in views:
                    page.goto(url + query, wait_until="networkidle")
                    if view == "menu":
                        if not page.locator(".site-menu summary").is_visible():
                            continue
                        page.click(".site-menu summary")
                    page.wait_for_timeout(300)
                    problems = page.evaluate(CHECK)
                    if shots:
                        slug = "".join(c if c.isalnum() else "_" for c in f"{engine}-{name}-{view}")
                        page.screenshot(path=shots / f"{slug}.png", full_page=view != "menu")
                    print(f"  {'FAIL' if problems else 'ok  '} {name:22} {w}x{h:<5} {view}")
                    for problem in problems[:8]:
                        print(f"         {problem}")
                    failed += bool(problems)
                ctx.close()
            # Every width in between, as a desktop browser window would be.
            page = browser.new_page()
            sweep_failed = 0
            for w in SWEEP:
                page.set_viewport_size({"width": w, "height": 900})
                for view, query in PAGES:
                    page.goto(url + query, wait_until="networkidle")
                    page.wait_for_timeout(150)
                    problems = page.evaluate(CHECK)
                    if problems:
                        print(f"  FAIL {'width ' + str(w):22} {view}")
                        for problem in problems[:8]:
                            print(f"         {problem}")
                    sweep_failed += bool(problems)
            print(f"  {'FAIL' if sweep_failed else 'ok  '} every width {SWEEP.start}-{SWEEP.stop - 1}px, both tabs")
            failed += sweep_failed
            failed += check_drugs(page)
            page.close()
            browser.close()
    print(f"{failed} problem view(s)" if failed else "All views fit.")
    return 1 if failed else 0


# Runs in the page while a chart is hovered: is its tooltip on the screen?
TOOLTIP = """() => {
  const vw = document.documentElement.clientWidth;
  const problems = [];
  for (const t of document.querySelectorAll('.tooltip')) {
    const r = t.getBoundingClientRect();
    if (r.left < -1 || r.right > vw + 1) problems.push(`tooltip off screen (${Math.round(r.left)} to ${Math.round(r.right)}): "${t.textContent.slice(0, 40)}"`);
  }
  if (document.documentElement.scrollWidth > vw + 1) problems.push('the tooltip makes the page scroll sideways');
  return problems;
}"""


def hover_problems(page, targets) -> list[str]:
    """Hover each target (a locator, or an x fraction across the Overview chart) and check the tooltip."""
    found = []
    for target in targets:
        if isinstance(target, float):
            box = page.locator(".chart-hover").first.bounding_box()
            page.mouse.move(box["x"] + target * box["width"], box["y"] + box["height"] / 2)
        else:
            target.hover()
        found += [p for p in page.evaluate(TOOLTIP) if p not in found]
    page.mouse.move(0, 0)
    return found


def check_drugs(page) -> int:
    """Every drug's charts (MIC and zone diameter), each bar's tooltip, and the
    Overview chart's tooltips, at the narrowest widths."""
    failed = 0
    for w in DRUG_WIDTHS:
        page.set_viewport_size({"width": w, "height": 900})
        page.goto(page.url.split("?")[0], wait_until="networkidle")
        hover = w == DRUG_WIDTHS[0]  # tooltips: the narrowest width is the hardest
        problems = hover_problems(page, [i / 20 for i in range(21)]) if hover else []
        if problems:
            print(f"  FAIL {'width ' + str(w):22} overview chart tooltips")
            for problem in problems[:8]:
                print(f"         {problem}")
        failed += bool(problems)
        page.goto(page.url.split("?")[0] + "?tab=resistance", wait_until="networkidle")
        drugs = page.locator("tr.mic-row button.mic-drug")
        for i in range(drugs.count()):
            drugs.nth(i).click()
            switch = page.locator(".segmented button")
            for k in range(max(switch.count(), 1)):
                if switch.count():
                    switch.nth(k).click()
                page.wait_for_timeout(50)
                problems = page.evaluate(CHECK)
                slots = page.locator(".mic-slot")
                problems += hover_problems(page, [slots.nth(j) for j in range(slots.count())]) if hover else []
                if problems:
                    view = switch.nth(k).inner_text() if switch.count() else "chart"
                    print(f"  FAIL {'width ' + str(w):22} {drugs.nth(i).inner_text()} {view}")
                    for problem in problems[:8]:
                        print(f"         {problem}")
                failed += bool(problems)
    print(f"  {'FAIL' if failed else 'ok  '} every drug's charts at {', '.join(map(str, DRUG_WIDTHS))}px, "
          f"tooltips at {DRUG_WIDTHS[0]}px")
    return failed


@contextlib.contextmanager
def preview(port: int):
    """Serve web/dist with `vite preview` for the length of the check."""
    web = Path(__file__).resolve().parent.parent / "web"
    if not (web / "dist" / "index.html").exists():
        sys.exit("web/dist is missing: run `make build` first")
    server = subprocess.Popen(["npx", "vite", "preview", "--port", str(port), "--strictPort"], cwd=web,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}/"
    try:
        for _ in range(60):
            with contextlib.suppress(OSError):
                urllib.request.urlopen(url, timeout=1)
                break
            time.sleep(0.5)
        else:
            sys.exit(f"vite preview did not start on port {port}")
        yield url
    finally:
        server.terminate()
        server.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", help="check this site instead of serving web/dist")
    parser.add_argument("--browsers", default="chromium", help='"chromium", "webkit" or both, space-separated')
    parser.add_argument("--shots", type=Path, help="also save a screenshot of each view in this folder")
    parser.add_argument("--port", type=int, default=4174)
    args = parser.parse_args()
    browsers = args.browsers.split()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    if args.url:
        return check(args.url, browsers, args.shots)
    with preview(args.port) as url:
        return check(url, browsers, args.shots)


if __name__ == "__main__":
    sys.exit(main())
