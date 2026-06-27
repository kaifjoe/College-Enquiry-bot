from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash


APP_CONFIG: dict[str, Any] = {}
APP_BACKEND = "mysql"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQLITE_DB_PATH = PROJECT_ROOT / "college_enquiry.sqlite3"


CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

CREATE_FAQS_TABLE = """
CREATE TABLE IF NOT EXISTS faqs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    question VARCHAR(255) NOT NULL,
    answer TEXT NOT NULL,
    category VARCHAR(80) NOT NULL DEFAULT 'General',
    keywords VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
)
"""

CREATE_HISTORY_TABLE = """
CREATE TABLE IF NOT EXISTS chat_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    matched_faq_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_chat_history_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_chat_history_faq FOREIGN KEY (matched_faq_id) REFERENCES faqs(id) ON DELETE SET NULL
)
"""

SQLITE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
"""

SQLITE_FAQS_TABLE = """
CREATE TABLE IF NOT EXISTS faqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'General',
    keywords TEXT DEFAULT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
)
"""

SQLITE_HISTORY_TABLE = """
CREATE TABLE IF NOT EXISTS chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    matched_faq_id INTEGER NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (matched_faq_id) REFERENCES faqs(id) ON DELETE SET NULL
)
"""

DEFAULT_USERS = [
    ("admin", "Administrator", "admin123", "admin"),
    ("student1", "Student One", "student123", "student"),
]

DEFAULT_FAQS = [
    (
        "What is the admission process?",
        "Admission is completed through the online application form, document verification, and fee payment after merit list approval.",
        "Admissions",
        "admission,apply,process,documents,merit",
    ),
    (
        "How much are the course fees?",
        "Fee details vary by program. Please check the fee structure page or contact the admissions office for the latest semester-wise breakdown.",
        "Fees",
        "fees,fee,course charges,tuition",
    ),
    (
        "Which courses are available?",
        "The college offers undergraduate and postgraduate programs in Computer Science, Commerce, Arts, and Science streams.",
        "Courses",
        "courses,programs,subjects,degree",
    ),
    (
        "What are the college timings?",
        "The college works from 9:00 AM to 4:00 PM on weekdays. Office hours may differ during exams and holidays.",
        "Timings",
        "timings,time,working hours,office hours",
    ),
]

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "at",
    "be",
    "can",
    "for",
    "how",
    "i",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "tell",
    "the",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "with",
    "would",
    "you",
    "your",
}


def _connection_config(include_database: bool = True) -> dict[str, Any]:
    config = {
        "host": APP_CONFIG["MYSQL_HOST"],
        "port": APP_CONFIG["MYSQL_PORT"],
        "user": APP_CONFIG["MYSQL_USER"],
        "password": APP_CONFIG["MYSQL_PASSWORD"],
    }
    if include_database:
        config["database"] = APP_CONFIG["MYSQL_DATABASE"]
    return config


def _translate_query(query: str) -> str:
    return query.replace("%s", "?")


class SQLiteCursorProxy:
    def __init__(self, cursor: sqlite3.Cursor):
        self._cursor = cursor

    def execute(self, query: str, params: tuple[Any, ...] = ()):
        return self._cursor.execute(_translate_query(query), params)

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def close(self):
        self._cursor.close()

    def __getattr__(self, item: str):
        return getattr(self._cursor, item)


@contextmanager
def get_connection(include_database: bool = True):
    if not APP_CONFIG:
        raise RuntimeError("Application config has not been initialized.")

    if APP_BACKEND == "sqlite":
        connection = sqlite3.connect(SQLITE_DB_PATH)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()
        return

    connection = mysql.connector.connect(**_connection_config(include_database=include_database))
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def get_cursor(dictionary: bool = True, include_database: bool = True):
    with get_connection(include_database=include_database) as connection:
        if APP_BACKEND == "sqlite":
            cursor = SQLiteCursorProxy(connection.cursor())
        else:
            cursor = connection.cursor(dictionary=dictionary)
        try:
            yield connection, cursor
        finally:
            cursor.close()


def _seed_defaults(cursor, placeholder: str) -> None:
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        for username, full_name, password, role in DEFAULT_USERS:
            cursor.execute(
                f"INSERT INTO users (username, full_name, password_hash, role) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder})",
                (username, full_name, generate_password_hash(password), role),
            )

    cursor.execute("SELECT COUNT(*) FROM faqs")
    if cursor.fetchone()[0] == 0:
        for question, answer, category, keywords in DEFAULT_FAQS:
            cursor.execute(
                f"INSERT INTO faqs (question, answer, category, keywords) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder})",
                (question, answer, category, keywords),
            )


def _ensure_sqlite_database() -> None:
    global APP_BACKEND
    APP_BACKEND = "sqlite"

    SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(SQLITE_DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        cursor = connection.cursor()
        cursor.execute(SQLITE_USERS_TABLE)
        cursor.execute(SQLITE_FAQS_TABLE)
        cursor.execute(SQLITE_HISTORY_TABLE)
        _seed_defaults(cursor, "?")
        connection.commit()
    finally:
        connection.close()


def ensure_database(config: dict[str, Any]) -> None:
    global APP_BACKEND
    APP_CONFIG.clear()
    APP_CONFIG.update(config)

    try:
        server_connection = mysql.connector.connect(
            host=config["MYSQL_HOST"],
            port=config["MYSQL_PORT"],
            user=config["MYSQL_USER"],
            password=config["MYSQL_PASSWORD"],
        )
    except Error:
        _ensure_sqlite_database()
        return

    try:
        cursor = server_connection.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{config['MYSQL_DATABASE']}`")
        cursor.execute(f"USE `{config['MYSQL_DATABASE']}`")
        cursor.execute(CREATE_USERS_TABLE)
        cursor.execute(CREATE_FAQS_TABLE)
        cursor.execute(CREATE_HISTORY_TABLE)
        server_connection.commit()

        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            for username, full_name, password, role in DEFAULT_USERS:
                cursor.execute(
                    "INSERT INTO users (username, full_name, password_hash, role) VALUES (%s, %s, %s, %s)",
                    (username, full_name, generate_password_hash(password), role),
                )

        cursor.execute("SELECT COUNT(*) FROM faqs")
        if cursor.fetchone()[0] == 0:
            for question, answer, category, keywords in DEFAULT_FAQS:
                cursor.execute(
                    "INSERT INTO faqs (question, answer, category, keywords) VALUES (%s, %s, %s, %s)",
                    (question, answer, category, keywords),
                )

        server_connection.commit()
    finally:
        server_connection.close()

    APP_BACKEND = "mysql"


def normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9\s]", " ", value.lower()).strip()


def tokenize(value: str) -> set[str]:
    return {word for word in normalize_text(value).split() if word and word not in STOP_WORDS}


def fetch_user(username: str) -> dict[str, Any] | None:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        return cursor.fetchone()


def fetch_user_by_id(user_id: int) -> dict[str, Any] | None:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT id, username, full_name, role, created_at FROM users WHERE id = %s", (user_id,))
        return cursor.fetchone()


def list_faqs() -> list[dict[str, Any]]:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT * FROM faqs ORDER BY category, id DESC")
        return cursor.fetchall()


def get_faq(faq_id: int) -> dict[str, Any] | None:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT * FROM faqs WHERE id = %s", (faq_id,))
        return cursor.fetchone()


def create_faq(question: str, answer: str, category: str, keywords: str | None) -> None:
    with get_cursor() as (connection, cursor):
        cursor.execute(
            "INSERT INTO faqs (question, answer, category, keywords) VALUES (%s, %s, %s, %s)",
            (question, answer, category, keywords),
        )
        connection.commit()


def update_faq(faq_id: int, question: str, answer: str, category: str, keywords: str | None) -> None:
    with get_cursor() as (connection, cursor):
        cursor.execute(
            """
            UPDATE faqs
            SET question = %s, answer = %s, category = %s, keywords = %s
            WHERE id = %s
            """,
            (question, answer, category, keywords, faq_id),
        )
        connection.commit()


def delete_faq(faq_id: int) -> None:
    with get_cursor() as (connection, cursor):
        cursor.execute("DELETE FROM faqs WHERE id = %s", (faq_id,))
        connection.commit()


def save_history(user_id: int, question: str, answer: str, matched_faq_id: int | None) -> None:
    with get_cursor() as (connection, cursor):
        cursor.execute(
            "INSERT INTO chat_history (user_id, question, answer, matched_faq_id) VALUES (%s, %s, %s, %s)",
            (user_id, question, answer, matched_faq_id),
        )
        connection.commit()


def list_history(user_id: int | None = None) -> list[dict[str, Any]]:
    query = """
        SELECT h.id, h.question, h.answer, h.created_at, h.matched_faq_id,
               u.username, u.full_name, u.role
        FROM chat_history h
        INNER JOIN users u ON u.id = h.user_id
    """
    params: tuple[Any, ...] = ()
    if user_id is not None:
        query += " WHERE h.user_id = %s"
        params = (user_id,)
    query += " ORDER BY h.created_at DESC, h.id DESC"

    with get_cursor() as (_, cursor):
        cursor.execute(query, params)
        return cursor.fetchall()


def count_users() -> int:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT COUNT(*) AS total FROM users")
        return int(cursor.fetchone()["total"])


def count_faqs() -> int:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT COUNT(*) AS total FROM faqs")
        return int(cursor.fetchone()["total"])


def count_history() -> int:
    with get_cursor() as (_, cursor):
        cursor.execute("SELECT COUNT(*) AS total FROM chat_history")
        return int(cursor.fetchone()["total"])


def answer_question(question: str) -> tuple[str, int | None]:
    faqs = list_faqs()
    cleaned_question = normalize_text(question)
    question_tokens = tokenize(question)

    best_score = 0.0
    best_answer = "I could not find an exact answer for that. Please ask about admissions, fees, courses, timings, or contact the office for more help."
    best_faq_id = None

    for faq in faqs:
        faq_question = faq["question"]
        faq_answer = faq["answer"]
        faq_id = faq["id"]
        faq_tokens = tokenize(faq_question)
        faq_keywords = set()
        if faq["keywords"]:
            faq_keywords = {token.strip() for token in faq["keywords"].split(",") if token.strip()}

        overlap = len(question_tokens & faq_tokens)
        keyword_hits = len(question_tokens & faq_keywords)
        similarity = SequenceMatcher(None, cleaned_question, normalize_text(faq_question)).ratio()
        score = (similarity * 0.6) + (overlap * 0.2) + (keyword_hits * 0.2)

        if cleaned_question in normalize_text(faq_question) or normalize_text(faq_question) in cleaned_question:
            score += 0.4

        if score > best_score:
            best_score = score
            best_answer = faq_answer
            best_faq_id = faq_id

    if best_score < 0.35:
        return best_answer, None
    return best_answer, best_faq_id
