"""CryptoLab entry point and Obsidian Quant navigation."""
from html import escape
import re

import streamlit as st

from cryptolab import __version__
from cryptolab.research_ui import show_research
from cryptolab.ui.chart import show_chart
from cryptolab.ui.detector import show_detector
from cryptolab.ui.editor import is_dirty, save_version, show_models
from cryptolab.ui.knowledge import ARTICLES, show_knowledge
from cryptolab.ui.market import market_snapshot, quote_strip, show_market_tables, show_mini_history, show_plan, show_scenario
from cryptolab.ui.models import TF_WEIGHTS, analysis_arguments, apply_configuration, configuration, model_fields
from cryptolab.ui.parameters import field, parameter, set_value, show_help, value
from cryptolab.ui.storage import preferences, records, save_preferences
from cryptolab.ui.theme import CSS, PALETTES, apply_theme, setup_focus

ROUTES = {
    "overview": ("Обзор", ":material/dashboard:"),
    "chart": ("График", ":material/candlestick_chart:"),
    "models": ("Стратегии и модели", ":material/tune:"),
    "research": ("Research Lab", ":material/science:"),
    "scenario": ("Рыночный сценарий", ":material/timeline:"),
    "journal": ("Журнал сделок", ":material/book:"),
    "knowledge": ("База знаний", ":material/menu_book:"),
    "settings": ("Настройки", ":material/settings:"),
}
parameter("default_risk", "Риск по умолчанию", "float", 1.0, "Начальная доля капитала для нового плана.",
          "Меняет только предлагаемый риск. Сохранённые черновики и результаты не меняются.",
          bounds=(.01, 100., .1), unit="%", article="Trade plan")


def initialize():
    if "oq_preferences" not in st.session_state:
        prefs = preferences()
        st.session_state.oq_preferences = prefs
        st.session_state.oq_route = "overview"
        st.session_state.oq_active_versions = prefs.get("versions", {})
        set_value("pair", prefs.get("pair", "BTCUSDT"))
        set_value("theme", prefs.get("theme", "Dark"))
        set_value("default_risk", prefs.get("default_risk", 1.0))
        apply_configuration(prefs.get("configuration", {}))


def update_preferences(**changes):
    prefs = {**st.session_state.oq_preferences, **changes}
    if prefs != st.session_state.oq_preferences:
        try:
            save_preferences(prefs)
        except OSError as exc:
            st.warning(f"Настройки сохранены только для текущей сессии. {exc}")
        st.session_state.oq_preferences = prefs


def switch_route(route):
    if route == "catalog":
        st.session_state.pop("oq_model_draft", None)
        st.session_state.oq_route = "models"
    else:
        st.session_state.oq_route = route
    st.rerun()


def request_route(route):
    if st.session_state.oq_route == "models" and is_dirty() and route != "models":
        st.session_state.oq_pending = route
    else:
        switch_route(route)


@st.dialog("Несохранённые изменения", dismissible=False)
def leave_editor(route):
    st.write("Сохранить новую версию модели перед переходом?")
    if st.button("Сохранить и перейти", type="primary"):
        try:
            save_version()
        except (OSError, ValueError) as exc:
            st.error(str(exc))
        else:
            st.session_state.pop("oq_pending", None)
            switch_route(route)
    if st.button("Отбросить и перейти"):
        st.session_state.pop("oq_model_draft", None)
        st.session_state.pop("oq_pending", None)
        switch_route(route)
    if st.button("Остаться в редакторе"):
        st.session_state.pop("oq_pending", None)
        st.rerun()


def start_research(model, version, config):
    st.session_state.oq_research_model = {"model": model, "version": version, "configuration": config}
    st.session_state.oq_research_step = 1
    # This explicit action copies the current draft into the test and leaves editing state intact.
    switch_route("research")


def draw_navigation(route, collapsed):
    with st.sidebar:
        st.html('<div class="oq-brand oq-collapsed">◈</div>' if collapsed else
                f'<div class="oq-brand">◈ CryptoLab <small>v{__version__} · Obsidian Quant</small></div>')
        if st.button("Развернуть меню" if collapsed else "Свернуть меню",
                     icon=":material/chevron_right:" if collapsed else ":material/chevron_left:",
                     key="sidebar_toggle", width="stretch"):
            update_preferences(collapsed=not collapsed)
            st.rerun()
        for key, (label, icon) in ROUTES.items():
            if st.button(label, icon=icon, key=f"nav_{key}", width="stretch", help=label,
                         type="primary" if key == route else "secondary"):
                if key != route:
                    request_route(key)


def draw_header(route, symbol, mode):
    with st.container(key="shell_header", horizontal=True, horizontal_alignment="distribute", gap="small"):
        st.html(f'<div class="oq-breadcrumb"><b>CryptoLab v{__version__}</b> / {escape(ROUTES[route][0])}</div>', width="content")
        with st.container(horizontal=True, width="content", gap="small"):
            with st.popover(f"{symbol or 'Инструмент'} · Spot", icon=":material/currency_bitcoin:"):
                field("pair")
                st.caption("Котировка Bybit Spot · свечи Binance Spot")
            if st.button("Светлая" if mode == "Dark" else "Тёмная",
                         icon=":material/light_mode:" if mode == "Dark" else ":material/dark_mode:",
                         key="theme_toggle"):
                requested = "Light" if mode == "Dark" else "Dark"
                set_value("theme", requested)
                update_preferences(theme=requested)
                st.rerun()


def show_settings():
    a, b = st.columns(2)
    with a, st.container(border=True):
        st.subheader("Рабочая область")
        requested = field("theme", ["Dark", "Light"], format_func=lambda theme: "Тёмная" if theme == "Dark" else "Светлая")
        risk = field("default_risk")
        st.caption("Свечи · Binance Spot. Котировки · Bybit Spot. Время данных показано в UTC.")
    with b, st.container(border=True):
        st.subheader("Параметры активной аналитики")
        for model in ("trend", "levels", "context"):
            with st.expander({"trend": "Структура", "levels": "Поддержка и сопротивление", "context": "Рыночный контекст"}[model]):
                model_fields(model)
    if st.button("Сохранить рабочие настройки", type="primary"):
        update_preferences(theme=requested, default_risk=risk, configuration=configuration(),
                           versions=st.session_state.oq_active_versions)
        st.session_state.oq_notice = "Рабочие настройки сохранены."
        st.rerun()


def show_journal():
    drafts = records("plans")
    if not drafts:
        st.info("Черновиков пока нет. Составьте исследовательский план в Обзоре.")
    for draft in drafts:
        with st.expander(f"{draft['symbol']} · {draft['side']} · {draft['created_at'][:19]} UTC"):
            st.caption("Черновик · гипотетический план")
            st.write(f"Вход {draft['entry']:,.2f} · Stop {draft['stop']:,.2f} · Target {draft['target']:,.2f}")
            st.write(f"Номинал {draft['notional']:,.2f} · риск {draft['loss']:,.2f} · чистый R/R {draft['reward_risk']:.2f}")
            st.json(draft, expanded=False)


def main():
    st.set_page_config(page_title=f"CryptoLab v{__version__}", layout="wide", initial_sidebar_state="expanded")
    initialize()
    if requested := st.session_state.pop("oq_requested_route", None):
        request_route(requested)
    prefs = st.session_state.oq_preferences
    mode = prefs.get("theme", "Dark")
    if mode not in PALETTES:
        mode = "Dark"
    collapsed = bool(prefs.get("collapsed"))
    tokens = apply_theme(mode, collapsed, CSS)
    setup_focus()
    route = st.session_state.oq_route
    draw_navigation(route, collapsed)
    raw = value("pair").strip().upper().replace("/", "")
    symbol = raw if re.fullmatch(r"[A-Z0-9]{3,24}", raw) else ""
    draw_header(route, symbol, mode)
    if raw and not symbol:
        st.warning("Некорректный инструмент. Используйте буквы и цифры, например BTCUSDT.")
    if symbol:
        update_preferences(pair=symbol)

    st.title("Обзор рынка" if route == "overview" else ROUTES[route][0])
    config = configuration()
    versions = st.session_state.oq_active_versions
    if route == "overview":
        actions, spacer = st.columns([2, 5])
        with actions:
            if st.button("Открыть график", icon=":material/arrow_outward:"):
                request_route("chart")
        with spacer:
            snapshot = market_snapshot(symbol, config)
        with st.container(border=True, key="quote_panel"):
            if symbol:
                quote, sparkline = st.columns([7, 5], gap="medium", vertical_alignment="center")
                with quote:
                    quote_strip(symbol)
                with sparkline:
                    show_mini_history(symbol, tokens)
            else:
                st.info("Выберите инструмент в верхней панели.")
        with st.container(key="responsive_pair"):
            left, right = st.columns([7, 5], gap="small")
            with left, st.container(border=True, key="scenario_panel"):
                st.subheader("Рыночный сценарий")
                show_scenario(snapshot, config, versions)
                if st.button("Подробнее о сценарии"):
                    request_route("scenario")
            with right, st.container(border=True, key="plan_panel"):
                show_plan(symbol, prefs.get("default_risk", 1.0))
        experiments = st.session_state.get("oq_experiments", {})
        if experiments:
            latest = next(reversed(experiments.values()))
            st.caption(f"Последний эксперимент · {latest['name']} · {latest['status']}")
    elif route == "chart":
        snapshot = market_snapshot(symbol, config)
        if snapshot:
            tf = show_chart(snapshot, symbol, tokens)
            show_market_tables(snapshot, tf, symbol)
    elif route == "scenario":
        snapshot = market_snapshot(symbol, config)
        with st.container(border=True):
            show_scenario(snapshot, config, versions, value("chart_tf"))
    elif route == "models":
        show_models(symbol, tokens, request_route, start_research)
    elif route == "research":
        profile = st.session_state.get("oq_research_model")
        scales, max_extremes, zone_options = analysis_arguments(profile["configuration"] if profile else config)
        comparison, detector = st.tabs(["Эксперименты", "Детектор тренда"])
        with comparison:
            show_research(symbol, TF_WEIGHTS, scales, max_extremes, zone_options, tokens)
        with detector:
            show_detector(symbol, scales, max_extremes, tokens)
    elif route == "journal":
        show_journal()
    elif route == "knowledge":
        show_knowledge()
    else:
        show_settings()

    if st.session_state.pop("oq_save_workspace", False):
        update_preferences(configuration=configuration(), versions=st.session_state.oq_active_versions)
    if notice := st.session_state.pop("oq_notice", None):
        st.success(notice)
    if pending := st.session_state.get("oq_pending"):
        st.session_state.pop("oq_open_help", None)
        leave_editor(pending)
    elif context := st.session_state.pop("oq_open_help", None):
        show_help(*context, ARTICLES)


if __name__ == "__main__":
    main()
