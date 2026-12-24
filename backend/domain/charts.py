"""Chart specification validation and extraction for ChatCapitalHumain."""

import re
from collections import defaultdict
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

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
Answer in Markdown. Add up to {MAX_CHARTS} charts after the text if the results allow a useful comparison. For a single value, text or a Markdown table is enough. Delimit each JSON block with ```chart and ```.

Choose the type according to the question:
- bar: compare schools, sexes or options of the same question. For a ranking or long labels, use "orientation":"horizontal" and put the first result at the start of x. For ordinal answers (grade ranges or satisfaction levels), follow the natural order of the options.
- bar with "bar_mode":"stack": show the disjoint components of a total by school, sex or year. Keep grouped bars by default if the answers can overlap or if the percentages have different denominators.
- line: show change over the years. Use numeric years in ascending order, one series per group or option, and null for years without data.
- donut: split a group into 2 to {MAX_DONUT_SLICES} mutually exclusive categories that cover the total. Use a single series and distinct x labels. Percentage shares must add up to 100% within rounding. For a subset of options or a multiple-choice question, such as the two favourite courses or the sources of funding, use bars.
- heatmap: compare several groups on a grid (e.g. school × year). Use the same x in every series, the series name for each row and "row_label" to name that dimension. y_label describes the coloured measure.
- scatter: show pairs of aggregated measures from the same question for the same groups.

Use the values and units from the results. Each series has a name, an x list (all numbers or all labels) and a y list (finite numbers or null) of the same length. Missing data is null, an observed zero is 0.
For percentages, use "value_format":"percent" and values in [0, 100]. If the results provide the counts, add "counts" to the series: a list aligned with x and y, containing objects with integer "numerator" and "denominator", or null if the counts are unknown. State the basis of the calculation in the text when relevant. Do not invent any counts.

Example:

```chart
{{"type":"bar","title":"College studies by school","x_label":"School","y_label":"Share of respondents","value_format":"percent","series":[{{"name":"Études collégiales","x":["École A","École B"],"y":[28,42],"counts":[{{"numerator":14,"denominator":50}},{{"numerator":21,"denominator":50}}]}}]}}
```

Limits per chart: {MAX_SERIES} series and {MAX_POINTS} points in total. Titles and labels contain at most {MAX_LABEL_CHARS} characters. For a result that is too detailed, provide a table and explain what the chart covers.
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


def split_chart_blocks(content: str) -> tuple[str, list[str]]:
    """Extract ```chart fenced blocks while leaving other Markdown fences intact."""
    prose: list[str] = []
    charts: list[str] = []
    fence: str | None = None
    chart_start: int | None = None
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
                if len(charts) < MAX_CHARTS:
                    size = match.start() - chart_start
                    block = (
                        content[chart_start : match.start()]
                        if size <= MAX_CHART_CHARS
                        else ""
                    )
                    charts.append(block.strip())
                cursor = match.end()
                chart_start = None

    if chart_start is None:
        prose.append(content[cursor:])
    else:
        prose.append(content[cursor:])

    return "".join(prose).strip(), charts


def extract_validated_charts(
    content: str,
) -> tuple[str, list[dict[str, Any]], int]:
    """Return clean prose, validated chart JSON dicts, and count of invalid blocks."""
    prose, blocks = split_chart_blocks(content)
    validated: list[dict[str, Any]] = []
    skipped = 0
    for block in blocks:
        if not block:
            skipped += 1
            continue
        try:
            spec = ChartSpec.model_validate_json(block)
            validated.append(spec.model_dump())
        except ValidationError:
            skipped += 1
    return prose, validated, skipped
