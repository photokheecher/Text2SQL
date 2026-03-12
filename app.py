import streamlit as st
from src.chains import run_text2sql
from src.database import execute_sql
import os

st.set_page_config(page_title="Text2SQL - Smart Assistant", layout="wide")


# Persistent storage for the model/chain using Streamlit's cache
@st.cache_resource
def load_chain_on_startup():
    """Triggers the loading of LLM and retrieval chain once on startup."""
    return run_text2sql("Warmup query")  # Initialize and warm up the model


# Call the loader immediately
with st.spinner("Initializing models... (This happens only once)"):
    load_chain_on_startup()

st.title("🧠 Smart Text-to-SQL Assistant")
st.markdown(
    "Ask questions in plain English, and I'll write the SQL and show you the results!"
)

# Sidebar for Database Info and Logs
with st.sidebar:
    st.header("Database Info")
    db_path = os.path.join(os.getcwd(), "data", "main.db")
    if os.path.exists(db_path):
        st.success(f"Connected to: `{os.path.basename(db_path)}`")

        # Show tables
        tables = execute_sql("SELECT name FROM sqlite_master WHERE type='table';")
        st.write("**Tables:**", [t[0] for t in tables])

        # Sample data toggle
        if st.checkbox("Show Customers Sample"):
            sample = execute_sql("SELECT * FROM customers LIMIT 5;")
            st.dataframe(sample)
    else:
        st.error("Database not found! Please run indexing first.")

    st.divider()
    st.info("Version 1.0 - Core Text2SQL")

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "sql" in message:
            with st.expander("Show Generated SQL"):
                st.code(message["sql"], language="sql")
        if "data" in message and message["data"]:
            with st.expander("Show Result Table"):
                st.dataframe(message["data"])

# Chat Input
if prompt := st.chat_input("What would you like to know?"):
    # Clear logs and show user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing and generating query..."):
            try:
                # Run the chain
                result = run_text2sql(prompt)

                answer = result["answer"]
                sql = result["generated_sql"]

                st.markdown(answer)
                with st.expander("Show Generated SQL"):
                    st.code(sql, language="sql")

                if result.get("raw_data"):
                    with st.expander("Show Result Table"):
                        st.dataframe(result["raw_data"])

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "sql": sql,
                        "data": result.get("raw_data"),
                    }
                )
            except Exception as e:
                st.error(f"Error: {str(e)}")
