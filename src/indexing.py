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
ENTITY_PATH = os.path.join(BASE_DIR, "data", "entity_db")
MODEL_CACHE_DIR = os.path.join(BASE_DIR, "models")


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
    return HuggingFaceEmbeddings(model_name=model_name, cache_folder=MODEL_CACHE_DIR)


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


def build_entity_index():
    """Indexes unique entity values (names, cities) for auto-correction."""
    embeddings = get_embeddings()

    # Check if index already exists
    if os.path.exists(ENTITY_PATH):
        return Chroma(persist_directory=ENTITY_PATH, embedding_function=embeddings)

    print("Building entity index from database...")
    # Fetch unique names and cities
    names = [row[0] for row in execute_sql("SELECT DISTINCT name FROM customers")]
    cities = [row[0] for row in execute_sql("SELECT DISTINCT city FROM customers")]

    entity_docs = []
    for name in names:
        entity_docs.append(Document(page_content=name, metadata={"type": "name"}))
    for city in cities:
        entity_docs.append(Document(page_content=city, metadata={"type": "city"}))

    vectordb = Chroma.from_documents(
        documents=entity_docs, embedding=embeddings, persist_directory=ENTITY_PATH
    )
    return vectordb


if __name__ == "__main__":
    # Initialize indexes
    print("Initializing Schema Index...")
    build_schema_index()
    print("Initializing Entity Index...")
    build_entity_index()
    print("Indexing complete.")
