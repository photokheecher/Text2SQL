from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import FewShotPromptTemplate, PromptTemplate
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.output_parsers import StrOutputParser
from src.indexing import build_schema_index
from src.database import execute_sql

# Load environment variables (for GOOGLE_API_KEY)
load_dotenv()

# Example template for few-shot
example_prompt = PromptTemplate(
    input_variables=["question", "query"],
    template="Example Question: {question}\nSQL Query: {query}\n---",
)

# Few-shot examples tailored to the actual schema (Customers and Orders)
examples = [
    {
        "question": "Show all orders made by a customer named Alice Sharma.",
        "query": "SELECT o.order_id, o.amount, o.date, c.name, c.city FROM orders o JOIN customers c ON o.customer_id = c.id WHERE c.name = 'Alice Sharma';",
    },
    {
        "question": "What is the total number of orders and total sales for April 1, 2025?",
        "query": "SELECT COUNT(order_id) AS total_orders, SUM(amount) AS total_sales FROM orders WHERE date = '2025-04-01';",
    },
    {
        "question": "List the top 5 customers by total spending.",
        "query": "SELECT c.name, SUM(o.amount) AS total_spent FROM orders o JOIN customers c ON o.customer_id = c.id GROUP BY c.id ORDER BY total_spent DESC LIMIT 5;",
    },
    {
        "question": "Find all orders from Mumbai.",
        "query": "SELECT o.order_id, o.amount, o.date, c.name FROM orders o JOIN customers c ON o.customer_id = c.id WHERE c.city = 'Mumbai';",
    },
]

# SQL generator prompt using FewShot as requested by used
SQL_GENERATOR_PROMPT = FewShotPromptTemplate(
    examples=examples,
    example_prompt=example_prompt,
    prefix="""You are an expert SQLite assistant. Your task is to generate a valid SQL query based on the user's question and the database schema provided. Use only the information in the schema context below.

Schema Context:
{context}

Guidelines:
- Return ONLY the SQL statement as a single line of text.
- Use valid SQLite syntax.
- Do not include any Markdown formatting, code fences, or natural language.
- Format dates as 'YYYY-MM-DD'.
""",
    suffix="Now, based on the schema and examples, write a SQL query for the following:\nQuestion: {question}\nSQL Query:",
    input_variables=["context", "question"],
)
# Answer Generator Prompt
ANSWER_PROMPT_TEMPLATE = """
As a helpful data assistant, provide a concise and professionally formatted natural language summary of the following database results.

Question: {question}
SQL Query Used: {generated_query}
Query Result: {query_result}

Guidelines for your summary:
- Use Markdown for better readability (e.g., **bold** key values, bullet points for lists).
- If the result contains multiple rows, use a bulleted list or a Markdown table if appropriate.
- Be precise and do not mention technical details like SQL syntax in your natural language answer.
- If no results are found, state that clearly and politely.

Your Summary:
"""


def get_llm():
    """Initializes the Gemini LLM via API."""
    return ChatGoogleGenerativeAI(
        model="gemini-2.5-flash-lite",
        temperature=0,
        max_tokens=None,
        timeout=None,
        max_retries=2,
    )


def get_sql_rag_chain():
    """Builds and returns the Text2SQL RAG chain."""
    print("--- Loading LLM and Building RAG Chain ---")
    retriever = build_schema_index().as_retriever(search_kwargs={"k": 2})

    # SQL Generation Chain
    def format_docs(docs):
        return "\n\n".join(doc.page_content for doc in docs)

    sql_chain = (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | SQL_GENERATOR_PROMPT
        | get_llm()
        | StrOutputParser()
        | RunnableLambda(
            lambda x: x.strip().replace("```sql", "").replace("```", "").split(";")[0]
            + ";"
        )
    )

    # Final Answer Chain
    answer_prompt = PromptTemplate.from_template(ANSWER_PROMPT_TEMPLATE)

    def execute_and_format(inputs):
        question = inputs["question"]
        query = inputs["generated_query"]
        try:
            results = execute_sql(query)
            query_result = "\n".join(str(row) for row in results)
            raw_data = [dict(row._mapping) for row in results]
        except Exception as e:
            query_result = f"Error executing SQL: {str(e)}"
            raw_data = []

        return {
            "question": question,
            "generated_query": query,
            "query_result": query_result,
            "raw_data": raw_data,
        }

    chain = (
        {"generated_query": sql_chain, "question": RunnablePassthrough()}
        | RunnableLambda(execute_and_format)
        | {
            "answer": answer_prompt | get_llm() | StrOutputParser(),
            "sql": lambda x: x["generated_query"],
            "results": lambda x: x["query_result"],
            "raw_results": lambda x: x.get("raw_data", []),
        }
    )

    return chain


def run_text2sql(question: str):
    """Entry point for Version 1 (No Entity Correction)."""
    # This now uses the cached chain
    chain = get_sql_rag_chain()

    # Invoke returns the dict {answer, sql, results}
    result = chain.invoke(question)

    return {
        "original_question": question,
        "answer": result["answer"],
        "generated_sql": result["sql"],
        "query_results": result["results"],
        "raw_data": result["raw_results"],
    }
