
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


# Database location
BASE_DIR = Path(__file__).resolve().parent.parent
# SYNTH_DB_PATH lets tests and deployments point at another database file.
DB_PATH = Path(os.getenv("SYNTH_DB_PATH", BASE_DIR / "database" / "synthetic_users.db"))
DB_DIR = DB_PATH.parent


class UserMemory:

    def __init__(self, user_id="default-user", db_path=None):

        if not user_id:
            raise ValueError("User ID cannot be empty")

        self.user_id = str(user_id)
        self.db_path = Path(db_path) if db_path else DB_PATH

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_database(self):

        with self._connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_memories (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    user_id TEXT NOT NULL,

                    question TEXT NOT NULL,

                    answer TEXT NOT NULL,

                    created_at TEXT NOT NULL

                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_user_memories_user_id
                ON user_memories(user_id)
            """)

    def add_memory(self, question, answer):

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty")

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Answer cannot be empty")

        timestamp = datetime.now(
            timezone.utc
        ).isoformat()

        with self._connect() as connection:

            cursor = connection.execute("""
                INSERT INTO user_memories
                (user_id, question, answer, created_at)

                VALUES (?, ?, ?, ?)
            """, (
                self.user_id,
                question.strip(),
                answer.strip(),
                timestamp
            ))

            return cursor.lastrowid

    def show_memory(self):

        with self._connect() as connection:

            records = connection.execute("""
                SELECT question, answer, created_at

                FROM user_memories

                WHERE user_id = ?

                ORDER BY id ASC
            """, (self.user_id,)).fetchall()

        return [
            {
                "questions": record["question"],
                "answer": record["answer"],
                "created_at": record["created_at"]
            }
            for record in records
        ]

    def clear_memory(self):

        with self._connect() as connection:

            connection.execute("""
                DELETE FROM user_memories

                WHERE user_id = ?
            """, (self.user_id,))


if __name__ == "__main__":

    memory = UserMemory(user_id="test-user-001")

    memory.add_memory(
        "What is your shopping budget?",
        "My budget is 2000."
    )

    memory.add_memory(
        "Which category do you prefer?",
        "Electronics."
    )

    print("\nUSER MEMORY HISTORY")
    print("=" * 40)

    for item in memory.show_memory():
        print(item)
