import streamlit as st

from config import Config
from utils.chat_session import (
    DIRECT_CHAT,
    REVIEW_CHAT,
    confirm_new_chat,
    initialize_chats,
    show_chat_composer,
)
from utils.database import show_save_status
from utils.schema import show_questions_in_sidebar, show_schema_in_sidebar
from utils.sidebar import enable_login
from utils.sidebar_search import search_questions

APP_ICON_PATH = "images/deer.png"
st.set_page_config(page_title="Capital Humain", page_icon=APP_ICON_PATH)

DEBUGGING = Config.is_debugging()


def main():
    initialize_chats()
    st.logo(APP_ICON_PATH, icon_image=APP_ICON_PATH, size="large")
    direct = st.Page("single_agent_chat.py", title="Réponse directe")
    review = st.Page("multi_agent_chat.py", title="Valider avant l’analyse")
    page = st.navigation([direct, review])
    messages_key = DIRECT_CHAT if page == direct else REVIEW_CHAT

    with st.sidebar:
        st.html(
            "<small>L’envoi lance l’analyse.</small>"
            if messages_key == DIRECT_CHAT
            else "<small>Vérifiez la demande avant l’analyse.</small>"
        )

        if st.button("Nouveau chat", icon=":material/edit_square:", width="stretch"):
            confirm_new_chat(messages_key)

        search_questions(messages_key)
        show_questions_in_sidebar()

        if not DEBUGGING:
            enable_login(messages_key)
        elif st.toggle("Infos de débogage", key="show_debug_panel"):
            for key in sorted(st.session_state.keys()):
                with st.expander(f"Key: {key}"):
                    st.write(st.session_state[key])
            show_schema_in_sidebar()

        st.html("<small>© R. Ghali et S. A. Selouani 2025.</small>")

    # The entry point owns the widget so changing pages keeps the browser draft.
    st.session_state.survey_prompt = show_chat_composer(messages_key)
    page.run()
    if not DEBUGGING:
        show_save_status(messages_key)


if __name__ == "__main__":
    main()
