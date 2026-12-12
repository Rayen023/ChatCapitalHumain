import logging
import re
from collections import defaultdict
from html import escape
from typing import Annotated, Literal

import streamlit as st
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from utils.chat_session import stage_question

logger = logging.getLogger(__name__)

MAX_CHARTS = 3
MAX_CHART_CHARS = 32_000
MAX_SERIES = 12
MAX_POINTS = 500
MAX_LABEL_CHARS = 160
MAX_DONUT_SLICES = 8
MAX_NUMBER = 2**53 - 1
PERCENT_ROUNDING_TOLERANCE = 0.5
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^\r\n]*)", re.MULTILINE)

CHART_INSTRUCTIONS = f"""
Répondez en Markdown. Ajoutez jusqu'à {MAX_CHARTS} graphiques après le texte si les résultats permettent une comparaison utile. Pour une seule valeur, un texte ou un tableau Markdown suffit. Délimitez chaque bloc JSON par ```chart et ```.

Choisissez le type selon la question :
- bar : comparer les écoles, les sexes ou les options d'une même question. Pour un classement ou des libellés longs, utilisez "orientation":"horizontal" et placez le premier résultat en tête de x. Pour des réponses ordinales (tranches de notes ou niveaux de satisfaction), suivez l'ordre naturel des options.
- bar avec "bar_mode":"stack" : montrer les composantes disjointes d'un total par école, sexe ou année. Gardez les barres groupées par défaut si les réponses peuvent se chevaucher ou si les pourcentages ont des dénominateurs différents.
- line : montrer l'évolution annuelle. Utilisez des années numériques dans l'ordre croissant, une série par groupe ou option, et null aux années sans donnée.
- donut : répartir un groupe entre 2 et {MAX_DONUT_SLICES} catégories mutuellement exclusives qui couvrent le total. Utilisez une seule série et des libellés x distincts. Les parts en pourcentage doivent totaliser 100 % à l'arrondi près. Pour un sous-ensemble d'options ou une question à choix multiples, comme les deux cours préférés ou les sources de financement, utilisez des barres.
- heatmap : comparer plusieurs groupes sur une grille (p. ex. école × année). Utilisez le même x dans chaque série, le nom de série pour chaque ligne et "row_label" pour nommer cette dimension. y_label décrit la mesure colorée.
- scatter : afficher des paires de mesures agrégées de la même question pour les mêmes groupes.

Utilisez les valeurs et les unités des résultats. Chaque série possède un nom, une liste x (tous nombres ou tous libellés) et une liste y (nombres finis ou null) de même longueur. Une absence de données vaut null, un zéro observé vaut 0. 
Pour les pourcentages, utilisez "value_format":"percent" et des valeurs dans[0, 100]. Si les résultats fournissent les effectifs, ajoutez "counts" dans la série : une liste alignée avec x et y, contenant des objets avec "numerator" et "denominator" entiers ou null si les effectifs sont inconnus. Indiquez la base de calcul dans le texte quand elle est pertinente. N'inventez aucun effectif.

Exemple :

```chart
{{"type":"bar","title":"Études collégiales par école","x_label":"École","y_label":"Part des répondants","value_format":"percent","series":[{{"name":"Études collégiales","x":["École A","École B"],"y":[28,42],"counts":[{{"numerator":14,"denominator":50}},{{"numerator":21,"denominator":50}}]}}]}}
```

Limites par graphique : {MAX_SERIES} séries et {MAX_POINTS} points au total. Les titres et libellés contiennent au plus {MAX_LABEL_CHARS} caractères. Pour un résultat trop détaillé, fournissez un tableau et expliquez le périmètre du graphique.
"""

Label = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_LABEL_CHARS),
]
Number = Annotated[float, Field(allow_inf_nan=False, ge=-MAX_NUMBER, le=MAX_NUMBER)]


class ResponseCounts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    numerator: int = Field(ge=0, le=MAX_NUMBER)
    denominator: int = Field(gt=0, le=MAX_NUMBER)

    @model_validator(mode="after")
    def validate_ratio(self):
        if self.numerator > self.denominator:
            raise ValueError("Numerator cannot exceed denominator")
        return self


class ChartSeries(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: Label
    x: list[Label | Number] = Field(min_length=1, max_length=MAX_POINTS)
    y: list[Number | None] = Field(min_length=1, max_length=MAX_POINTS)
    counts: list[ResponseCounts | None] | None = Field(
        default=None, max_length=MAX_POINTS
    )

    @model_validator(mode="after")
    def validate_alignment(self):
        if len(self.x) != len(self.y):
            raise ValueError("Chart axes must have the same number of points")
        if self.counts is not None:
            if len(self.counts) != len(self.y):
                raise ValueError("Response counts must align with chart points")
            for value, counts in zip(self.y, self.counts):
                if counts is None:
                    continue
                percent = 100 * counts.numerator / counts.denominator
                if value is None or abs(value - percent) > PERCENT_ROUNDING_TOLERANCE:
                    raise ValueError("Response counts must match the percentage")
        return self


class ChartSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["bar", "line", "scatter", "donut", "heatmap"]
    title: Label
    x_label: Label
    y_label: Label
    series: list[ChartSeries] = Field(min_length=1, max_length=MAX_SERIES)
    value_format: Literal["number", "percent"] = "number"
    orientation: Literal["vertical", "horizontal"] = "vertical"
    bar_mode: Literal["group", "stack"] = "group"
    row_label: Label | None = None

    @model_validator(mode="after")
    def validate_chart(self):
        if sum(len(series.x) for series in self.series) > MAX_POINTS:
            raise ValueError("Too many chart points")
        x_values = self.series[0].x
        categorical = isinstance(x_values[0], str)
        if any(
            isinstance(x, str) != categorical
            for series in self.series
            for x in series.x
        ):
            raise ValueError("Chart x values must have a consistent type")
        values = [
            value for series in self.series for value in series.y if value is not None
        ]
        if not values:
            raise ValueError("A chart requires at least one observed value")
        if self.value_format == "percent":
            if any(not 0 <= value <= 100 for value in values):
                raise ValueError("Percentages must be between 0 and 100")
        elif any(series.counts is not None for series in self.series):
            raise ValueError("Response counts require percentage values")

        if self.type != "bar" and (
            self.orientation != "vertical" or self.bar_mode != "group"
        ):
            raise ValueError("Bar options apply only to bar charts")
        if self.row_label is not None and self.type != "heatmap":
            raise ValueError("A row label applies only to heatmaps")
        if self.bar_mode == "stack":
            self.validate_stack()
        elif self.type == "donut":
            if (
                len(self.series) != 1
                or not categorical
                or not 2 <= len(values) <= MAX_DONUT_SLICES
            ):
                raise ValueError("A donut requires one series of distinct categories")
            if len(set(x_values)) != len(values) or len(x_values) != len(values):
                raise ValueError("Donut categories must be distinct and have values")
            if min(values) < 0 or sum(values) <= 0:
                raise ValueError("Donut slices must form a positive total")
            if (
                self.value_format == "percent"
                and abs(sum(values) - 100) > PERCENT_ROUNDING_TOLERANCE
            ):
                raise ValueError("Donut percentages must add up to 100")
        elif self.type == "heatmap":
            if len({series.name for series in self.series}) != len(self.series):
                raise ValueError("Heatmap row names must be distinct")
            if len(set(x_values)) != len(x_values) or any(
                series.x != x_values for series in self.series
            ):
                raise ValueError("Heatmap rows must share the same distinct columns")
        return self

    def validate_stack(self):
        totals = defaultdict(float)
        for series in self.series:
            for x, value in zip(series.x, series.y):
                if value is None:
                    continue
                if value < 0:
                    raise ValueError("Stacked values must be nonnegative")
                totals[x] += value
        if self.value_format == "percent" and any(
            total > 100 + PERCENT_ROUNDING_TOLERANCE for total in totals.values()
        ):
            raise ValueError("Stacked percentages cannot exceed 100 per category")


def split_chart_blocks(
    content: str, *, include_charts: bool = True
) -> tuple[str, list[str]]:
    """Extract chart blocks while leaving ordinary Markdown fences intact."""
    prose = []
    charts = []
    fence = None
    chart_start = None
    cursor = 0
    for match in FENCE.finditer(content):
        marker, info = match.groups()
        if fence is None:
            if marker[0] == "`" and "`" in info:
                continue
            fence = marker
            if info.strip().lower() == "chart":
                prose.append(content[cursor : match.start()])
                chart_start = match.end()
        elif marker[0] == fence[0] and len(marker) >= len(fence) and not info.strip():
            fence = None
            if chart_start is not None:
                if include_charts and len(charts) < MAX_CHARTS:
                    size = match.start() - chart_start
                    block = (
                        content[chart_start : match.start()]
                        if size <= MAX_CHART_CHARS
                        else ""
                    )
                    charts.append(block)
                cursor = match.end()
                chart_start = None

    if chart_start is None:
        prose.append(content[cursor:])
    elif include_charts and len(charts) < MAX_CHARTS:
        charts.append("")
    return "".join(prose).strip("\r\n"), charts


def plot_labels(values: list[str | float]) -> list[str | float]:
    # Plotly supports HTML in labels, so escape model text before passing it in.
    return [escape(value) if isinstance(value, str) else value for value in values]


def counts_on_hover(series: ChartSeries) -> list[str]:
    if series.counts is None:
        return [""] * len(series.y)
    return [
        f"<br>Effectifs : {counts.numerator} / {counts.denominator}" if counts else ""
        for counts in series.counts
    ]


def plot_chart(container, chart: ChartSpec, key: str):
    import plotly.graph_objects as go

    layout: dict = dict(template="none", title=escape(chart.title))
    suffix = "%" if chart.value_format == "percent" else ""
    first_series = chart.series[0]
    category_axis = dict(
        title=escape(chart.x_label),
        type="category" if isinstance(first_series.x[0], str) else "linear",
        automargin=True,
    )
    value_axis = dict(title=escape(chart.y_label), type="linear", ticksuffix=suffix)

    if chart.type == "donut":
        traces = [
            go.Pie(
                labels=plot_labels(first_series.x),
                values=first_series.y,
                hole=0.45,
                sort=False,
                textinfo="label" if suffix else "label+percent",
                customdata=counts_on_hover(first_series),
                hovertemplate=f"%{{label}}<br>%{{value}}{suffix}%{{customdata}}<extra></extra>",
            )
        ]
    elif chart.type == "heatmap":
        layout.update(
            xaxis=category_axis,
            yaxis=dict(
                title=escape(chart.row_label) if chart.row_label else None,
                type="category",
                autorange="reversed",
                automargin=True,
            ),
        )
        traces = [
            go.Heatmap(
                x=plot_labels(first_series.x),
                y=[escape(series.name) for series in chart.series],
                z=[series.y for series in chart.series],
                customdata=[counts_on_hover(series) for series in chart.series],
                colorscale="Blues",
                zmin=0 if suffix else None,
                zmax=100 if suffix else None,
                colorbar=dict(title=escape(chart.y_label), ticksuffix=suffix),
                hoverongaps=False,
                hovertemplate=f"%{{y}} · %{{x}}<br>%{{z}}{suffix}%{{customdata}}<extra></extra>",
            )
        ]
    else:
        horizontal = chart.orientation == "horizontal"
        if horizontal and category_axis["type"] == "category":
            category_axis["autorange"] = "reversed"
        category_coordinate, value_coordinate = ("y", "x") if horizontal else ("x", "y")
        layout[f"{category_coordinate}axis"] = category_axis
        layout[f"{value_coordinate}axis"] = value_axis
        if chart.type == "bar":
            layout["barmode"] = chart.bar_mode

        traces = []
        for series in chart.series:
            hover_counts = "%{customdata}" if series.counts is not None else ""
            trace: dict = dict(
                name=escape(series.name),
                customdata=counts_on_hover(series) if hover_counts else None,
                hovertemplate=(
                    f"%{{{category_coordinate}}}<br>%{{{value_coordinate}}}{suffix}"
                    f"{hover_counts}<extra>%{{fullData.name}}</extra>"
                ),
            )
            trace[category_coordinate] = plot_labels(series.x)
            trace[value_coordinate] = series.y
            if chart.type == "bar":
                traces.append(go.Bar(**trace, orientation="h" if horizontal else "v"))
            else:
                mode = "lines+markers" if chart.type == "line" else "markers"
                traces.append(go.Scatter(**trace, mode=mode, connectgaps=False))

    container.plotly_chart(go.Figure(data=traces, layout=layout), key=key)


def literal_label(value: str) -> str:
    return re.sub(r"([\\`*_{\[\]<>])", r"\\\1", value)


def chart_rows(chart: ChartSpec) -> list[dict[str, str]]:
    has_counts = any(series.counts is not None for series in chart.series)
    suffix = " %" if chart.value_format == "percent" else ""
    rows = []
    for series in chart.series:
        for index, (category, value) in enumerate(zip(series.x, series.y)):
            row = {
                "Série": literal_label(series.name),
                "Catégorie": literal_label(category) if isinstance(category, str) else str(category),
                "Valeur": "Donnée manquante" if value is None else f"{value}{suffix}",
            }
            if has_counts:
                counts = series.counts[index] if series.counts is not None else None
                row["Numérateur"] = str(counts.numerator) if counts else "Non fourni"
                row["Dénominateur"] = str(counts.denominator) if counts else "Non fourni"
            rows.append(row)
    return rows


def render_chart(container, chart: ChartSpec, key: str):
    table_label = f"Données · {literal_label(chart.title)}"
    try:
        plot_chart(container, chart, key)
    except Exception as error:
        logger.error("Chart rendering failed (%s)", type(error).__name__)
        container.warning("Le graphique n’a pas pu être affiché. Consultez les valeurs dans le tableau.")
        container.table(chart_rows(chart))
    else:
        container.expander(table_label).table(chart_rows(chart))


@st.dialog("Graphique")
def show_chart(chart: ChartSpec, key: str):
    render_chart(st, chart, key)


def display_assistant_message(
    container, content: str, *, key: str, inline: bool, messages_key: str | None = None,
    question: str = ""
):
    prose, chart_blocks = split_chart_blocks(content)
    if prose:
        container.markdown(prose)
    skipped_chart = False
    for index, block in enumerate(chart_blocks, start=1):
        try:
            chart = ChartSpec.model_validate_json(block)
        except ValidationError:
            skipped_chart = True
            continue

        chart_key = f"{key}-chart-{index}"
        if inline:
            render_chart(container, chart, chart_key)
        elif container.button(
            f"Afficher · {literal_label(chart.title)}", key=f"{chart_key}-button", width="stretch"
        ):
            show_chart(chart, chart_key)

    if skipped_chart:
        container.caption(
            "Un graphique n’a pas pu être affiché. Les résultats rédigés restent disponibles dans la réponse."
            if prose else "Le graphique n’a pas pu être affiché. Vous pouvez demander un tableau des résultats."
        )
        if messages_key:
            container.button(
                "Demander un tableau",
                key=f"{key}-request-table",
                on_click=stage_question,
                args=(
                    messages_key,
                    f"Présente les résultats sous forme de tableau pour cette demande. {question}".strip(),
                ),
            )
