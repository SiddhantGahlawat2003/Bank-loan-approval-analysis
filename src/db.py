"""Local-only MySQL connections. Never inherit generic shell DB_* values."""

import os
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine
from sqlalchemy.pool import NullPool

DATABASE = "bank_loan_analytics"
ROOT = Path(__file__).resolve().parents[1]


def get_engine(*, qa=False, etl=False):
    if qa and etl:
        raise ValueError("Choose one account")
    name = DATABASE + ("_qa" if qa else "")
    prefix = "BANK_QA_" if qa else "BANK_ETL_" if etl else "BANK_"
    config = dotenv_values(ROOT / ".env", interpolate=False)

    def setting(key, default=None):
        return os.environ.get(prefix + key, config.get(prefix + key, default))

    def value(key, default=None):
        if (qa or etl) and key in {"DB_USER", "DB_PASSWORD", "DB_NAME"}:
            return setting(key, default)
        return setting(key, config.get(key, default))

    host = value("DB_HOST", "127.0.0.1")
    user = value("DB_USER")
    password = value("DB_PASSWORD")
    if host not in {"localhost", "127.0.0.1"} or value("DB_NAME", name) != name:
        raise ValueError("Unexpected host or database")
    expected = "bank_qa" if qa else "bank_etl" if etl else "bank_reader"
    if user != expected or not password:
        raise ValueError("Configure the designated bank account for this operation")
    url = URL.create(
        "mysql+mysqlconnector",
        username=user,
        password=password,
        host=host,
        port=int(value("DB_PORT", "3306")),
        database=name,
        query={"charset": "utf8mb4"},
    )
    return create_engine(
        url,
        hide_parameters=True,
        poolclass=NullPool,
        connect_args={"connection_timeout": 5, "use_pure": True},
    )
