import asyncio
import os
import uuid
from typing import Annotated

import streamlit as st
from config import Config
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_community.utilities.sql_database import SQLDatabase
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from sqlalchemy import create_engine

from utils.database import save_chat_logs
from utils.utils import find_code_blocks, remove_code_blocks, execute_code_inline

APP_ICON_PATH = "images/deer.png"
USER_AVATAR_PATH = "images/avataruser.png"
WELCOME_MESSAGE = "Comment puis-je vous aider ? | How can I help you ?"
SCHEMA_TEMPLATE_PATH = os.path.join("utils", "schema_template.txt")
DEBUGGING = Config.is_debugging()


@st.cache_data
def load_schema_template() -> str:
    with open(SCHEMA_TEMPLATE_PATH, "r", encoding="utf-8") as file:
        return file.read()


@st.cache_resource
def get_sql_database():
    engine = create_engine(Config.get_database_url())
    return SQLDatabase(engine)


@st.cache_resource
def get_llm(model_name: str):
    return ChatOpenAI(
        **Config.get_openrouter_config(),
        model_name=model_name,
        temperature=0,
        max_tokens=Config.get_chat_max_output_tokens(),
        timeout=None,
        max_retries=2,
        streaming=True,
    )


schema_template = load_schema_template()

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

llm = get_llm(st.session_state.sa_selected_model)


class State(MessagesState):
    """Represents the state of our graph."""

    messages: Annotated[list[BaseMessage], add_messages]


if "db" not in st.session_state:
    st.session_state.db = get_sql_database()

if "single_messages" not in st.session_state:
    st.session_state["single_messages"] = [AIMessage(content=WELCOME_MESSAGE)]
if "thread_id" not in st.session_state:
    st.session_state["thread_id"] = str(uuid.uuid4())


def chatbot(state: State) -> dict:
    """Process user input and generate a response using the SQL toolkit."""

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

    # Setup SQL tools
    db = st.session_state.get("db") or get_sql_database()
    st.session_state.db = db

    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    tools = toolkit.get_tools()[:1]

    # Create the ReAct agent with the tools and prompt
    agent_executor = create_react_agent(llm, tools=tools, prompt=prompt)

    # Create a runnable that includes the agent
    runnable = agent_executor.with_config({"run_name": "agent"})

    # Get the response
    response = runnable.invoke(
        {
            "messages": state["messages"],
        }
    )

    # Return the updated state with the agent's response added
    return {"messages": response["messages"]}


graph_builder = StateGraph(State)
graph_builder.add_node("chatbot", chatbot)
graph_builder.add_edge(START, "chatbot")


@st.cache_resource
def cache_memory():
    return MemorySaver()


memory = cache_memory()
graph_runnable = graph_builder.compile(checkpointer=memory)


@st.fragment
def display_message_history():
    for message in st.session_state["single_messages"]:
        if isinstance(message, AIMessage):
            chat_container = st.chat_message("assistant", avatar=APP_ICON_PATH)
            
            # Check for code blocks
            code_matches = find_code_blocks(message.content)
            
            if code_matches:
                # Remove code blocks from the displayed message
                clean_content = remove_code_blocks(message.content)
                if clean_content:
                    chat_container.write(clean_content)
                
                # Display each code block with its visualization
                for match in code_matches:
                    code_content = match.group(1)
                    
                    # Try to execute the code inline to show the plot directly
                    with chat_container:
                        #st.markdown("---")
                        success = execute_code_inline(code_content)
                        
                        # Show code in an expander
                        with st.expander("📝 View Code", expanded=False):
                            st.code(code_content, language="python")
            else:
                # No code blocks, display message as is
                chat_container.write(message.content)
                
        elif isinstance(message, HumanMessage):
            st.chat_message("user", avatar=USER_AVATAR_PATH).write(message.content)


# Display current messages
display_message_history()


def _extract_text_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return ""


async def invoke_our_graph(user_input, callables, thread_id):
    if not isinstance(callables, list):
        raise TypeError("callables must be a list")

    # Properly format the input for the graph
    input_message = HumanMessage(content=user_input)

    # Create a message container for streaming that will be cleaned up after
    assistant_message = st.chat_message("assistant", avatar=APP_ICON_PATH)
    message_placeholder = assistant_message.empty()
    accumulated_content = ""

    async for event in graph_runnable.astream(
        {"messages": [input_message]},
        config={
            "callbacks": callables,
            "configurable": {"thread_id": thread_id},
        },
        stream_mode="messages",
    ):
        message_chunk, metadata = event[0], event[1]
        node_name = metadata.get("langgraph_node")

        if isinstance(message_chunk, ToolMessage) or node_name not in ("agent", "chatbot"):
            accumulated_content = ""
            message_placeholder.empty()
            continue

        if isinstance(message_chunk, AIMessage):
            content = _extract_text_content(message_chunk.content)
            if content:
                accumulated_content += content
                message_placeholder.write(accumulated_content)

    # After streaming completes, add the final message to session state if it has content
    if accumulated_content:
        ai_message = AIMessage(content=accumulated_content)
        st.session_state["single_messages"].append(ai_message)

        # Check for code blocks and display them with inline execution
        code_matches = find_code_blocks(accumulated_content)
        if code_matches:
            # Clear the placeholder and show clean content without code blocks
            clean_content = remove_code_blocks(accumulated_content)
            if clean_content:
                message_placeholder.write(clean_content)
            else:
                message_placeholder.empty()
            
            # Display each code block with its visualization
            for match in code_matches:
                code_content = match.group(1)
                
                # Execute the code inline to show the plot directly
                #assistant_message.markdown("---")
                success = execute_code_inline(code_content)
                
                # Show code in an expander
                with assistant_message.expander("📝 View Code", expanded=False):
                    st.code(code_content, language="python")

        # Force display of messages to update with the new message
        st.rerun()

    return {"messages": st.session_state["single_messages"]}


# User input handling
user_message = st.chat_input("Message ChatCapitalHumain...")
if user_message:
    # Display user message
    st.chat_message("user", avatar=USER_AVATAR_PATH).write(user_message)
    # Add to session state
    st.session_state["single_messages"].append(HumanMessage(content=user_message))

    # Process the message and display response
if st.session_state["single_messages"] and isinstance(
    st.session_state["single_messages"][-1], HumanMessage
):
    user_message = st.session_state["single_messages"][-1].content
    with st.spinner("Thinking...", show_time=True):
        # Run the async function using asyncio
        asyncio.run(invoke_our_graph(user_message, [], st.session_state["thread_id"]))

    if not DEBUGGING and st.user.get("email"):
        save_chat_logs("single_messages")
