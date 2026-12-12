"""Unit tests for ChatCapitalHumain chart extraction and Pydantic validation."""

from backend.domain.charts import extract_validated_charts


def test_extract_validated_charts_valid_bar():
    content = (
        "Voici les résultats.\n\n"
        "```chart\n"
        '{"type":"bar","title":"Études collégiales","x_label":"École","y_label":"Part","value_format":"percent","series":[{"name":"Collégial","x":["A","B"],"y":[25,75]}]}\n'
        "```\n"
    )
    prose, charts, skipped = extract_validated_charts(content)
    assert prose == "Voici les résultats."
    assert len(charts) == 1
    assert charts[0]["title"] == "Études collégiales"
    assert skipped == 0


def test_extract_validated_charts_skips_invalid():
    content = (
        "Texte.\n\n"
        "```chart\n"
        '{"type":"bar","title":"Invalid","x_label":"X","y_label":"Y","value_format":"percent","series":[{"name":"S","x":["A"],"y":[150]}]}\n'
        "```\n"
    )
    prose, charts, skipped = extract_validated_charts(content)
    assert prose == "Texte."
    assert charts == []
    assert skipped == 1
