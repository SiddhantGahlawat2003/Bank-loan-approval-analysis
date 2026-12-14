"""Verify schema metadata. --qa and --all run rollback-only inserts in QA."""

import argparse
import re
import sys
from pathlib import Path

from sqlalchemy.exc import DBAPIError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.db import DATABASE, ROOT, get_engine


def expect(condition, label):
    if not condition:
        raise RuntimeError(label)


def normalized(expr):
    return re.sub(r"[\s()`]+", "", expr.lower())


def verify(c, name):
    def rows(fields, view, key="table_schema"):
        return c.exec_driver_sql(
            f"SELECT {fields} FROM information_schema.{view} WHERE {key} = DATABASE()"
        ).all()

    expect(c.exec_driver_sql("SELECT DATABASE()").scalar() == name, "database")
    defaults = rows(
        "default_character_set_name,default_collation_name", "schemata", "schema_name"
    )
    expect(
        defaults
        in ([("utf8mb4", "utf8mb4_0900_bin")], [("utf8mb4", "utf8mb4_unicode_ci")]),
        "database defaults",
    )
    if defaults[0][1] != "utf8mb4_0900_bin":
        print(
            "Warning: database default utf8mb4_unicode_ci differs from 01_create_database.sql"
        )
    expect(
        all(
            row[0] == "utf8mb4_0900_bin"
            for row in rows("collation_name", "columns")
            if row[0]
        ),
        "text collation",
    )
    ddl = (ROOT / "sql/02_create_schema.sql").read_text()
    definitions = dict(re.findall(r"EXISTS (\w+) \(\n(.*?)\n\) ENGINE", ddl, re.DOTALL))
    expect(len(definitions) == 4, "DDL parse")
    tables = rows("table_name,engine,table_collation", "tables")
    expect(
        set(tables) == {(t, "InnoDB", "utf8mb4_0900_bin") for t in definitions},
        "tables or engine",
    )
    cols = rows(
        "table_name,column_name,column_type,is_nullable,extra,generation_expression",
        "columns",
    )
    indexes = rows(
        "table_name,index_name,non_unique,seq_in_index,column_name", "statistics"
    )
    foreign = rows(
        "table_name,column_name,referenced_table_schema,referenced_table_name,referenced_column_name",
        "key_column_usage",
    )
    checks = rows(
        "constraint_name,check_clause", "check_constraints", "constraint_schema"
    )
    constraints = rows(
        "table_name,constraint_name,constraint_type,enforced",
        "table_constraints",
        "constraint_schema",
    )
    (
        expected_columns,
        expected_indexes,
        expected_fk,
        expected_checks,
        expected_constraints,
    ) = (set() for _ in range(5))
    for table, block in definitions.items():
        for line in block.splitlines():
            item = line.strip().rstrip(",")
            if "KEY " in item and not item.startswith("CONSTRAINT"):
                kind, fields = item.split(" (")
                key = "PRIMARY" if kind == "PRIMARY KEY" else kind.split()[-1]
                non_unique = int(kind.startswith("KEY "))
                if not non_unique:
                    expected_constraints.add(
                        (table, key, "PRIMARY KEY" if key == "PRIMARY" else "UNIQUE")
                    )
                for pos, field in enumerate(fields[:-1].split(", "), 1):
                    expected_indexes.add((table, key, non_unique, pos, field))
            elif item.startswith("CONSTRAINT"):
                key = item.split()[1]
                if " CHECK " in item:
                    expected_checks.add((key, normalized(item.split(" CHECK ")[1])))
                    expected_constraints.add((table, key, "CHECK"))
                else:
                    field, target, ref = re.findall(
                        r"FOREIGN KEY \((\w+)\) REFERENCES (\w+) \((\w+)\)", item
                    )[0]
                    expected_fk.add((table, field, name, target, ref))
                    expected_constraints.add((table, key, "FOREIGN KEY"))
            else:
                field, spec = item.split(" ", 1)
                expected_columns.add(
                    (
                        table,
                        field,
                        spec.split(" NOT NULL")[0].split(" GENERATED")[0].lower(),
                        "YES" if "GENERATED" in spec else "NO",
                    )
                )
    expect({tuple(row[:4]) for row in cols} == expected_columns, "column definitions")
    expect(
        [
            (field, extra, normalized(expr))
            for _, field, _, _, extra, expr in cols
            if extra or expr
        ]
        == [("negative_residential", "STORED GENERATED", "residential_assets_value<0")],
        "generated flag",
    )
    expect(set(indexes) == expected_indexes, "indexes")
    expect({tuple(row) for row in foreign if row[2]} == expected_fk, "foreign keys")
    expect(
        {(key, normalized(expr)) for key, expr in checks} == expected_checks,
        "check expressions",
    )
    expect(
        {tuple(row[:3]) for row in constraints} == expected_constraints
        and all(row[3] == "YES" for row in constraints),
        "constraints",
    )
    print(
        name,
        "verified:",
        len(tables),
        "tables,",
        len(cols),
        "columns,",
        len(expected_constraints),
        "constraints,",
        len(expected_checks),
        "checks",
    )


def test_qa(c):
    expect(
        c.exec_driver_sql("SELECT DATABASE()").scalar() == DATABASE + "_qa", "QA only"
    )
    tables = [
        "dim_education",
        "dim_employment",
        "dim_loan_status",
        "fact_loan_application",
    ]

    def empty():
        return all(
            c.exec_driver_sql(f"SELECT 1 FROM {table} LIMIT 1").first() is None
            for table in tables
        )

    expect(empty(), "QA must be empty")

    def reject(sql, code):
        try:
            c.exec_driver_sql(sql)
        except DBAPIError as exc:
            expect(exc.orig.errno == code, "unexpected rejection")
        else:
            raise RuntimeError("invalid row accepted")

    try:
        for table in tables[:3]:
            c.exec_driver_sql(f"INSERT INTO {table} VALUES (1,'fixture')")
            reject(f"INSERT INTO {table} VALUES (2,'fixture')", 1062)
            reject(f"INSERT INTO {table} VALUES (2,' ')", 3819)

        def insert(**changes):
            fields = {
                "loan_id": 1,
                "no_of_dependents": 0,
                "education_id": 1,
                "employment_id": 1,
                "income_annum": 1,
                "loan_amount": 1,
                "loan_term": 1,
                "cibil_score": 300,
                "residential_assets_value": -100000,
                "commercial_assets_value": 0,
                "luxury_assets_value": 0,
                "bank_asset_value": 0,
                "loan_status_id": 1,
            }
            fields.update(changes)
            return f"INSERT INTO fact_loan_application ({','.join(fields)}) VALUES ({','.join(map(str, fields.values()))})"

        c.exec_driver_sql(insert())
        c.exec_driver_sql(
            insert(loan_id=2, cibil_score=900, residential_assets_value=0)
        )
        expect(
            c.exec_driver_sql(
                "SELECT residential_assets_value,negative_residential FROM fact_loan_application ORDER BY loan_id"
            ).all()
            == [(-100000, 1), (0, 0)],
            "flag",
        )
        reject(insert(), 1062)
        for key in ["education_id", "employment_id", "loan_status_id"]:
            reject(insert(loan_id=3, **{key: 2}), 1452)
        for key, value in [
            ("loan_id", 0),
            ("income_annum", -1),
            ("loan_amount", 0),
            ("loan_term", 0),
            ("cibil_score", 299),
            ("cibil_score", 901),
            ("commercial_assets_value", -1),
            ("luxury_assets_value", -1),
            ("bank_asset_value", -1),
        ]:
            reject(insert(**{"loan_id": 3, key: value}), 3819)
    finally:
        c.rollback()
    expect(empty(), "rollback")
    print("QA passed: 19 rejections, score boundaries, flag and rollback")


def verify_all():
    tables = (
        "dim_education",
        "dim_employment",
        "dim_loan_status",
        "fact_loan_application",
    )
    baseline = None
    counts = {}
    for role in ("reader", "etl", "qa"):
        qa = role == "qa"
        name = DATABASE + ("_qa" if qa else "")
        other = DATABASE if qa else DATABASE + "_qa"
        with get_engine(qa=qa, etl=role == "etl").connect() as c:
            q = c.exec_driver_sql
            expect(
                q("SELECT CURRENT_USER(), CURRENT_ROLE()").one()
                == (f"bank_{role}@localhost", "NONE"),
                "account or roles",
            )
            rights = "SELECT" if role == "reader" else "SELECT, INSERT"
            grants = {
                row[0].split(" TO ")[0]
                for row in q("SHOW GRANTS")
                if "WITH GRANT OPTION" not in row[0]
            }
            expected = {"GRANT USAGE ON *.*"} | {
                f"GRANT {rights} ON `{name}`.`{t}`" for t in tables
            }
            expect(
                grants == expected and len(q("SHOW GRANTS").all()) == len(expected),
                "account grants",
            )
            verify(c, name)
            snapshot = tuple(q(f"SHOW CREATE TABLE {t}").one()[1] for t in tables)
            if baseline is None:
                baseline = snapshot
            expect(snapshot == baseline, "schema mismatch")
            for table in tables:
                count = q(f"SELECT COUNT(*) FROM {table}").scalar()
                expect(
                    counts.setdefault((qa, table), count) == count
                    and (not qa or count == 0),
                    "unexpected count",
                )
                try:
                    q(f"SELECT 1 FROM {other}.{table} LIMIT 0")
                except DBAPIError as exc:
                    expect(exc.orig.errno in (1044, 1142), "unexpected access error")
                else:
                    raise RuntimeError("cross-schema read allowed")
            print(role, "grants verified, four cross-schema reads denied")
            if qa:
                test_qa(c)
    for qa in (False, True):
        with get_engine(qa=qa).connect() as c:
            expect(
                c.exec_driver_sql("SELECT COUNT(*) FROM fact_loan_application").scalar()
                == counts[qa, "fact_loan_application"],
                "fact count",
            )
            expect(
                tuple(
                    c.exec_driver_sql(f"SHOW CREATE TABLE {t}").one()[1] for t in tables
                )
                == baseline,
                "schema changed",
            )
    print("Fact counts unchanged. QA empty. Definitions unchanged and identical.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qa", action="store_true")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    qa = args.qa
    try:
        if args.all:
            return verify_all()
        with get_engine(qa=qa).connect() as c:
            verify(c, DATABASE + ("_qa" if qa else ""))
            if qa:
                test_qa(c)
    except DBAPIError as exc:
        sys.exit(
            f"MySQL error {getattr(exc.orig, 'errno', None)}. Check service, grants and configuration."
        )
    except ValueError:
        sys.exit(
            "Check bank-specific local connection settings and non-root credentials."
        )


if __name__ == "__main__":
    main()
