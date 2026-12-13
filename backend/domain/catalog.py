"""Survey question catalog and starter examples for ChatCapitalHumain."""

import ast
import json
import re
from functools import lru_cache
from typing import Any, Literal

from backend.domain.config import REPO_ROOT

Language = Literal["fr", "en"]

STARTER_EXAMPLES: dict[Language, tuple[dict[str, str], ...]] = {
    "fr": (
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
    ),
    "en": (
        {
            "label": "College studies by school",
            "question": "What percentage of students attended college by school?",
        },
        {
            "label": "Reasons for leaving the Peninsula",
            "question": "Why did graduates leave the Acadian Peninsula?",
        },
        {
            "label": "Interest in returning to school",
            "question": "How did interest in returning to school change between 2004 and 2019?",
        },
    ),
}

QUESTION_TOPICS_EN: dict[int, str] = {
    1: "School path and plans",
    2: "Socio-demographic profile",
    3: "Post-secondary education",
    4: "Labour market",
    5: "Job search",
}

SURVEY_QUESTIONS_EN: dict[str, str] = {
    "Q1": "Q1: In which Canadian province or other country did you study?",
    "Q2": "Q2: During your studies, what were your sources of funding?",
    "Q3": "Q3: Would you be interested in returning to school?",
    "Q4": "Q4: Are there obstacles preventing you from pursuing further studies?",
    "Q5": "Q5: Would you be interested in receiving information to help you continue your studies?",
    "Q6": "Q6: In what type of institution did you study?",
    "Q7": "Q7: What was your study status (full-time or part-time)?",
    "Q8": "Q8: What was the level of your program of study?",
    "Q9": "Q9: What field of study were you enrolled in?",
    "Q10": "Q10: Did you complete your studies?",
    "Q11": "Q11: In which Canadian province or other country do you work?",
    "Q12": "Q12: Do you plan to change jobs in the coming year?",
    "Q13": "Q13: What is the main reason you are considering changing jobs?",
    "Q14": "Q14: In which region of the province do you work?",
    "Q15": "Q15: In which occupation or trade category do you work?",
    "Q16": "Q16: Indicate the two courses you enjoyed the most in high school.",
    "Q17": "Q17: Regarding your relationships with other students, are you satisfied with your high school experience?",
    "Q18": "Q18: Regarding your relationships with school staff, are you satisfied with your high school experience?",
    "Q19": "Q19: What do you plan to do next September?",
    "Q20": "Q20: In which field do you intend to pursue post-secondary studies?",
    "Q21": "Q21: Did the guidance services you used meet your needs?",
    "Q22": "Q22: After completing your post-secondary studies, if you received a job offer in the Acadian Peninsula, would you accept it?",
    "Q23": "Q23: Once you finish your post-secondary studies, where do you plan to work?",
    "Q24": "Q24: Indicate the name of the institution you expect to attend next year.",
    "Q25": "Q25: During your post-secondary studies, what will your sources of funding be?",
    "Q26": "Q26: What local means of transportation do you expect to use most regularly during your first year of studies?",
    "Q27": "Q27: Why do you not plan to pursue post-secondary studies?",
    "Q28": "Q28: Since last September, have you held a paid job?",
    "Q29": "Q29: Is finishing Grade 12 important to you?",
    "Q30": "Q30: In general, what are your academic grades in Grades 10, 11, and 12?",
    "Q31": "Q31: In general, at what academic level are your courses?",
    "Q32": "Q32: In general, are you satisfied with your academic results?",
    "Q33": "Q33: Are you currently waiting for a job or looking for work?",
    "Q34": "Q34: Over the past 2 years, how many employers have you had?",
    "Q35": "Q35: Over the past two years, how many months of work experience have you accumulated?",
    "Q36": "Q36: How long have you been unemployed?",
    "Q37": "Q37: What is the main reason you have not worked during this period?",
    "Q38": "Q38: Would you be interested in work experience in your community?",
    "Q39": "Q39: Would you be interested in receiving information about work experience in your community?",
    "Q40": "Q40: Are you available to work now?",
    "Q41": "Q41: What type of job are you looking for?",
    "Q42": "Q42: In which Canadian province or other country would you like to work?",
    "Q43": "Q43: In which region of the province would you like to work?",
    "Q44": "Q44: Have you held a job in the past 2 years?",
    "Q45": "Q45: For how many years have you lived outside the Acadian Peninsula?",
    "Q46": "Q46: Why did you leave the Acadian Peninsula?",
    "Q47": "Q47: Do you intend to settle in the Acadian Peninsula within the next five years?",
    "Q48": "Q48: What is your highest level of education?",
    "Q49": "Q49: What do you consider your main occupation right now?",
    "Q50": "Q50: What is your current marital status?",
    "Q51": "Q51: Which community in the Acadian Peninsula are you originally from?",
    "Q52": "Q52: Where do you currently live?",
}


@lru_cache(maxsize=2)
def get_catalog_payload(lang: Language = "fr") -> dict[str, Any]:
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

    qid_to_topic: dict[int, int] = {}
    for group_id, q_text, _q_options in survey_questions:
        match = re.match(r"^Q(\d+)\s*:", q_text.strip(), re.IGNORECASE)
        if match:
            qid_to_topic[int(match.group(1))] = group_id

    use_en = lang == "en"
    topics = [
        {
            "id": topic_id,
            "label": QUESTION_TOPICS_EN.get(topic_id, topic_label)
            if use_en
            else topic_label,
            "questions": [
                {
                    "question": SURVEY_QUESTIONS_EN.get(
                        q_text.split(":", 1)[0].strip(), q_text
                    )
                    if use_en
                    else q_text,
                    "options": q_options.strip(),
                    "question_id": int(
                        q_text.split(":", 1)[0].strip().lstrip("Qq")
                    ),
                }
                for group_id, q_text, q_options in survey_questions
                if group_id == topic_id
            ],
        }
        for topic_id, topic_label in question_topics.items()
    ]

    db_questions: list[dict[str, Any]] = []
    db_docs_path = REPO_ROOT / "answerable-questions-index-cohere" / "docs.json"
    if db_docs_path.exists():
        raw_docs = json.loads(db_docs_path.read_text(encoding="utf-8"))
        for item in raw_docs:
            text = str(item.get("page_content", "")).strip()
            if not text:
                continue
            q_match = re.search(r"\bquestion\s+(\d+)\b", text, re.IGNORECASE)
            qid = int(q_match.group(1)) if q_match else None
            db_questions.append(
                {
                    "question": text,
                    "question_id": qid,
                    "topic_id": qid_to_topic.get(qid) if qid is not None else None,
                }
            )

    return {
        "topics": topics,
        "db_questions": db_questions,
        "starters": list(STARTER_EXAMPLES["en" if use_en else "fr"]),
        "years_range": "2004–2019",
        "schools_count": 7,
        "questions_count": len(survey_questions),
    }
