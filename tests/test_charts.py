import json
import unittest
from typing import Any
from unittest.mock import Mock, patch

from pydantic import ValidationError

from utils.charts import (
    MAX_CHART_CHARS,
    MAX_CHARTS,
    MAX_POINTS,
    ChartSpec,
    display_assistant_message,
    split_chart_blocks,
)


def chart_data() -> dict:
    return {
        "type": "bar",
        "title": "Réponses par école",
        "x_label": "École",
        "y_label": "Élèves",
        "series": [{"name": "Total", "x": ["École A", "École B"], "y": [28, 42]}],
    }


def chart_block(data):
    return f"```chart\n{json.dumps(data)}\n```"


def render_chart_data(data):
    container = Mock()
    display_assistant_message(container, chart_block(data), key="test", inline=True)
    container.caption.assert_not_called()
    container.plotly_chart.assert_called_once()
    return container.plotly_chart.call_args.args[0]


class ChartTests(unittest.TestCase):
    def test_legacy_python_is_displayed_as_markdown_in_both_modes(self):
        content = "Résultats\n\n```python\nfig = px.bar(data)\nst.plotly_chart(fig)\n```"
        for inline in (True, False):
            with self.subTest(inline=inline):
                container = Mock()
                display_assistant_message(container, content, key="history-1", inline=inline)
                container.markdown.assert_called_once_with(content)
                container.plotly_chart.assert_not_called()
                container.button.assert_not_called()

    def test_chart_blocks_are_bounded_and_hidden_from_streaming_preview(self):
        oversized = f"```chart\n{' ' * MAX_CHART_CHARS}\n```"
        valid = chart_block(chart_data())
        content = "\n\n".join(["Résultats", oversized, *([valid] * MAX_CHARTS)])
        prose, blocks = split_chart_blocks(content)
        self.assertEqual(prose, "Résultats")
        self.assertEqual(len(blocks), MAX_CHARTS)
        self.assertEqual(blocks[0], "")
        self.assertEqual(split_chart_blocks(content, include_charts=False), (prose, []))
        self.assertEqual(split_chart_blocks("Résultats\n```chart\n{"), (prose, [""]))

    def test_rejects_invalid_chart_data(self):
        for updates in ({"type": "custom"}, {"layout": {}}, {"title": " "}):
            with self.subTest(updates=updates), self.assertRaises(ValidationError):
                ChartSpec.model_validate_json(json.dumps(chart_data() | updates))

        for x, y in (
            (["A", "B"], [1]),
            (["A", 2], [1, 2]),
            (["A"], [True]),
            (["A"], ["12"]),
            (["A"], [float("inf")]),
        ):
            with self.subTest(x=x, y=y), self.assertRaises(ValidationError):
                series = [{"name": "Total", "x": x, "y": y}]
                ChartSpec.model_validate_json(json.dumps(chart_data() | {"series": series}))

        series = {"name": "Total", "x": list(range(MAX_POINTS)), "y": [1] * MAX_POINTS}
        with self.assertRaises(ValidationError):
            ChartSpec.model_validate_json(json.dumps(chart_data() | {"series": [series, series]}))

    def test_inline_plot_escapes_labels_and_preserves_answer_on_invalid_data(self):
        data = chart_data()
        data["title"] = "<b>Résultats</b>"
        data["series"][0]["x"][0] = "A & B"
        content = f"Résultats\n\n{chart_block(data)}\n\n{chart_block({'type': 'invalid'})}"
        container = Mock()
        display_assistant_message(container, content, key="single-2", inline=True)

        container.markdown.assert_called_once_with("Résultats")
        container.caption.assert_called_once()
        container.plotly_chart.assert_called_once()
        figure = container.plotly_chart.call_args.args[0]
        self.assertEqual(figure.layout.title.text, "&lt;b&gt;Résultats&lt;/b&gt;")
        self.assertEqual(tuple(figure.data[0].x), ("A &amp; B", "École B"))
        self.assertEqual(tuple(figure.data[0].y), (28, 42))

    def test_horizontal_ranking_puts_top_institution_first(self):
        institutions = ["Université de Moncton - campus Shippagan", "CCNB (Bathurst)", "Autre"]
        figure = render_chart_data(chart_data() | {
            "title": "Principales institutions postsecondaires",
            "x_label": "Institution",
            "orientation": "horizontal",
            "series": [{"name": "Élèves", "x": institutions, "y": [32, 26, 9]}],
        })

        self.assertEqual(figure.data[0].orientation, "h")
        self.assertEqual(tuple(figure.data[0].y), tuple(institutions))
        self.assertEqual(tuple(figure.data[0].x), (32, 26, 9))
        self.assertEqual(figure.layout.yaxis.autorange, "reversed")

    def test_percentage_trend_distinguishes_missing_year_from_zero(self):
        figure = render_chart_data(chart_data() | {
            "type": "line",
            "title": "Services d'orientation non utilisés",
            "x_label": "Année",
            "y_label": "Part des répondants",
            "value_format": "percent",
            "series": [{
                "name": "Pas utilisés", "x": [2014, 2015, 2016], "y": [11.02, None, 0],
                "counts": [{"numerator": 13, "denominator": 118}, None,
                           {"numerator": 0, "denominator": 100}],
            }],
        })

        trace = figure.data[0]
        self.assertEqual(tuple(trace.y), (11.02, None, 0))
        self.assertFalse(trace.connectgaps)
        self.assertIn("13 / 118", trace.customdata[0])
        self.assertEqual(trace.customdata[1], "")
        self.assertIn("0 / 100", trace.customdata[2])
        self.assertEqual(figure.layout.yaxis.ticksuffix, "%")

    def test_response_breakdown_can_be_grouped_stacked_or_a_donut(self):
        schools = ["Louis-Mailloux", "Marie-Esther"]
        data = chart_data() | {
            "value_format": "percent",
            "series": [
                {"name": "Oui", "x": schools, "y": [40, 55]},
                {"name": "Non", "x": schools, "y": [60, 45]},
            ],
        }
        self.assertEqual(render_chart_data(data).layout.barmode, "group")
        self.assertEqual(render_chart_data(data | {"bar_mode": "stack"}).layout.barmode, "stack")

        donut = render_chart_data(data | {
            "type": "donut",
            "series": [{"name": schools[0], "x": ["Oui", "Non"], "y": [40, 60]}],
        }).data[0]
        self.assertEqual(tuple(donut.labels), ("Oui", "Non"))
        self.assertEqual(tuple(donut.values), (40, 60))
        self.assertGreater(donut.hole, 0)

    def test_heatmap_supports_all_seven_schools(self):
        schools = ["Aux quatre vents", "Centre La Fontaine", "Secondaire Népisiguit",
                   "Louis-Mailloux", "Marie-Esther", "Roland-Pépin", "W.-A.-Losier"]
        figure = render_chart_data(chart_data() | {
            "type": "heatmap",
            "x_label": "Année",
            "y_label": "Part des répondants",
            "row_label": "École",
            "value_format": "percent",
            "series": [{"name": school, "x": [2018, 2019], "y": [index, None]}
                       for index, school in enumerate(schools)],
        })

        trace = figure.data[0]
        self.assertEqual(tuple(trace.y), tuple(schools))
        self.assertEqual(tuple(trace.z[-1]), (6, None))
        self.assertFalse(trace.hoverongaps)
        self.assertEqual(trace.colorbar.ticksuffix, "%")
        self.assertEqual(figure.layout.yaxis.title.text, "École")

    def test_rejects_incomplete_donuts_and_inconsistent_percentages(self):
        data: dict[str, Any] = chart_data() | {"value_format": "percent"}
        for invalid in (
            data | {"type": "donut"},
            data | {"type": "heatmap", "series": [
                *data["series"], {"name": "Autre année", "x": ["École C"], "y": [33]},
            ]},
            data | {"bar_mode": "stack", "series": [
                *data["series"], {"name": "Réponse B", "x": ["École B"], "y": [70]},
            ]},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                ChartSpec.model_validate_json(json.dumps(invalid))

        for counts in (
            [{"numerator": 14, "denominator": 50}],
            [{"numerator": 35, "denominator": 50}, None],
            [{"numerator": 14, "denominator": 0}, None],
        ):
            series = data["series"][0] | {"counts": counts}
            with self.subTest(counts=counts), self.assertRaises(ValidationError):
                ChartSpec.model_validate_json(json.dumps(data | {"series": [series]}))

    def test_dialog_only_opens_on_click(self):
        container = Mock()
        container.button.side_effect = [False, True]
        content = chart_block(chart_data())
        with patch("utils.charts.show_chart") as show_chart:
            display_assistant_message(container, content, key="multi-2", inline=False)
            show_chart.assert_not_called()
            display_assistant_message(container, content, key="multi-2", inline=False)

        show_chart.assert_called_once()
        chart, key = show_chart.call_args.args
        self.assertEqual(chart.type, "bar")
        self.assertEqual(key, "multi-2-chart-1")
        self.assertEqual(container.button.call_args_list[0], container.button.call_args_list[1])
        container.plotly_chart.assert_not_called()
