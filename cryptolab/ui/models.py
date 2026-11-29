"""Model catalog and mapping from input schema to existing analytics arguments."""
from dataclasses import dataclass

import streamlit as st

from cryptolab.analysis import DEFAULT_SCALES
from cryptolab.levels import QUALITY_WEIGHTS
from cryptolab.research import MODELS
from cryptolab.ui.parameters import field, set_value, value

TF_WEIGHTS = {"15m": .5, "1h": 1., "4h": 1.5, "1d": 2.}
CATALOG = {
    "trend": ("Структура тренда", "Детектор", "Подтверждённые HH/HL и LH/LL, ATR и согласие масштабов."),
    "levels": ("Поддержка и сопротивление", "Аналитическая модель", "Кластеры подтверждённых экстремумов, касания и реакции."),
    "context": ("Рыночный контекст", "Аналитическая модель", "Направление, положение относительно зон и наличие пространства."),
}
LEVEL_FIELDS = ("cluster", "atr_width", "pct_width", "quality_reaction", "half_life", "touches", "custom_weights",
                *(f"weight_{name}" for name in QUALITY_WEIGHTS))
TREND_FIELDS = ("live_window", "timeframes", "max_extremes",
                *(f"{name}_{key}" for name in DEFAULT_SCALES for key in ("left", "right", "weight")))
CONTEXT_FIELDS = ("context_quality", "context_near", "context_room", "context_weight")
CONFIG_FIELDS = (*TREND_FIELDS, *LEVEL_FIELDS, *CONTEXT_FIELDS)


def configuration(scope="") -> dict:
    config = {key: value(key, scope) for key in CONFIG_FIELDS}
    config["timeframes"] = list(config["timeframes"])
    return config


def apply_configuration(config, scope=""):
    for key in CONFIG_FIELDS:
        if key in config:
            set_value(key, config[key], scope)


def analysis_arguments(config):
    scales = {name: {key: config[f"{name}_{key}"] for key in ("left", "right", "weight")} for name in DEFAULT_SCALES}
    method = config["cluster"]
    zones = {
        "method": method, "tolerance": config["atr_width" if method == "ATR" else "pct_width"],
        "reaction_horizon": config["quality_reaction"], "half_life": config["half_life"],
        "minimum_touches": config["touches"],
    }
    if config["custom_weights"]:
        zones["weights"] = {name: config[f"weight_{name}"] for name in QUALITY_WEIGHTS}
    return scales, config["max_extremes"], zones


def model_fields(model, scope=""):
    if model == "trend":
        c1, c2 = st.columns(2)
        with c1:
            field("live_window", scope=scope)
        with c2:
            field("max_extremes", scope=scope)
        field("timeframes", list(TF_WEIGHTS), scope=scope)
        for name in DEFAULT_SCALES:
            with st.expander(f"{name} pivots", expanded=name == "Swing"):
                for key in ("left", "right", "weight"):
                    field(f"{name}_{key}", scope=scope)
    elif model == "levels":
        method = field("cluster", ["ATR", "Percentage"], scope=scope)
        field("atr_width" if method == "ATR" else "pct_width", scope=scope)
        for key in ("quality_reaction", "half_life", "touches"):
            field(key, scope=scope)
        if field("custom_weights", scope=scope):
            for name in QUALITY_WEIGHTS:
                field(f"weight_{name}", scope=scope)
    else:
        for key in CONTEXT_FIELDS:
            field(key, scope=scope)


@dataclass(frozen=True)
class ModelDraft:
    model: str
    base: dict
    parent_id: str | None = None

    def is_dirty(self, config):
        return self.base != config


COMPARISON_DESCRIPTIONS = dict(zip(MODELS, [
    "Базовый детектор подтверждённой структуры.",
    "Расположение относительно зон без требования к тренду.",
    "Направление должно согласоваться с расположением.",
    "Дополнительно фильтрует зоны по значимости.",
    "Дополнительно оценивает рыночный контекст и доступность других интервалов.",
    "Гипотетический Long на каждой точке сетки.",
    "Гипотетический Short на каждой точке сетки.",
    "Знак изменения цены за выбранный горизонт.",
]))
