"""Immutable model repository and editing workspace."""
import streamlit as st

from cryptolab import __version__
from cryptolab.analysis import analyze_timeframe
from cryptolab.levels import find_zones
from cryptolab.market_context import assess_market
from cryptolab.ui.chart import chart_figure
from cryptolab.ui.models import (
    CATALOG, COMPARISON_DESCRIPTIONS, ModelDraft, analysis_arguments, apply_configuration, configuration, model_fields,
)
from cryptolab.ui.storage import records, save_record

EDITOR_SCOPE = "draft_"


def current_draft():
    return st.session_state.get("oq_model_draft")


def is_dirty():
    draft = current_draft()
    return draft is not None and draft.is_dirty(configuration(EDITOR_SCOPE))


def open_editor(model, version=None):
    config = configuration() if version is None else version["configuration"]
    apply_configuration(config, EDITOR_SCOPE)
    st.session_state.oq_model_draft = ModelDraft(model, config, version["id"] if version else None)


def save_version():
    draft = current_draft()
    config = configuration(EDITOR_SCOPE)
    if not config["timeframes"]:
        raise ValueError("Выберите хотя бы один таймфрейм.")
    version = save_record("models", {"model": draft.model, "configuration": config, "parent_id": draft.parent_id,
                                      "app_version": __version__})
    st.session_state.oq_model_draft = ModelDraft(draft.model, config, version["id"])
    st.session_state.oq_notice = f"Версия {version['id'][:8]} сохранена."
    return version


def _preview(model, config, symbol, tokens):
    st.subheader("Предпросмотр на истории")
    st.caption("Не бэктест · пересчёт черновика на загруженных свечах")
    snapshot = st.session_state.get("oq_market")
    available = snapshot["results"] if snapshot and snapshot["settings"][0] == symbol else {}
    candidates = [tf for tf in config["timeframes"] if tf in available]
    if not candidates:
        st.info("Загрузите структуру в Обзоре для этого инструмента и выбранных таймфреймов.")
        return
    tf = "1h" if "1h" in candidates else candidates[0]
    frame = available[tf]["window"]
    scales, max_extremes, zone_options = analysis_arguments(config)
    result = analyze_timeframe(frame, config["live_window"], scales, max_extremes)
    zones = find_zones(result, tf, **zone_options) if model != "trend" else []
    fig = chart_figure(result, tf, symbol, zones[:8], ("Тренд", "Swing", "Зоны", "Объём"), False, tokens, height=340)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
    st.caption(f"{symbol} · {tf} · {len(frame)} загруженных свечей · {result['direction']}")
    if model == "context":
        preview = assess_market(float(frame["close"].iloc[-1]), result["atr"], result, zones,
                                minimum_quality=config["context_quality"], proximity=config["context_near"],
                                room=config["context_room"], trend_weight=config["context_weight"],
                                location_weight=1 - config["context_weight"])
        st.caption(f"Контекст по одному таймфрейму · {preview['classification']}")


def show_models(symbol, tokens, request_route, start_research):
    versions = records("models")
    draft = current_draft()
    experiments = st.session_state.get("oq_experiments", {})
    if draft is None:
        st.caption("Детекторы и аналитические модели · версионируемые настройки")
        for model, (name, kind, description) in CATALOG.items():
            with st.container(border=True):
                left, right = st.columns([5, 1])
                with left:
                    st.subheader(name)
                    st.caption(f"{kind} · встроенная версия {__version__} · доступна")
                    st.write(description)
                    st.caption("15m · 1h · 4h · 1D")
                    latest_run = next((item for item in reversed(experiments.values()) if item["model"] == model), None)
                    if latest_run:
                        st.caption(f"{latest_run['name']} · {latest_run['status']} · ID {latest_run['id'][:8]}")
                with right:
                    latest = next((version for version in versions if version["model"] == model), None)
                    if st.button("Открыть редактор", key=f"edit_{model}"):
                        open_editor(model, latest)
                        st.rerun()
        with st.expander("Модели и базовые линии Research Lab"):
            st.dataframe([{"Модель": name, "Факторы": description,
                           "Тип": "Базовая линия" if name in {"Always Long", "Always Short", "Momentum"} else "Аналитическая модель",
                           "Версия": __version__, "Статус": "Доступна", "Таймфреймы": "15m, 1h, 4h, 1D"}
                          for name, description in COMPARISON_DESCRIPTIONS.items()], hide_index=True)
        return

    name, kind, description = CATALOG[draft.model]
    st.subheader(name)
    revision = draft.parent_id[:8] if draft.parent_id else f"встроенная {__version__}"
    st.caption(f"{kind} · {revision} · {'Есть несохранённые изменения' if is_dirty() else 'Настройки сохранены'}")
    a, b, c = st.columns([2, 2, 2])
    with a:
        if st.button("К списку моделей"):
            request_route("catalog")
    with b:
        if st.button("Запустить тест"):
            config = configuration(EDITOR_SCOPE)
            if config["timeframes"]:
                start_research(draft.model, (draft.parent_id or __version__) if not is_dirty() else "черновик", config)
            else:
                st.warning("Выберите хотя бы один таймфрейм.")
    with c:
        if st.button("Сохранить версию", type="primary"):
            try:
                save_version()
                st.rerun()
            except (ValueError, OSError) as exc:
                st.error(str(exc))
    params, about, tests, history = st.tabs(["Параметры", "Описание", "Тесты", "Версии"])
    with params, st.container(key="responsive_pair"):
        left, right = st.columns([5, 7], gap="small")
        with left, st.container(border=True, key="editor_params"):
            model_fields(draft.model, EDITOR_SCOPE)
        with right, st.container(border=True, key="editor_preview"):
            _preview(draft.model, configuration(EDITOR_SCOPE), symbol, tokens)
    with about:
        st.write(description)
        st.caption(f"{kind} · Свечи Binance · 15m / 1h / 4h / 1D")
    with tests:
        rows = [{"Эксперимент": item["name"], "Версия": item["model_version"], "Статус": item["status"],
                 "ID": item["id"]} for item in experiments.values() if item["model"] == draft.model]
        if rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info("В этой сессии нет экспериментов для модели.")
    with history:
        history = [item for item in versions if item["model"] == draft.model]
        if not history:
            st.info("Сохраните версию, чтобы зафиксировать точную конфигурацию.")
        for version in history:
            with st.expander(f"{version['id'][:8]} · {version['created_at'][:19]} UTC"):
                st.json(version["configuration"], expanded=False)
                if st.button("Применить к рабочей области", key=f"apply_{version['id']}"):
                    apply_configuration(version["configuration"])
                    st.session_state.setdefault("oq_active_versions", {})[draft.model] = version["id"][:8]
                    st.success("Версия применена. Обновите структуру для нового расчёта.")
                    st.session_state.oq_save_workspace = True
