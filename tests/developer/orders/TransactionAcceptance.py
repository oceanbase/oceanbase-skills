"""Execute the documented transaction backfill and NOT NULL regression on a live database."""
import argparse
import os
import re
from pathlib import Path

import mysql.connector


def connect(database=None):
    return mysql.connector.connect(
        host=os.environ.get("OBDEV_HOST", "127.0.0.1"),
        port=int(os.environ.get("OBDEV_PORT", "2881")),
        user=os.environ["OBDEV_USER"],
        password=os.environ["OBDEV_PASSWORD"],
        database=database,
        autocommit=False,
    )


def fetch_one(connection, sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()
        return rows[0] if rows else None


def identifier(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise SystemExit("database and table names must use unquoted MySQL identifiers")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path, help="path to acceptance schema DDL")
    parser.add_argument("--database", default="feed_acceptance")
    parser.add_argument("--table", default="receipt_test")
    args = parser.parse_args()
    database = identifier(args.database)
    table = identifier(args.table)
    if table != "receipt_test":
        raise SystemExit("transaction-schema.sql defines the fixed table receipt_test")

    ddl = args.schema.read_text(encoding="utf8").strip()
    if not re.fullmatch(r"CREATE TABLE receipt_test\s*\([^;]+\)\s*;?", ddl, re.IGNORECASE):
        raise SystemExit("expected one CREATE TABLE receipt_test fixture statement")
    connection = connect(database)
    independent_writer = None
    created = False
    try:
        with connection.cursor() as cursor:
            cursor.execute(ddl)
            created = True

        independent_writer = connect(database)
        with connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {table} "
                "(id, amount, status, updated_at) VALUES (1, NULL, 'new', '2026-01-01 00:00:00')"
            )
        connection.commit()
        with independent_writer.cursor() as cursor:
            cursor.execute(
                f"UPDATE {table} SET status = 'paid', "
                "updated_at = '2026-01-02 00:00:00' WHERE id = 1"
            )
        independent_writer.commit()
        with connection.cursor() as cursor:
            cursor.execute(f"UPDATE {table} SET status = 'retry' WHERE id = 1")
        connection.rollback()
        visible = fetch_one(
            connection,
            f"SELECT CAST(status AS CHAR), CAST(updated_at AS CHAR) "
            f"FROM {table} WHERE id = 1",
        )
        if visible != ("paid", "2026-01-02 00:00:00"):
            raise AssertionError(f"lost expected committed writer reply: {visible}")
        print("PASS committed update remains visible after a conflicting update is rolled back")

        checkpoint = 1
        with connection.cursor() as cursor:
            cursor.execute(f"UPDATE {table} SET amount = 10 WHERE id <= %s AND amount IS NULL", (checkpoint,))
            if cursor.rowcount != 1:
                raise AssertionError("expected to backfill one row before committing the checkpoint")
        connection.commit()
        with independent_writer.cursor() as cursor:
            cursor.execute(f"UPDATE {table} SET amount = NULL WHERE id = 1")
        independent_writer.commit()
        if fetch_one(connection, f"SELECT id FROM {table} WHERE amount IS NULL ORDER BY id") != (1,):
            raise AssertionError("expected to detect the old writer behind the committed checkpoint")

        independent_writer.close()
        independent_writer = None
        with connection.cursor() as cursor:
            cursor.execute(f"UPDATE {table} SET amount = 10 WHERE amount IS NULL")
        connection.commit()
        if fetch_one(connection, f"SELECT COUNT(*) FROM {table} WHERE amount IS NULL") != (0,):
            raise AssertionError("expected a clean scan after stopping the fixture writer")
        with connection.cursor() as cursor:
            cursor.execute(f"ALTER TABLE {table} MODIFY amount DECIMAL(18, 2) NOT NULL")
        with connect(database) as old_writer:
            try:
                with old_writer.cursor() as cursor:
                    cursor.execute(f"UPDATE {table} SET amount = NULL WHERE id = 1")
            except mysql.connector.Error as error:
                if error.errno != 1048:
                    raise
                old_writer.rollback()
            else:
                raise AssertionError("expected NULL update to fail with error 1048")
        connection.rollback()
        if fetch_one(connection, f"SELECT COUNT(*) FROM {table} WHERE amount IS NULL") != (0,):
            raise AssertionError("NOT NULL violation left a NULL amount")
        print("PASS old writer behind checkpoint detected, final check and NOT NULL enforced after quiescing")
    finally:
        if independent_writer is not None:
            independent_writer.close()
        try:
            connection.rollback()
            if created:
                with connection.cursor() as cursor:
                    cursor.execute(f"DROP TABLE {table}")
        finally:
            connection.close()


if __name__ == "__main__":
    main()
