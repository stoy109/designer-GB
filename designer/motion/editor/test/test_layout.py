#!/usr/bin/env python3
"""Layout checks: one-row top bar, no overflow, Music track timeline."""

from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EDITOR = os.path.dirname(HERE)

VIEWPORTS = ((1024, 640), (1365, 620), (1280, 720), (1920, 1080))


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def measure(page) -> dict:
    return page.evaluate(
        """() => {
          const top = document.querySelector('.top');
          const music = document.getElementById('music');
          const overview = document.getElementById('overview');
          const loader = document.getElementById('loader');
          const overflow = [];
          document.querySelectorAll('body *').forEach((el) => {
            if (el.closest('.menu') || el.closest('#loader') || el.closest('dialog') || el.classList.contains('skip')) return;
            const style = getComputedStyle(el);
            if (style.display === 'none' || style.visibility === 'hidden') return;
            const r = el.getBoundingClientRect();
            if (r.width < 1 || r.height < 1) return;
            if (r.right > window.innerWidth + 1 || r.left < -1) overflow.push(el.id || el.className || el.tagName);
          });
          const topKids = [...top.children].filter((el) => {
            const r = el.getBoundingClientRect();
            return !el.hidden && getComputedStyle(el).display !== 'none' && r.height > 4 && r.width > 4;
          });
          const tops = topKids.map((el) => Math.round(el.getBoundingClientRect().top));
          const musicBox = music ? music.getBoundingClientRect() : {height: 0, width: 0};
          const overlap = [];
          const inspect = document.querySelector('.inspect');
          const side = document.querySelector('.filters');
          if (music && inspect && side) {
            const a = music.getBoundingClientRect();
            const b = inspect.getBoundingClientRect();
            const c = side.getBoundingClientRect();
            if (a.right > b.left + 1) overlap.push('music/inspector');
            if (c.right > a.left + 1) overlap.push('tracks/music');
          }
          return {
            topH: Math.round(top.getBoundingClientRect().height),
            topWrap: tops.length ? Math.max(...tops) - Math.min(...tops) > 8 : false,
            overflow,
            overlap,
            musicH: Math.round(musicBox.height),
            musicW: Math.round(musicBox.width),
            overviewBottom: overview ? Math.round(overview.getBoundingClientRect().bottom) : 0,
            loaderHidden: loader.classList.contains('is-hidden') || getComputedStyle(loader).display === 'none',
            status: (document.getElementById('status') || {}).textContent || '',
            docW: document.documentElement.scrollWidth,
            winW: window.innerWidth,
            hasLayerTabs: !!document.getElementById('layer-tabs'),
            hasMania: !!document.getElementById('mania'),
            chartProps: !!document.getElementById('chart-props'),
            emptyCard: !!(document.getElementById('music-empty') && !document.getElementById('music-empty').hidden),
            trackSide: !!(document.getElementById('track-side') && document.getElementById('track-side').children.length),
          };
        }"""
    )


def check_page(page, loaded: bool, label: str) -> None:
    data = measure(page)
    if data["topH"] > 48:
        fail(f"{label}: top bar height {data['topH']} is more than one row")
    if data["topWrap"]:
        fail(f"{label}: top bar wrapped")
    if data["docW"] > data["winW"] + 1:
        fail(f"{label}: document overflows horizontally ({data['docW']} > {data['winW']})")
    if data["overflow"]:
        fail(f"{label}: elements overflow horizontally: {data['overflow'][:8]}")
    if data["overlap"]:
        fail(f"{label}: panes overlap: {data['overlap']}")
    if data["hasLayerTabs"] or data["hasMania"] or data["chartProps"]:
        fail(f"{label}: leftover Music chrome is still in the page")
    if loaded:
        if not data["loaderHidden"]:
            fail(f"{label}: route chooser still visible after load")
        if "Server project not loaded" in data["status"]:
            fail(f"{label}: status still says server project not loaded")
        if data["musicH"] < 180:
            fail(f"{label}: music timeline too short ({data['musicH']}px)")
        if data["musicW"] < 240:
            fail(f"{label}: music timeline too narrow ({data['musicW']}px)")
        if not data["trackSide"]:
            fail(f"{label}: track headers missing")
    elif data["loaderHidden"]:
        fail(f"{label}: route chooser hidden with no project")


def run_browser(browser_name: str, loaded_url: str, empty_url: str, shots: str | None) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        launcher = p.firefox if browser_name == "firefox" else p.chromium
        browser = launcher.launch()
        try:
            for width, height in VIEWPORTS:
                for loaded, url in ((False, empty_url), (True, loaded_url)):
                    page = browser.new_page(viewport={"width": width, "height": height})
                    page.goto(url, wait_until="load")
                    if loaded:
                        page.wait_for_function("() => window.__editor && window.__editor.state.amap && document.getElementById('loader').classList.contains('is-hidden')", timeout=15000)
                        page.wait_for_timeout(250)
                    else:
                        page.wait_for_selector("#loader")
                    label = f"{browser_name} {width}x{height} {'loaded' if loaded else 'empty'}"
                    check_page(page, loaded, label)
                    if shots:
                        os.makedirs(shots, exist_ok=True)
                        name = f"{browser_name}_{width}x{height}_{'loaded' if loaded else 'empty'}.png"
                        page.screenshot(path=os.path.join(shots, name), full_page=False)
                    page.close()
            page = browser.new_page(viewport={"width": 1024, "height": 640})
            page.goto(loaded_url, wait_until="load")
            page.wait_for_function("() => window.__editor && window.__editor.state.amap && document.getElementById('loader').classList.contains('is-hidden')", timeout=15000)
            page.wait_for_timeout(250)
            check_page(page, True, f"{browser_name} 1024x640 150%-equivalent")
            if shots:
                page.screenshot(path=os.path.join(shots, f"{browser_name}_1024x640_loaded.png"), full_page=False)
            page.close()
        finally:
            browser.close()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Check editor layout at short and wide viewports.")
    p.add_argument("--loaded-url", default=os.environ.get("EDITOR_LAYOUT_URL", ""), help="editor URL with a project loaded")
    p.add_argument("--empty-url", default=os.environ.get("EDITOR_EMPTY_URL", ""), help="editor URL with no project")
    p.add_argument("--shots", default=os.environ.get("EDITOR_LAYOUT_SHOTS", ""), help="optional screenshot directory")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    loaded = args.loaded_url
    empty = args.empty_url
    shots = args.shots or None
    if not loaded or not empty:
        fail("set --loaded-url/--empty-url or EDITOR_LAYOUT_URL and EDITOR_EMPTY_URL")
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("layout tests: skipped (playwright missing)")
        return
    browsers = os.environ.get("EDITOR_LAYOUT_BROWSERS", "chromium,firefox").split(",")
    for name in browsers:
        name = name.strip()
        if name:
            run_browser(name, loaded, empty, shots)
    print("layout tests: ok")


if __name__ == "__main__":
    main()
