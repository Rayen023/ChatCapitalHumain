import unittest
from concurrent.futures import Future
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage, HumanMessage

from utils.charts import display_assistant_message
from utils.chat_session import (
    REVIEW_CHAT,
    proposed_request,
    reviewed_question,
    save_status,
)


class ChatRecoveryTests(unittest.TestCase):
    def test_reopened_proposals_preserve_the_reformulated_request(self):
        for text in (
            "User_request : Par école en 2010.\n\nQuestions : Q1",
            "**Interprétation proposée**\n\nPar école en 2010.\n\n**Questions du sondage**\n\nQ1",
        ):
            with self.subTest(text=text):
                self.assertEqual(proposed_request(text), "Par école en 2010.")
        self.assertEqual(proposed_request("Analyse annulée."), "")

    def test_table_recovery_uses_the_approved_request(self):
        for approval in ("Oui, c'est correct.", "Oui, c’est correct.", "OUI", "J’approuve!"):
            with self.subTest(approval=approval):
                history = [
                    HumanMessage(content="Par école"),
                    AIMessage(content="User_request : Par école en 2010.\nQuestions : Q1"),
                    HumanMessage(content=approval),
                ]
                container = Mock()
                display_assistant_message(
                    container,
                    "```chart\n{}\n```",
                    key="history",
                    inline=False,
                    messages_key=REVIEW_CHAT,
                    question=reviewed_question(history, len(history)),
                )
                draft = container.button.call_args.kwargs["args"][1]
                self.assertIn("Par école en 2010.", draft)
                self.assertNotIn(approval, draft)

    @patch("utils.chat_session.st")
    def test_save_confirmation_is_scoped_to_the_active_thread_and_user(self, ui):
        ui.user = {"email": "reader"}
        for success in (False, True):
            future = Future()
            ui.session_state = {
                "thread_id": "current",
                "save_messages": ("current", {"email": "reader"}, future),
            }
            self.assertEqual(save_status(REVIEW_CHAT), "pending")
            future.set_result(success)
            self.assertEqual(save_status(REVIEW_CHAT), "saved" if success else "failed")
            ui.session_state["thread_id"] = "other"
            self.assertIsNone(save_status(REVIEW_CHAT))
        ui.session_state["thread_id"] = "current"
        ui.user = {"email": "another reader"}
        self.assertIsNone(save_status(REVIEW_CHAT))
