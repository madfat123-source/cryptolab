"""Parameter specifications and a shared keyboard-operable contextual drawer."""
from dataclasses import dataclass
from typing import Any

import streamlit as st


@dataclass(frozen=True)
class Parameter:
    id: str
    label: str
    kind: str
    default: Any
    minimum: float | None
    maximum: float | None
    step: float | None
    unit: str
    summary: str
    explanation: str
    increase: str = ""
    decrease: str = ""
    example: str = ""
    limits: str = ""
    article: str = "Trend structure"


PARAMETERS: dict[str, Parameter] = {}


def parameter(id, label, kind, default, summary, explanation, *, bounds=(None, None, None),
              unit="", increase="", decrease="", example="", limits="", article="Trend structure"):
    PARAMETERS[id] = Parameter(id, label, kind, default, *bounds, unit, summary, explanation,
                               increase, decrease, example, limits, article)


parameter("pair", "Инструмент", "text", "BTCUSDT", "Спотовый символ, например BTCUSDT.",
          "Пара Binance для свечей и Bybit для котировки. Ввод принимается латиницей без разделителя.",
          example="BTCUSDT — биткоин с расчётом в USDT.", article="Candle timestamps")
parameter("timeframes", "Таймфреймы структуры", "multi", ("15m", "1h", "4h", "1d"),
          "Закрытые свечи, участвующие в сравнении структуры.",
          "Оценки направлений объединяются с весами 0,5 / 1 / 1,5 / 2 для 15m / 1h / 4h / 1d.")
parameter("live_window", "Окно структуры", "int", 150, "Число свечей в локальном анализе.",
          "На последних N свечах заново находятся экстремумы и рассчитывается ATR.",
          bounds=(50, 500, 1), unit="свечи", increase="Меньше чувствительность к локальному шуму.",
          decrease="Быстрее смена структуры и меньше статистики.", example="150 свечей 1h — примерно 150 часов.")
parameter("max_extremes", "Последние максимумы и минимумы", "int", 5,
          "Лимит экстремумов каждого типа на масштаб.", "В сравнении HH/HL участвуют последние N максимумов и N минимумов.",
          bounds=(3, 8, 1), unit="экстремумы", increase="Больше старых сравнений.",
          decrease="Больше вес последних сравнений.")
for name, neighbors, weight in (("Micro", 2, 1.0), ("Swing", 5, 2.0), ("Macro", 10, 3.0)):
    for side, description in (("left", "Слева"), ("right", "Справа")):
        parameter(f"{name}_{side}", f"{description} · {name}", "int", neighbors, "Соседи для подтверждения pivot.",
                  "Максимум или минимум должен быть уникальным в полном окне соседей. Правые свечи должны успеть закрыться.",
                  bounds=(1, 30, 1), unit="свечи", increase="Меньше экстремумов; справа также растёт задержка.",
                  decrease="Больше локальных экстремумов.", article="Confirmed pivots")
    parameter(f"{name}_weight", f"Вес · {name}", "float", weight, "Вклад масштаба в тренд.",
              "Вес умножает направленную оценку масштаба; сумма весов нормирует результат.",
              bounds=(0.0, 5.0, 0.5), increase="Направление этого масштаба сильнее влияет на итог.",
              decrease="При нуле вклад отключается.")
parameter("cluster", "Кластеризация", "select", "ATR", "Единица допустимой ширины зоны.",
          "ATR адаптируется к волатильности, Percentage берёт долю минимальной цены кластера.", article="Price zones")

def number(id, label, default, bounds, unit, summary, explanation, article, **details):
    parameter(id, label, "int" if isinstance(default, int) else "float", default, summary, explanation,
              bounds=bounds, unit=unit, article=article, **details)


for id, label, default, bounds, unit, summary, explanation, article in [
    ("atr_width", "Ширина зоны по ATR", .5, (.1, 3., .1), "ATR", "Максимальная ширина кластера.",
     "От якорной цены допускается диапазон ATR × множитель.", "Price zones"),
    ("pct_width", "Ширина зоны в процентах", .5, (.05, 3., .05), "%", "Максимальная относительная ширина.",
     "От якорной цены допускается диапазон цена × процент / 100.", "Price zones"),
    ("quality_reaction", "Горизонт реакции зоны", 10, (1, 100, 1), "свечи", "Окно оценки реакции после касания.",
     "В качество зоны входят только реакции с полностью завершившимся окном.", "Price zones"),
    ("half_life", "Полураспад давности", 50, (1, 500, 1), "свечи", "Через столько свечей вес касания уменьшается вдвое.",
     "Вклад давности равен 100 × 2 в степени −возраст / полураспад.", "Price zones"),
    ("touches", "Минимум независимых касаний", 0, (0, 20, 1), "касания", "Фильтр количества касаний сформированной зоны.",
     "Последовательное перекрытие зоны свечами считается одним эпизодом.", "Price zones"),
    ("context_quality", "Значимость зоны", 25, (0, 100, 1), "баллы", "Минимальное качество зоны для контекста.",
     "Ниже порога зона исключается из кандидатов поддержки и сопротивления.", "Market context"),
    ("context_near", "Близость к зоне", .75, (.1, 5., .05), "ATR", "Максимальная дистанция для близкой зоны.",
     "Расстояние считается от цены закрытия до ближайшей границы.", "Market context"),
    ("context_room", "Свободное пространство", 1.5, (.1, 10., .1), "ATR", "Минимальная дистанция до встречной зоны.",
     "До встречной зоны должен быть запас для классификации направленного отката.", "Market context"),
    ("context_weight", "Доля тренда в контексте", .6, (0., 1., .05), "доля", "Вес качества тренда в Market Context Score.",
     "Остаток 1 − вес получает Location Quality. Без данных о расположении оценка может отсутствовать.", "Market context"),
    ("min_zone_quality", "Фильтр качества на графике", 0, (0, 100, 1), "баллы", "Прячет зоны ниже порога.",
     "Фильтр меняет только отображение. Зоны остаются доступны расчётам.", "Price zones"),
    ("max_zones", "Максимум зон на графике", 8, (1, 30, 1), "зоны", "Ограничение числа нанесённых зон.",
     "Отображаются зоны с наибольшим качеством после фильтров.", "Price zones"),
    ("plan_entry", "Вход", None, (0., None, .01), "цена", "Предполагаемая цена открытия.", "Влияет на номинал и расстояние до стопа.", "Trade plan"),
    ("plan_stop", "Stop Loss", None, (0., None, .01), "цена", "Гипотетическая цена ограничения потерь.", "Расчёт предполагает заполнение по указанной цене с заданной комиссией.", "Trade plan"),
    ("plan_target", "Take Profit", None, (0., None, .01), "цена", "Предполагаемая цена фиксации прибыли.", "Формирует потенциальную прибыль после комиссии закрытия.", "Trade plan"),
    ("plan_capital", "Капитал", None, (0., None, 100.), "котируемая валюта", "Доступный капитал.",
     "Для Spot Long номинал с входной комиссией проверяется против этой суммы.", "Trade plan"),
    ("plan_risk", "Риск на план", 1., (.01, 100., .1), "%", "Допустимая доля потерь при стопе.",
     "Денежный риск = капитал × процент / 100. Количество = риск / убыток на единицу.", "Trade plan"),
    ("plan_fee", "Круговая комиссия", 10., (0., 100., 1.), "б.п.", "Суммарная ставка комиссии открытия и закрытия.",
     "Половина ставки применяется к номиналу открытия, половина — к фактическому номиналу закрытия.", "Trade plan"),
    ("bt_window", "Окно детектора", 150, (50, 500, 1), "свечи", "История для одного решения детектора.",
     "Пивоты пересчитываются по закрытым свечам на момент каждого сигнала.", "Walk-forward"),
    ("bt_fee", "Комиссия бэктеста", 10., (0., 100., 1.), "б.п.", "Издержки на вход и выход.",
     "Фиксированная комиссия вычитается из каждой направленной доходности.", "Walk-forward"),
    ("bt_min", "Порог качества тренда", 0, (0, 100, 1), "баллы", "Пропускает слабые направленные сигналы.",
     "Результат зависит от доли отобранных сигналов и исторического режима.", "Walk-forward"),
    ("research_trend_window", "Окно тренда", 150, (30, 500, 1), "свечи", "История для детектора на каждом шаге.",
     "Большее окно увеличивает прогрев и откладывает первое доступное наблюдение.", "Walk-forward"),
    ("research_level_window", "Окно зон", 150, (30, 500, 1), "свечи", "История для ценовых зон.",
     "Кластеры на каждом шаге перестраиваются в пределах данного окна.", "Price zones"),
    ("research_horizon", "Горизонт сравнения", 12, (1, 96, 1), "свечи", "Горизонт исхода и расстояние между наблюдениями.",
     "Сравнение использует единый неперекрывающийся шаг для всех моделей.", "Walk-forward"),
    ("research_reaction", "Окно исхода касания", 10, (1, 96, 1), "свечи", "Длительность проверки отскока и пробоя.",
     "Событие без достижения барьера в течение окна получает статус No Resolution.", "Reaction study"),
    ("research_fee", "Круговая комиссия исследования", 10., (0., 100., 1.), "б.п.", "Издержки в сравнении моделей.",
     "10 б.п. означают вычитание 0,10 процентного пункта из доходности каждого сигнала.", "Walk-forward"),
    ("development", "Development", 60, (30, 80, 1), "%", "Доля начального периода.",
     "Параметры выбираются на ранней истории; окна исходов не могут пересекать границу периода.", "Chronological split"),
    ("validation", "Validation", 20, (5, 65, 1), "%", "Доля промежуточного периода.",
     "Следует за Development, оставшаяся доля образует Test.", "Chronological split"),
    ("bounce", "Цель отскока", 1., (.1, 10., .1), "ATR", "Требуемое благоприятное движение.",
     "Цель закрепляется на касании в единицах ATR, известного до события.", "Reaction study"),
    ("break_buffer", "Буфер пробоя", 0., (0., 5., .1), "ATR", "Отступ за дальней границей зоны.",
     "Увеличение отступа усложняет классификацию пробоя в том же горизонте.", "Reaction study"),
    ("research_near", "Близость релевантной зоны", .75, (.1, 5., .05), "ATR", "Максимальное расстояние до ближней зоны.",
     "Фильтрует сигналы моделей с Location; порог не затрагивает Trend Only.", "Market context"),
    ("research_room", "Запас до встречной зоны", 1.5, (.1, 10., .1), "ATR", "Минимальный запас для направленной модели.",
     "Больший запас уменьшает покрытие фильтров Location.", "Market context"),
]:
    number(id, label, default, bounds, unit, summary, explanation, article)
for id, label, default in (("research_min_trend", "Минимум Trend Quality", 0),
                           ("research_min_level", "Минимум Level Quality", 25),
                           ("research_min_location", "Минимум Location Quality", 10),
                           ("research_min_context", "Минимум Context Score", 25)):
    number(id, label, default, (0, 100, 1), "баллы", "Порог допуска наблюдений.",
           "Сигнал соответствующей модели исключается ниже порога. Это меняет покрытие и размер выборки.", "Model comparison",
           increase="Меньше допущенных сигналов.", decrease="Больше наблюдений с более слабой оценкой.")
for name, value in (("Touch score", .25), ("Reaction strength", .30), ("Recency score", .15),
                    ("Structural importance", .15), ("Zone integrity", .15)):
    number(f"weight_{name}", name, value, (0., 1., .05), "вес", "Вес компонента Level Quality.",
           "Веса нормируются их суммой. Если все нулевые, итоговое качество равно нулю.", "Price zones")

for id, label, kind, default, summary, article in [
    ("custom_weights", "Настроить веса зон", "bool", False, "Отдельно задаёт вклад каждого компонента Level Quality.", "Price zones"),
    ("chart_tf", "Таймфрейм графика", "select", "1h", "Выбирает свечи и локальную зону оценки. Другие таймфреймы могут добавлять слои.", "Candle timestamps"),
    ("chart_layers", "Слои графика", "multi", ("Тренд", "Micro", "Swing", "Macro", "Зоны", "Объём"),
     "Слои меняют визуализацию; аналитический снимок остаётся прежним.", "Price zones"),
    ("chart_zone_tfs", "Таймфреймы зон", "multi", ("15m", "1h", "4h", "1d"), "Ограничивает график зонами выбранных интервалов.", "Price zones"),
    ("chart_zone_types", "Состояния зон", "multi", ("Support", "Resistance", "Price Inside Zone", "Potential Role Reversal"),
     "Позволяет показать активные, пересекаемые и нарушенные зоны.", "Price zones"),
    ("chart_labels", "Подписи зон", "bool", True, "Подпись центра, качества и числа касаний рядом с уровнем.", "Price zones"),
    ("chart_template", "Шаблон слоёв", "select", "Аналитика", "Набор стартовой видимости. Применение шаблона не запускает расчёт.", "Price zones"),
    ("plan_side", "Сторона", "select", "Long", "Long моделирует спот. Short — гипотеза без доступного исполнения.", "Trade plan"),
    ("bt_tf", "Таймфрейм бэктеста", "select", "1h", "Интервал закрытых свечей старого детектора.", "Candle timestamps"),
    ("bt_count", "История детектора", "select", 1500, "Число закрытых свечей для загрузки с Binance.", "Walk-forward"),
    ("bt_horizon", "Горизонт детектора", "select", 12, "Шаг от момента сигнала до оцениваемого закрытия.", "Walk-forward"),
    ("research_tf", "Исследовательский таймфрейм", "select", "1h", "Интервал общей сетки сравнения моделей.", "Walk-forward"),
    ("research_count", "Свечей на таймфрейм", "select", 500, "История Binance для каждого используемого интервала.", "Walk-forward"),
    ("research_multi", "Мультитаймфреймовый контекст", "bool", False, "Подключает синхронизированные по закрытию дополнительные интервалы.", "Candle timestamps"),
    ("research_entry", "Гипотетический вход", "select", "Next candle open", "Определяет цену начала оценки: следующее открытие или закрытие сигнала.", "Walk-forward"),
    ("research_sides", "Направления исследования", "select", "Both", "Оставляет сигналы выбранной стороны на общей сетке.", "Model comparison"),
    ("period", "Период просмотра", "select", "Development", "Меняет отображение результатов без повторного расчёта.", "Chronological split"),
    ("challenger", "Сравнить с Trend Only", "select", None, "Сравнение только на точках, где обе модели выдали сигнал.", "Model comparison"),
    ("experiment_name", "Название эксперимента", "text", "Сравнение моделей", "Читаемое имя; уникальный ID создаётся при запуске.", "Walk-forward"),
    ("experiment_result", "Результаты эксперимента", "select", None, "Загружает ранее рассчитанные результаты текущей сессии.", "Walk-forward"),
    ("model", "Модель", "select", "trend", "Выбирает реализованный аналитический алгоритм и набор его параметров.", "Model comparison"),
    ("knowledge_search", "Поиск терминов", "text", "", "Ищет по названию, категории и содержанию статей.", "Trend structure"),
    ("theme", "Тема", "select", "Dark", "Глобальная тема панелей, графиков и текста.", "Trend structure"),
]:
    parameter(id, label, kind, default, summary, summary, article=article)


def remember(id, value):
    st.session_state.setdefault("oq_values", {})[id] = value


def set_value(id, new_value, scope=""):
    state_id = f"{scope}{id}"
    remember(state_id, new_value)
    st.session_state[f"oq_field_{state_id}"] = new_value


def value(id, scope=""):
    return st.session_state.get("oq_values", {}).get(f"{scope}{id}", PARAMETERS[id].default)


def _capture(id):
    remember(id, st.session_state[f"oq_field_{id}"])


def field(id, options=None, *, maximum=None, format_func=str, context=True, scope=""):
    """Render a registered input and keep its value across route changes."""
    spec = PARAMETERS[id]
    current = value(id, scope)
    state_id = f"{scope}{id}"
    key = f"oq_field_{state_id}"
    with st.container(key=f"oq_input_{state_id}"):
        layout = st.columns([6, 1], gap="xxsmall", vertical_alignment="bottom") if context else (st.container(),)
    with layout[0]:
        kwargs = {"key": key, "help": spec.summary, "on_change": _capture, "args": (state_id,)}
        if spec.kind in {"int", "float"}:
            upper = maximum if maximum is not None else spec.maximum
            if current is not None and upper is not None:
                current = min(current, upper)
                if key in st.session_state and st.session_state[key] > upper:
                    set_value(id, current, scope)
            label = f"{spec.label} · {spec.unit}" if spec.unit else spec.label
            result = st.number_input(label, min_value=spec.minimum, max_value=upper,
                                     value=current, step=spec.step, **kwargs)
        elif spec.kind == "select":
            index = options.index(current) if current in options else 0
            result = st.selectbox(spec.label, options, index=index, format_func=format_func, **kwargs)
        elif spec.kind == "multi":
            defaults = [item for item in current if item in options]
            if key in st.session_state and any(item not in options for item in st.session_state[key]):
                set_value(id, defaults, scope)
            result = st.multiselect(spec.label, options, default=defaults, **kwargs)
        elif spec.kind == "bool":
            result = st.checkbox(spec.label, value=current, **kwargs)
        else:
            result = st.text_input(spec.label, value=current, **kwargs)
    if context:
        with layout[1]:
            help_button(spec.label, spec.article, spec.summary, id, state_id)
    return result


def help_button(label, article, summary, parameter_id=None, unique_key=None):
    if st.button("?", key=f"oq_help_{unique_key or parameter_id or label}", help=f"{label} — {summary}"):
        st.session_state.oq_open_help = (label, article, parameter_id)


@st.dialog("Контекстная справка", width="small", position="right")
def show_help(label, article, parameter_id, articles):
    st.html('<span class="oq-help-content"></span>')
    st.subheader(label)
    spec = PARAMETERS.get(parameter_id)
    if spec:
        st.write(spec.explanation)
        default = spec.default if spec.default is not None else "ввод пользователя"
        st.caption(f"По умолчанию {default}" + (f" · единица {spec.unit}" if spec.unit else ""))
        if spec.minimum is not None:
            st.caption(f"Диапазон {spec.minimum} – {spec.maximum if spec.maximum is not None else 'без верхней границы'}"
                       f" · шаг {spec.step}")
        for text in (spec.increase, spec.decrease, spec.example, spec.limits):
            if text:
                st.write(text)
    if article in articles:
        st.markdown(articles[article][1])
    if st.button("Открыть статью в базе знаний"):
        st.session_state.oq_requested_route = "knowledge"
        st.session_state.oq_article = article
        st.rerun()
