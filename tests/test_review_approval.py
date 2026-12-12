import unittest
from unittest.mock import Mock, patch

with patch("dotenv.load_dotenv", return_value=False):
    from utils.graph_classes import (
        AnalysisResult,
        DatabaseQueryState,
        QueryProposal,
        check_schema_formulate_instructions,
        route_after_feedback,
    )


class ReviewApprovalTests(unittest.TestCase):
    def setUp(self):
        self.proposal = QueryProposal(
            user_request_after_feedback="Comparer les réponses par école.",
            questions_responses="[]",
            explanation="Regrouper les effectifs par école.",
            is_accepted_by_human_analyst=True,
        )

    def state(
        self, proposal: QueryProposal | None = None, feedback: str | None = None
    ) -> DatabaseQueryState:
        return {
            "user_request": "Comparer les réponses par école.",
            "message_history": [],
            "analysis_result": AnalysisResult(
                is_db_related_and_answerable=True,
                response="Comparer les réponses par école.",
            ),
            "query_proposal": proposal,
            "human_analyst_feedback": feedback,
            "query_results": None,
            "final_answer": None,
            "schema_template": "",
        }

    def test_first_proposal_and_revision_require_review(self):
        model = Mock()
        model.invoke.return_value = self.proposal
        for state in (self.state(), self.state(self.proposal, "Oui, mais en 2016 seulement.")):
            with self.subTest(feedback=state["human_analyst_feedback"]), patch(
                "utils.graph_classes.structured_model", return_value=model
            ):
                state["query_proposal"] = check_schema_formulate_instructions(state)[
                    "query_proposal"
                ]
                self.assertEqual(route_after_feedback(state), "human_feedback")

    def test_explicit_approval_runs_the_proposal_already_shown(self):
        pending = self.proposal.model_copy(update={"is_accepted_by_human_analyst": False})
        state = self.state(pending, "Oui, c’est correct.")
        with patch("utils.graph_classes.structured_model") as model:
            approved = check_schema_formulate_instructions(state)["query_proposal"]
        model.assert_not_called()
        self.assertEqual(approved, self.proposal)
        state["query_proposal"] = approved
        self.assertEqual(route_after_feedback(state), "run_query")
