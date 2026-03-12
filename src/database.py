import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Path to the SQLite database
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "main.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Global engine and sessionmaker
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def execute_sql(sql: str):
    """Executes a SQL query and returns the results."""
    session = SessionLocal()
    try:
        result = session.execute(text(sql)).fetchall()
        return result
    finally:
        session.close()


if __name__ == "__main__":
    # Quick test
    try:
        res = execute_sql("SELECT name FROM customers LIMIT 5;")
        print("Sample customers:", res)
    except Exception as e:
        print("Error connecting to database:", e)
