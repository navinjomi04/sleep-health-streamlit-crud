"""Database operations for the Sleep Health & Lifestyle dashboard."""

import csv
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = BASE_DIR / "sleep_health.db"
CSV_PATH = BASE_DIR / "sleep_health_lifestyle_dataset.csv"
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = "root123"
MYSQL_DATABASE = "sleep_health_db"

COLUMNS = (
    "person_id",
    "gender",
    "age",
    "occupation",
    "sleep_duration",
    "quality_of_sleep",
    "stress_level",
    "daily_steps",
    "sleep_disorder",
)
EDITABLE_COLUMNS = COLUMNS[1:]
INSERT_SQL = (
    "INSERT INTO sleep_records "
    "(person_id, gender, age, occupation, sleep_duration, quality_of_sleep, "
    "stress_level, daily_steps, sleep_disorder) VALUES ({})"
)


class DatabaseOperationError(RuntimeError):
    """A database or driver error reported by a public database operation."""


def _normalize_db_type(db_type: str) -> str:
    normalized = db_type.strip().lower()
    if normalized not in {"sqlite", "mysql"}:
        raise ValueError("db_type must be 'SQLite' or 'MySQL'.")
    return normalized


def _mysql_connector() -> Any:
    try:
        import mysql.connector
    except ImportError as error:
        raise DatabaseOperationError(
            "MySQL support requires mysql-connector-python. "
            "Install the packages listed in requirements.txt."
        ) from error
    return mysql.connector


def _connect(db_type: str) -> Any:
    if _normalize_db_type(db_type) == "sqlite":
        return sqlite3.connect(str(SQLITE_PATH))

    connector = _mysql_connector()
    return connector.connect(
        host=MYSQL_HOST,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
    )


@contextmanager
def _session(db_type: str) -> Iterator[tuple[Any, Any]]:
    connection = None
    cursor = None
    try:
        connection = _connect(db_type)
        cursor = connection.cursor()
        yield connection, cursor
    except Exception as error:
        if connection is not None:
            connection.rollback()
        if isinstance(error, (ValueError, TypeError)):
            raise
        raise DatabaseOperationError(str(error)) from error
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def initialize_database(db_type: str) -> None:
    """Create the database (MySQL) and table when they do not exist."""
    database_type = _normalize_db_type(db_type)
    if database_type == "mysql":
        connector = _mysql_connector()
        server_connection = None
        server_cursor = None
        try:
            server_connection = connector.connect(
                host=MYSQL_HOST, user=MYSQL_USER, password=MYSQL_PASSWORD
            )
            server_cursor = server_connection.cursor()
            server_cursor.execute(
                "CREATE DATABASE IF NOT EXISTS sleep_health_db "
                "CHARACTER SET utf8mb4"
            )
            server_connection.commit()
        except Exception as error:
            if server_connection is not None:
                server_connection.rollback()
            raise DatabaseOperationError(str(error)) from error
        finally:
            try:
                if server_cursor is not None:
                    server_cursor.close()
            finally:
                if server_connection is not None:
                    server_connection.close()

    with _session(database_type) as (connection, cursor):
        if database_type == "sqlite":
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS sleep_records (
                    person_id INTEGER PRIMARY KEY,
                    gender TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    occupation TEXT NOT NULL,
                    sleep_duration REAL NOT NULL,
                    quality_of_sleep REAL NOT NULL,
                    stress_level INTEGER NOT NULL,
                    daily_steps INTEGER NOT NULL,
                    sleep_disorder TEXT NOT NULL
                )
                """
            )
        else:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS sleep_records (
                    person_id INT PRIMARY KEY,
                    gender VARCHAR(30) NOT NULL,
                    age INT NOT NULL,
                    occupation VARCHAR(120) NOT NULL,
                    sleep_duration DOUBLE NOT NULL,
                    quality_of_sleep DOUBLE NOT NULL,
                    stress_level INT NOT NULL,
                    daily_steps INT NOT NULL,
                    sleep_disorder VARCHAR(50) NOT NULL
                )
                """
            )
            cursor.execute(
                "SHOW COLUMNS FROM sleep_records LIKE %s",
                ("quality_of_sleep",),
            )
            quality_column = cursor.fetchone()
            if quality_column and "int" in str(quality_column[1]).lower():
                cursor.execute(
                    "ALTER TABLE sleep_records "
                    "MODIFY quality_of_sleep DOUBLE NOT NULL"
                )
        connection.commit()


def test_connection(db_type: str) -> bool:
    """Return True when the selected database accepts a simple query."""
    with _session(db_type) as (_, cursor):
        placeholder = "?" if _normalize_db_type(db_type) == "sqlite" else "%s"
        cursor.execute("SELECT " + placeholder, (1,))
        return cursor.fetchone()[0] == 1


def _validated_record(record_dict: dict[str, Any]) -> dict[str, Any]:
    required = set(COLUMNS)
    missing = required.difference(record_dict)
    if missing:
        raise ValueError("Missing record fields: " + ", ".join(sorted(missing)))

    record = {
        "person_id": int(record_dict["person_id"]),
        "gender": str(record_dict["gender"]).strip(),
        "age": int(record_dict["age"]),
        "occupation": str(record_dict["occupation"]).strip(),
        "sleep_duration": float(record_dict["sleep_duration"]),
        "quality_of_sleep": float(record_dict["quality_of_sleep"]),
        "stress_level": int(record_dict["stress_level"]),
        "daily_steps": int(record_dict["daily_steps"]),
        "sleep_disorder": str(record_dict["sleep_disorder"]).strip() or "None",
    }

    if record["person_id"] < 1:
        raise ValueError("Person ID must be a positive integer.")
    if not record["gender"]:
        raise ValueError("Gender cannot be empty.")
    if not 1 <= record["age"] <= 120:
        raise ValueError("Age must be between 1 and 120.")
    if not record["occupation"]:
        raise ValueError("Occupation cannot be empty.")
    if not 0 <= record["sleep_duration"] <= 24:
        raise ValueError("Sleep duration must be between 0 and 24 hours.")
    if not 1 <= record["quality_of_sleep"] <= 10:
        raise ValueError("Quality of sleep must be between 1 and 10.")
    if not 1 <= record["stress_level"] <= 10:
        raise ValueError("Stress level must be between 1 and 10.")
    if not 0 <= record["daily_steps"] <= 100000:
        raise ValueError("Daily steps must be between 0 and 100,000.")
    return record


def _record_from_row(row: tuple[Any, ...] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(zip(COLUMNS, row))


def insert_record(db_type: str, record_dict: dict[str, Any]) -> None:
    record = _validated_record(record_dict)
    placeholder = "?" if _normalize_db_type(db_type) == "sqlite" else "%s"
    query = INSERT_SQL.format(", ".join(placeholder for _ in COLUMNS))
    with _session(db_type) as (connection, cursor):
        cursor.execute(query, tuple(record[column] for column in COLUMNS))
        connection.commit()


def fetch_all_records(db_type: str) -> list[dict[str, Any]]:
    with _session(db_type) as (_, cursor):
        cursor.execute(
            "SELECT person_id, gender, age, occupation, sleep_duration, "
            "quality_of_sleep, stress_level, daily_steps, sleep_disorder "
            "FROM sleep_records ORDER BY person_id"
        )
        return [dict(zip(COLUMNS, row)) for row in cursor.fetchall()]


def search_and_filter_records(
    db_type: str,
    search_text: str = "",
    occupation: str | None = None,
    disorder: str | None = None,
    min_sleep: float | None = None,
    max_stress: int | None = None,
) -> list[dict[str, Any]]:
    database_type = _normalize_db_type(db_type)
    placeholder = "?" if database_type == "sqlite" else "%s"
    conditions: list[str] = []
    parameters: list[Any] = []

    if search_text and search_text.strip():
        search_pattern = "%" + search_text.strip().lower() + "%"
        searchable_columns = (
            "CAST(person_id AS CHAR)",
            "CAST(gender AS CHAR)",
            "CAST(age AS CHAR)",
            "CAST(occupation AS CHAR)",
            "CAST(sleep_duration AS CHAR)",
            "CAST(quality_of_sleep AS CHAR)",
            "CAST(stress_level AS CHAR)",
            "CAST(daily_steps AS CHAR)",
            "CAST(sleep_disorder AS CHAR)",
        )
        conditions.append(
            "("
            + " OR ".join(
                "LOWER(COALESCE(" + column + ", '')) LIKE " + placeholder
                for column in searchable_columns
            )
            + ")"
        )
        parameters.extend([search_pattern] * len(searchable_columns))
    if occupation:
        conditions.append("occupation = " + placeholder)
        parameters.append(occupation)
    if disorder:
        conditions.append("sleep_disorder = " + placeholder)
        parameters.append(disorder)
    if min_sleep is not None:
        conditions.append("sleep_duration >= " + placeholder)
        parameters.append(float(min_sleep))
    if max_stress is not None:
        conditions.append("stress_level <= " + placeholder)
        parameters.append(int(max_stress))

    query = (
        "SELECT person_id, gender, age, occupation, sleep_duration, "
        "quality_of_sleep, stress_level, daily_steps, sleep_disorder "
        "FROM sleep_records"
    )
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY person_id"

    with _session(database_type) as (_, cursor):
        cursor.execute(query, tuple(parameters))
        return [dict(zip(COLUMNS, row)) for row in cursor.fetchall()]


def get_record_by_id(db_type: str, person_id: int) -> dict[str, Any] | None:
    placeholder = "?" if _normalize_db_type(db_type) == "sqlite" else "%s"
    with _session(db_type) as (_, cursor):
        cursor.execute(
            "SELECT person_id, gender, age, occupation, sleep_duration, "
            "quality_of_sleep, stress_level, daily_steps, sleep_disorder "
            "FROM sleep_records WHERE person_id = " + placeholder,
            (int(person_id),),
        )
        return _record_from_row(cursor.fetchone())


def update_record(
    db_type: str, person_id: int, updated_dict: dict[str, Any]
) -> bool:
    unknown = set(updated_dict).difference(EDITABLE_COLUMNS)
    if unknown:
        raise ValueError("Cannot update fields: " + ", ".join(sorted(unknown)))
    if not updated_dict:
        raise ValueError("At least one field must be provided for update.")

    database_type = _normalize_db_type(db_type)
    placeholder = "?" if database_type == "sqlite" else "%s"
    with _session(database_type) as (connection, cursor):
        cursor.execute(
            "SELECT person_id, gender, age, occupation, sleep_duration, "
            "quality_of_sleep, stress_level, daily_steps, sleep_disorder "
            "FROM sleep_records WHERE person_id = " + placeholder,
            (int(person_id),),
        )
        existing = _record_from_row(cursor.fetchone())
        if existing is None:
            return False

        updated_record = dict(existing)
        updated_record.update(updated_dict)
        validated = _validated_record(updated_record)
        fields = list(updated_dict)
        cursor.execute(
            "UPDATE sleep_records SET "
            + ", ".join(column + " = " + placeholder for column in fields)
            + " WHERE person_id = "
            + placeholder,
            tuple(validated[field] for field in fields) + (int(person_id),),
        )
        connection.commit()
        return True


def delete_record(db_type: str, person_id: int) -> bool:
    placeholder = "?" if _normalize_db_type(db_type) == "sqlite" else "%s"
    with _session(db_type) as (connection, cursor):
        cursor.execute(
            "DELETE FROM sleep_records WHERE person_id = " + placeholder,
            (int(person_id),),
        )
        deleted = cursor.rowcount > 0
        connection.commit()
        return deleted


def _load_csv_records(limit: int) -> list[dict[str, Any]]:
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    dataset_columns = {
        "person_id": "Person ID",
        "gender": "Gender",
        "age": "Age",
        "occupation": "Occupation",
        "sleep_duration": "Sleep Duration (hours)",
        "quality_of_sleep": "Quality of Sleep (scale: 1-10)",
        "stress_level": "Stress Level (scale: 1-10)",
        "daily_steps": "Daily Steps",
        "sleep_disorder": "Sleep Disorder",
    }
    records: list[dict[str, Any]] = []
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            if len(records) >= limit:
                break
            record = {
                "person_id": int(row[dataset_columns["person_id"]]),
                "gender": row[dataset_columns["gender"]].strip(),
                "age": int(row[dataset_columns["age"]]),
                "occupation": row[dataset_columns["occupation"]].strip(),
                "sleep_duration": float(row[dataset_columns["sleep_duration"]]),
                "quality_of_sleep": float(
                    row[dataset_columns["quality_of_sleep"]]
                ),
                "stress_level": int(row[dataset_columns["stress_level"]]),
                "daily_steps": int(row[dataset_columns["daily_steps"]]),
                "sleep_disorder": (
                    row[dataset_columns["sleep_disorder"]].strip() or "None"
                ),
            }
            records.append(_validated_record(record))

    if not records:
        raise ValueError("No records were found in the CSV dataset.")
    return records


def seed_from_csv(db_type: str, limit: int = 15) -> int:
    """Reset sleep_records with the first ``limit`` CSV rows and return the count."""
    database_type = _normalize_db_type(db_type)
    records = _load_csv_records(limit)
    initialize_database(database_type)
    placeholder = "?" if database_type == "sqlite" else "%s"
    query = INSERT_SQL.format(", ".join(placeholder for _ in COLUMNS))

    with _session(database_type) as (connection, cursor):
        cursor.execute("DELETE FROM sleep_records")
        cursor.executemany(
            query,
            [tuple(record[column] for column in COLUMNS) for record in records],
        )
        connection.commit()
    return len(records)
