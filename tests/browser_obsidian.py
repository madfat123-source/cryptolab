import os
import subprocess
import time
import urllib.request
from pathlib import Path
from tempfile import mkdtemp
from playwright.sync_api import sync_playwright, expect

qa = Path(".cryptolab/qa/obsidian-v0.5").resolve()
qa.mkdir(parents=True, exist_ok=True)
base = "http://127.0.0.1:18503"
state_dir = Path(mkdtemp(dir=qa, prefix="isolated-state-"))
config = dict(os.environ, STREAMLIT_SERVER_HEADLESS="true", STREAMLIT_SERVER_ADDRESS="127.0.0.1",
              STREAMLIT_SERVER_PORT="18503", PIP_DISABLE_PIP_VERSION_CHECK="1",
              CRYPTOLAB_STATE_DIR=str(state_dir))
with (qa / "streamlit.log").open("w") as log:
    proc = subprocess.Popen(["cmd.exe", "/c", "run.bat"], env=config, stdout=log, stderr=log)
    try:
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(60):
            try:
                if client.open(base + "/_stcore/health", timeout=.5).status == 200:
                    print("Streamlit HTTP 200", flush=True)
                    break
            except OSError:
                time.sleep(.5)
        else:
            raise AssertionError("No HTTP health")
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width":1440,"height":900})
            page.set_default_timeout(20000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base)

            def button(name):
                return page.get_by_role("button", name=name, exact=True)

            def header(name):
                expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
                expect(page.get_by_test_id("stException")).to_have_count(0)

            def route(name, heading=None):
                button(name).click()
                header(heading or name)

            def capture(name):
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                assert page.get_by_test_id("stMain").evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
                page.get_by_test_id("stMain").evaluate("(el) => { el.scrollTop = 0; }")
                page.mouse.move(220, 62)
                if name.startswith("overview"):
                    expect(page.locator(".oq-market b")).not_to_have_text("—")
                    expect(page.locator(".st-key-plan_panel")).to_be_visible()
                    expect(page.locator(".st-key-quote_sparkline .js-plotly-plot")).to_be_visible()
                if name.startswith("chart"):
                    expect(page.locator(".st-key-oq_price_plot .js-plotly-plot")).to_be_visible()
                if name.startswith("editor"):
                    expect(button("Сохранить версию")).to_be_visible()
                frame = page.locator(".st-key-shell_header").bounding_box()
                assert round(frame["x"] + frame["width"]) == page.viewport_size["width"]
                page.wait_for_timeout(350)
                page.screenshot(path=str(qa / (name + ".png")), animations="disabled")

            header("Обзор рынка")
            expect(page.locator(".oq-market b")).not_to_have_text("—")
            expect(page.locator(".st-key-quote_sparkline .js-plotly-plot")).to_be_visible()
            button("Обновить структуру").click()
            expect(page.locator(".st-key-scenario_panel").get_by_text("Направление", exact=False).first).to_be_visible(timeout=60000)
            capture("overview-dark-1440")
            route("График")
            plot = page.locator(".st-key-oq_price_plot .js-plotly-plot")
            expect(plot).to_be_visible()
            page.wait_for_function("document.querySelector('.st-key-oq_price_plot .js-plotly-plot')?.data?.some(t => t.type === 'candlestick')")
            assert plot.evaluate("(el) => el.data.some(t => t.type === 'bar')")
            capture("chart-dark-1440")
            expect(button("Полноэкранный график")).to_be_visible()
            button("Полноэкранный график").click()
            page.wait_for_function("document.fullscreenElement !== null")
            page.evaluate("document.exitFullscreen()")
            # Exercise the real Plotly event bridge with a user drag in zoom mode.
            page.locator(".st-key-market_chart .modebar-btn[data-title='Zoom']").click()
            drag = plot.locator(".nsewdrag").first.bounding_box()
            page.mouse.move(drag["x"] + drag["width"]*.24, drag["y"] + drag["height"]*.25)
            page.mouse.down()
            page.mouse.move(drag["x"] + drag["width"]*.73, drag["y"] + drag["height"]*.75, steps=10)
            page.mouse.up()
            page.wait_for_function("document.querySelector('.st-key-oq_price_plot .js-plotly-plot')._fullLayout.xaxis.autorange === false")
            expected_range = plot.evaluate("(el) => el._fullLayout.xaxis.range")
            page.wait_for_timeout(1100)
            route("База знаний")
            route("График")
            expect(plot).to_be_visible()
            actual_range = plot.evaluate("(el) => el._fullLayout.xaxis.range")
            assert actual_range == expected_range, (actual_range, expected_range)
            print("Navigation, real candles, volume, fullscreen, chart range restore", flush=True)

            route("Стратегии и модели")
            button("Открыть редактор").first.click()
            header("Структура тренда")
            expect(button("Сохранить версию")).to_be_visible()
            capture("editor-dark-1440")
            field = page.get_by_role("spinbutton", name="Окно структуры · свечи")
            field.fill("160")
            field.press("Tab")
            expect(page.get_by_text("Есть несохранённые изменения", exact=False)).to_be_visible()
            button("Обзор").click()
            expect(page.get_by_role("dialog").get_by_text("Несохранённые изменения")).to_be_visible()
            button("Остаться в редакторе").click()
            header("Структура тренда")
            button("Сохранить версию").click()
            expect(page.get_by_text("сохранена.", exact=False).last).to_be_visible()
            assert list((state_dir / "models").glob("*.json"))
            button("Запустить тест").click()
            header("Research Lab")
            expect(page.get_by_text("Конфигурация редактора", exact=False)).to_be_visible()
            button("Далее").click()
            button("Далее").click()
            button("Запустить сравнение моделей").click(timeout=20000)
            expect(page.get_by_role("heading", name="Model comparison", exact=True)).to_be_visible(timeout=60000)
            with page.expect_download() as download:
                button("Download experiment configuration").click()
            import json
            cfg = json.loads(Path(download.value.path()).read_text())
            assert cfg["model_configuration"]["live_window"] == 160 and cfg["parameters"]["trend_lookback"] == 160
            with page.expect_download() as download:
                button("Download research observations").click()
            assert "gross_pct" in Path(download.value.path()).read_text().splitlines()[0]
            capture("research-dark-1440")
            page.get_by_role("tab", name="Детектор тренда").click()
            button("Запустить бэктест детектора").click()
            expect(button("Скачать сигналы CSV")).to_be_visible(timeout=45000)
            with page.expect_download() as baseline_download:
                button("Скачать сигналы CSV").click()
            assert "strategy_return_pct" in Path(baseline_download.value.path()).read_text().splitlines()[0]
            route("Рыночный сценарий")
            route("Журнал сделок")
            route("Настройки")
            route("Research Lab")
            expect(page.get_by_role("heading", name="Model comparison", exact=True)).to_be_visible()

            route("Настройки")
            button("Светлая").click()
            page.wait_for_function("getComputedStyle(document.documentElement).getPropertyValue('--oq-background').trim() === '#F5F7FA'")
            drawer_link = page.get_by_role("button", name="?", exact=True).first
            drawer_link.focus()
            page.keyboard.press("Enter")
            expect(page.get_by_role("dialog")).to_be_visible()
            expect(page.get_by_role("dialog")).to_have_css("width", "420px")
            page.keyboard.press("Escape")
            expect(page.get_by_role("dialog")).to_have_count(0)
            expect(drawer_link).to_be_focused()
            print("Help drawer: Enter, Escape, returned focus", flush=True)
            drawer_link.press("Enter")
            button("Открыть статью в базе знаний").click()
            header("База знаний")
            button("Свернуть меню").click()
            expect(page.get_by_test_id("stSidebar")).to_have_css("width", "56px")
            button("Развернуть меню").click()
            expect(page.get_by_test_id("stSidebar")).to_have_css("width", "208px")
            route("Обзор", "Обзор рынка")
            capture("overview-light-1440")
            plan = {"Вход · цена": "100", "Stop Loss · цена": "90", "Take Profit · цена": "120", "Капитал · котируемая валюта": "1000"}
            for name, amount in plan.items():
                control = page.get_by_role("spinbutton", name=name)
                control.fill(amount)
                control.press("Tab")
            button("Сохранить черновик").click()
            expect(page.get_by_text("План сохранён в журнале как черновик.")).to_be_visible()
            route("Журнал сделок")
            expect(page.get_by_text("BTCUSDT · Long ·", exact=False)).to_be_visible()
            route("График")
            expect(page.locator(".st-key-oq_field_chart_tf [role=group]")).to_have_css("background-color", "rgb(245, 247, 250)")
            capture("chart-light-1440")
            route("Стратегии и модели")
            expect(button("Сохранить версию")).to_be_visible()
            expect(page.locator(".st-key-oq_field_draft_live_window [data-testid=stNumberInputContainer]")).to_have_css("background-color", "rgb(245, 247, 250)")
            capture("editor-light-1440")
            page.set_viewport_size({"width":1280,"height":800})
            route("Обзор", "Обзор рынка")
            capture("overview-light-1280")
            route("График")
            capture("chart-light-1280")
            route("Стратегии и модели")
            capture("editor-light-1280")
            page.reload()
            header("Обзор рынка")
            page.wait_for_function("getComputedStyle(document.documentElement).getPropertyValue('--oq-background').trim() === '#F5F7FA'")
            assert not errors, errors
            print("Eight routes, theme persistence, 208/56 px sidebar, both viewports, editor, experiments and CSV/JSON OK", flush=True)
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill.exe", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
