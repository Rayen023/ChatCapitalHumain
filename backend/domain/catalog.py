"""Survey question catalog and starter examples for ChatCapitalHumain."""

import ast
from functools import lru_cache
from typing import Any

from backend.domain.config import REPO_ROOT

STARTER_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "label": "Études collégiales par école",
        "question": "Quel pourcentage d'élèves ont étudié au collégial par école ?",
    },
    {
        "label": "Raisons de quitter la Péninsule",
        "question": "Pour quelles raisons les diplômés ont-ils quitté la Péninsule acadienne ?",
    },
    {
        "label": "Évolution des retours aux études",
        "question": "Comment a évolué l'intérêt pour un retour aux études entre 2004 et 2019 ?",
    },
)


@lru_cache(maxsize=1)
def get_catalog_payload() -> dict[str, Any]:
    """Load QUESTION_TOPICS and SURVEY_QUESTIONS from utils/schema.py without Streamlit."""
    schema_path = REPO_ROOT / "utils" / "schema.py"
    tree = ast.parse(schema_path.read_text(encoding="utf-8"))

    question_topics: dict[int, str] = {}
    survey_questions: tuple[tuple[int, str, str], ...] = ()

    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if target.id == "QUESTION_TOPICS":
            question_topics = ast.literal_eval(node.value)
        elif target.id == "SURVEY_QUESTIONS":
            survey_questions = ast.literal_eval(node.value)

    topics = [
        {
            "id": topic_id,
            "label": topic_label,
            "questions": [
                {
                    "question": q_text,
                    "options": q_options.strip(),
                }
                for group_id, q_text, q_options in survey_questions
                if group_id == topic_id
            ],
        }
        for topic_id, topic_label in question_topics.items()
    ]

    return {
        "topics": topics,
        "starters": list(STARTER_EXAMPLES),
        "years_range": "2004–2019",
        "schools_count": 7,
        "questions_count": len(survey_questions),
    }
