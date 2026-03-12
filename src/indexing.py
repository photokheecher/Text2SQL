import yaml
import os
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from src.database import execute_sql

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
SCHEMA_PATH = os.path.join(BASE_DIR, "data", "schema_docs.yaml")
CHROMA_PATH = os.path.join(BASE_DIR, "data", "chroma_db")


def load_schema_docs():
    """Loads the schema documentation from YAML."""
    with open(SCHEMA_PATH, "r") as f:
        return yaml.safe_load(f)


def get_schema_documents():
    """Converts the schema YAML into LangChain Document objects."""
    schema_yaml = load_schema_docs()
    docs = []
    for table in schema_yaml["database"]["tables"]:
        content = f"Table: {table['name']}\nDescription: {table['description']}\n"
        for col in table["columns"]:
            content += f"- {col['name']}: {col['description']}\n"
        docs.append(
            Document(
                page_content=content,
                metadata={"source": table["name"], "type": "schema"},
            )
        )
    return docs


def get_embeddings():
    """Returns the embedding model, cached locally."""
    model_name = "sentence-transformers/all-MiniLM-L6-v2"
    return HuggingFaceEmbeddings(model_name=model_name)


def build_schema_index():
    """Builds or loads the schema vector store."""
    embeddings = get_embeddings()
    docs = get_schema_documents()
    if os.path.exists(CHROMA_PATH):
        return Chroma(persist_directory=CHROMA_PATH, embedding_function=embeddings)

    vectordb = Chroma.from_documents(
        documents=docs, embedding=embeddings, persist_directory=CHROMA_PATH
    )
    return vectordb


if __name__ == "__main__":
    # Initialize indexes
    print("Initializing Schema Index...")
    build_schema_index()
    print("Indexing complete.")
