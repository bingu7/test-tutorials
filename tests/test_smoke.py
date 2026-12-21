"""自写 JS 的行为级冒烟测试（P1-3）。

覆盖 5 个最容易坏、且 `node --check` 查不出来的交互：
  1. 首页加载无 console error
  2. 测验点选项 + 提交 → 对错反馈出现
  3. 测验结果写入 learning-progress 的 localStorage
  4. 在线编程练习场能懒加载 pyodide 并跑出判分结果
  5. 搜索框输入能出结果

前置：先 `mkdocs build --strict`（并跑 `_slim_search_index.py`，可选）。
本地没有 Playwright 浏览器时：`python -m playwright install chromium`，或设置
`PW_CHANNEL=chrome` 用系统 Chrome。
用法：`python -m pytest tests/test_smoke.py -q`
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import threading
import urllib.parse
from pathlib import Path

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
SITE = Path(os.environ.get("SITE_DIR", str(ROOT / "site"))).resolve()


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # noqa: D401 - 静音访问日志
        pass


@pytest.fixture(scope="session")
def site_url():
    if not (SITE / "index.html").is_file():
        pytest.skip(f"未找到构建产物 {SITE}/index.html，请先 mkdocs build")
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(SITE))
    )
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        channel = os.environ.get("PW_CHANNEL")
        kwargs = {"headless": True}
        if channel:
            kwargs["channel"] = channel
        browser = pw.chromium.launch(**kwargs)
        yield browser
        browser.close()


@pytest.fixture
def page(browser, site_url):
    ctx = browser.new_context(viewport={"width": 1400, "height": 900})

    # CI 能访问外网，但外站响应不可控：giscus 对没有 Discussion 的测验页会 404，
    # api.github.com 的 release 请求在离线/CI 里也会 404。这些不属于本站行为，
    # 统一用空 200 打桩，保证「无 console error」断言看的是本站自己的 JS。
    def _stub_external(route):
        if route.request.url.startswith(site_url):
            route.continue_()
        else:
            route.fulfill(status=200, content_type="application/javascript", body="")

    ctx.route("**/*", _stub_external)
    p = ctx.new_page()
    yield p
    ctx.close()


def _watch_errors(page):
    errors: list[str] = []
    page.on(
        "console",
        lambda m: errors.append(f"console.{m.type}: {m.text} @ {m.location.get('url', '')}")
        if m.type == "error"
        else None,
    )
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    return errors


def _url(site_url: str, rel: str) -> str:
    return site_url + "/" + urllib.parse.quote(rel)


def test_homepage_has_no_console_error(page, site_url):
    errors = _watch_errors(page)
    page.goto(site_url + "/", wait_until="load")
    expect(page.locator("h1")).to_have_count(1)
    assert "软件测试" in page.title()
    page.wait_for_timeout(500)
    assert errors == [], errors


def test_quiz_shows_answer_feedback(page, site_url):
    errors = _watch_errors(page)
    page.goto(_url(site_url, "基础理论/Python基础测验/"), wait_until="load")
    expect(page.locator(".quiz-item").first).to_be_visible(timeout=15000)
    total = page.locator(".quiz-item").count()
    assert total > 0

    page.locator(".quiz-option").first.click()
    assert page.locator(".quiz-item input[type=radio]:checked").count() == 1
    page.locator(".quiz-submit").first.click()

    expect(page.locator(".quiz-score")).to_be_visible(timeout=10000)
    assert "得分" in page.locator(".quiz-score").first.inner_text()
    assert page.locator(".quiz-option.correct").count() >= total
    assert page.locator(".quiz-explanation.show").count() == total
    assert errors == [], errors


def test_quiz_result_persists_to_progress_storage(page, site_url):
    page.goto(_url(site_url, "基础理论/Python基础测验/"), wait_until="load")
    expect(page.locator(".quiz-item").first).to_be_visible(timeout=15000)
    total = page.locator(".quiz-item").count()

    page.locator(".quiz-option").first.click()
    page.locator(".quiz-submit").first.click()
    expect(page.locator(".quiz-score")).to_be_visible(timeout=10000)

    raw = page.evaluate("() => localStorage.getItem('learning-progress-2.0')")
    assert raw, "learning-progress localStorage 为空"
    state = json.loads(raw)
    assert state.get("quiz"), state.keys()
    rec = next(iter(state["quiz"].values()))
    assert rec["total"] == total
    assert "score" in rec and "percentage" in rec


def test_codelab_loads_pyodide_and_judges(page, site_url):
    errors = _watch_errors(page)
    page.goto(_url(site_url, "学习中心/在线编程练习场/"), wait_until="load")
    expect(page.locator(".codelab-run").first).to_be_visible(timeout=15000)

    page.locator(".codelab-run").first.click()
    page.wait_for_function("() => window.__pyodideReady !== undefined", timeout=120000)
    ok = page.evaluate("() => window.__pyodideReady.then(py => !!py && typeof py.runPython === 'function')")
    assert ok is True

    expect(page.locator(".codelab-result").first).to_be_visible(timeout=120000)
    assert "通过" in page.locator(".codelab-result").first.inner_text()
    assert errors == [], errors


def test_search_returns_results(page, site_url):
    errors = _watch_errors(page)
    page.goto(site_url + "/", wait_until="load")
    box = page.locator(".md-search__input").first
    box.click()
    # 必须逐字输入：Material 的搜索监听 keyup，直接 fill() 不触发结果
    box.press_sequentially("Python", delay=20)
    page.wait_for_selector(".md-search-result__item", timeout=15000)
    assert page.locator(".md-search-result__item").count() >= 1
    assert "符合条件" in page.locator(".md-search-result").first.inner_text()
    assert errors == [], errors
