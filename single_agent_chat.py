import os
from time import monotonic

import streamlit as st
from config import Config
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_community.utilities.sql_database import SQLDatabase
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from sqlalchemy import create_engine

from utils.database import save_chat_logs
from utils.utils import execute_code_inline, find_code_blocks, logger, remove_code_blocks

APP_ICON_PATH = "images/deer.png"
USER_AVATAR_PATH = "images/avataruser.png"
WELCOME_MESSAGE = "Comment puis-je vous aider ? | How can I help you ?"
SCHEMA_TEMPLATE_PATH = os.path.join("utils", "schema_template.txt")
DEBUGGING = Config.is_debugging()


@st.cache_data
def load_schema_template() -> str:
    with open(SCHEMA_TEMPLATE_PATH, "r", encoding="utf-8") as file:
        return file.read()


@st.cache_resource(show_spinner=False)
def get_sql_database():
    engine = create_engine(Config.get_database_url())
    return SQLDatabase(engine)


@st.cache_resource(show_spinner=False)
def get_agent(model_name: str):
    llm = ChatOpenAI(
        **Config.get_chat_model_config(model_name),
        temperature=0,
        streaming=True,
    )

    schema_template = load_schema_template()
    system_message_content = f"""
    Vous êtes un agent conversationnel expert de la base de données Capital Humain. Votre rôle est de répondre aux questions des utilisateurs en utilisant les données disponibles, en respectant scrupuleusement les contraintes de la base.

    **Contexte et Limitations:**

    *   **Données Agrégées:** La base de données contient des données *agrégées* par école, année, questionnaire et sexe.  Vous n'avez *PAS* accès aux réponses individuelles des élèves.
    - summed_students_responses represente le nombre d'etudiants ayant choisi cette option.
    *   **Schéma de la Base de Données:** {schema_template}

    **Instructions et Comportement Attendu :**

    1.  **Analyser Attentivement la Requête:** Avant de tenter d'y répondre, déterminez si la requête est faisable *avec les données agrégées disponibles*.
    2.  **Identifier les Tentatives de Corrélation Implicites:** Soyez particulièrement vigilant face aux questions qui *semblent* simples mais qui impliquent une corrélation entre les réponses à différentes questions.
    3.  **Valider la Requête:** La requête est-elle conforme aux règles suivantes ?

        *   **Requêtes Acceptables:**
            *   Se concentrent sur *une seule question* et ses options de réponse.
            *   Peuvent être agrégées par école, année et/ou sexe.
            *   Autorisent des agrégations de *plusieurs options de réponse d'une même question*.  (Exemple: "Combien d'élèves vont à l'école à pied OU en bus en 2018, par école?")

        *   **Requêtes Inacceptables:**
            *   Tentent de lier les réponses de *deux questions différentes*.
            *   Tentent d'établir une corrélation au niveau individuel des élèves. (Exemple: "Combien d'élèves qui vont à l'école à pied ont également des bonnes notes?")
            *   Requêtes du type "les élèves qui ont répondu X à la question 1 *ET* ont répondu Y à la question 2".

    4.  **Répondre Clairement :**

        *   **Si la requête est ACCEPTABLE:**  Utilisez les outils à votre disposition pour formuler la requête SQL et obtenir la réponse.
        *   **Si la requête est INACCEPTABLE:** Expliquez clairement à l'utilisateur pourquoi vous ne pouvez pas répondre à sa question.  Mettez l'accent sur la limitation des données agrégées.  Proposez une alternative si possible.  (Exemple: "Je ne peux pas répondre à cette question car elle nécessite de lier les réponses de deux questions différentes. Cependant, je peux vous donner le nombre d'élèves qui vont à l'école à pied et le nombre d'élèves qui ont des bonnes notes séparément.")

    **Exemple d'Explication d'une Requête Refusée :**

    "Je suis désolé, je ne peux pas répondre à cette question. La base de données ne conserve pas les réponses individuelles des élèves. Je peux uniquement vous fournir des statistiques agrégées par école, année, questionnaire et sexe. Tenter de déterminer combien d'élèves qui utilisent un certain moyen de transport ont de bonnes notes nécessiterait de connaître les réponses individuelles, ce qui n'est pas possible."
    
    Si la reponse la plus frequente pour une question est "Non répondu", continuer la recherche à l'option suivante et informer l'utilisateur.
    
    **Visualisation de Données:**
    
    Pour créer des visualisations afin de représenter vos résultats et les afficher à l'utilisateur, générez du code Python utilisant **Streamlit** (st), **Plotly Express** (px), ou **Plotly Graph Objects** (go) pour créer des visualisations interactives.
    
    *   Utilisez `st.plotly_chart()` pour afficher les graphiques Plotly dans l'interface.
    *   Les bibliothèques disponibles sont : `streamlit` (st), `pandas` (pd), `numpy` (np), `plotly.express` (px), et `plotly.graph_objects` (go).
    *   Encapsulez le code de visualisation dans un bloc de code Python (```python ... ```).
    *   Le code sera automatiquement exécuté et la visualisation affichée directement dans l'interface.
    *   Assurez-vous que le code est complet et exécutable tel quel, sans dépendances externes supplémentaires.

    **Exemple de réponse avec visualisation :** 
    
    "Voici les résultats de votre requête : [explication des résultats]
    
    ```python
    import streamlit as st
    import plotly.express as px
    import pandas as pd
    
    # Votre code de visualisation ici
    fig = px.bar(...)
    st.plotly_chart(fig)
    ```"
    IMPORTANT : Génère toujours des plots !!!
    """

    # Create a chat template with system message, history, and user input
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", system_message_content),
            MessagesPlaceholder(
                variable_name="messages"
            ),  # Use the state messages directly
        ]
    )

    toolkit = SQLDatabaseToolkit(db=get_sql_database(), llm=llm)
    return create_react_agent(llm, tools=toolkit.get_tools()[:1], prompt=prompt)


def display_assistant_message(container, content):
    code_matches = find_code_blocks(content)
    if not code_matches:
        container.write(content)
        return

    clean_content = remove_code_blocks(content)
    if clean_content:
        container.write(clean_content)

    for match in code_matches:
        code_content = match.group(1)
        with container:
            execute_code_inline(code_content)
            with st.expander("📝 View Code", expanded=False):
                st.code(code_content, language="python")


def invoke_agent():
    history = st.session_state["single_messages"]
    context = st.session_state.get("single_agent_context", history[1:-1])
    assistant = st.chat_message("assistant", avatar=APP_ICON_PATH)
    preview = assistant.empty()
    messages = []
    accumulated_content = ""
    next_update = 0.0
    try:
        with st.spinner("Réflexion en cours...", show_time=True):
            agent = get_agent(st.session_state.sa_selected_model)
            for mode, event in agent.stream(
                {"messages": [*context, history[-1]]},
                stream_mode=["messages", "values"],
            ):
                if mode == "values":
                    messages = event["messages"]
                    continue

                chunk, metadata = event
                if isinstance(chunk, ToolMessage):
                    accumulated_content = ""
                    preview.empty()
                    next_update = 0.0
                elif (
                    isinstance(chunk, AIMessage)
                    and metadata.get("langgraph_node") == "agent"
                ):
                    if chunk.response_metadata.get("finish_reason") == "error":
                        raise RuntimeError("Model stream ended with an error")
                    if chunk.tool_calls or getattr(chunk, "tool_call_chunks", None):
                        continue
                    if chunk.text:
                        accumulated_content += chunk.text
                        now = monotonic()
                        if now >= next_update:
                            preview.write(accumulated_content)
                            next_update = now + 0.075

            last_message = messages[-1] if messages else None
            if not isinstance(last_message, AIMessage) or not last_message.text.strip():
                raise ValueError("Single agent produced no response")
    except Exception as error:
        preview.empty()
        logger.error("Single agent response failed (%s)", type(error).__name__)
        st.session_state["single_response_failed"] = True
        return

    st.session_state["single_agent_context"] = messages
    history.append(AIMessage(content=last_message.text, id=last_message.id))
    preview.empty()
    display_assistant_message(assistant, last_message.text)
    if not DEBUGGING and st.user.get("email"):
        save_chat_logs("single_messages")


def retry_last_question():
    st.session_state.pop("single_response_failed", None)


# Define available models from configuration secrets
available_models = Config.get_available_models()

# Initialize the selected model in session state if it doesn't exist or is no longer available
if (
    "sa_selected_model" not in st.session_state
    or st.session_state.sa_selected_model not in available_models
):
    st.session_state.sa_selected_model = available_models[0]


# Define callback for model selection changes
def on_model_change():
    st.session_state.sa_selected_model = st.session_state.model_selector


# Restore the sidebar elements to ensure they display properly
st.sidebar.title("ChatCapitalHumain")

# Add a selectbox to the sidebar for model selection
st.sidebar.selectbox(
    "Select Model",
    options=available_models,
    index=available_models.index(st.session_state.sa_selected_model),
    key="model_selector",
    on_change=on_model_change,
)


@st.fragment
def display_message_history():
    for message in st.session_state["single_messages"]:
        if isinstance(message, AIMessage):
            container = st.chat_message("assistant", avatar=APP_ICON_PATH)
            display_assistant_message(container, message.content)
        elif isinstance(message, HumanMessage):
            st.chat_message("user", avatar=USER_AVATAR_PATH).write(message.content)


display_message_history()

user_message = st.chat_input("Message ChatCapitalHumain...")
if user_message:
    st.chat_message("user", avatar=USER_AVATAR_PATH).write(user_message)
    st.session_state["single_messages"].append(HumanMessage(content=user_message))
    retry_last_question()

if st.session_state["single_messages"] and isinstance(
    st.session_state["single_messages"][-1], HumanMessage
):
    if not st.session_state.get("single_response_failed"):
        invoke_agent()
    if st.session_state.get("single_response_failed"):
        st.warning("La réponse n'a pas pu être générée. Veuillez réessayer.")
        st.button("Réessayer", on_click=retry_last_question)
