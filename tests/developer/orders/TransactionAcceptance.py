"""Execute the documented transaction backfill and NOT NULL regression on a live database."""
import argparse
import os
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
        return cursor.fetchone()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path, help="path to acceptance schema DDL")
    parser.add_argument("--database", default="feed_acceptance")
    parser.add_argument("--table", default="receipt_test")
    args = parser.parse_args()

    ddl = args.schema.read_text(encoding="utf8")
    connection = connect(args.database)
    independent_writer = None
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"DROP TABLE IF EXISTS {args.table}")
            for statement in filter(str.strip, ddl.split(";")):
                cursor.execute(statement)

        independent_writer = connect(args.database)
        with connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {args.table} "
                "(id, amount, status, updated_at) VALUES (1, 10, 'new', '2026-01-01 00:00:00')"
            )
        with independent_writer.cursor() as cursor:
            cursor.execute(
                f"UPDATE {args.table} SET status = 'paid', "
                "updated_at = '2026-01-02 00:00:00' WHERE id = 1"
            )
            if independent_writer.in_transaction:
                independent_writer.commit()
        connection.rollback()
        fetch_one(connection, "SELECT SLEEP(1)")
        visible = fetch_one(connection, f"SELECT status, updated_at FROM {args.table} WHERE id = 1")
        if visible != ("paid", "2026-01-02 00:00:00"):
            raise AssertionError(f"lost expected committed writer reply: {visible}")
        print("PASS simulated lost reply after COMMIT and explicit rollback before retry, independent connections")

        old_writer = connect(args.database)
        try:
            fetch_one(old_writer, "SELECT SLEEP(1)")
            with old_writer.cursor() as cursor:
                cursor.execute(f"UPDATE {args.table} SET amount = NULL WHERE id = 1")
        finally:
            old_writer.close()
    except mysql.connector.Error as error:
        if error.errno != 1048:
            raise
        connection.rollback()
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT(*) FROM {args.table} "
                "WHERE id = 1 AND amount IS NULL"
            )
            if cursor.fetchone()[0]:
                raise AssertionError("NOT NULL violation left a NULL amount")
        print("PASS old writer behind checkpoint detected, final check and NOT NULL enforced after quiescing")
    else:
        raise AssertionError("expected NULL update to fail with error 1048")
    finally:
        if independent_writer is not None:
            independent_writer.close()
        connection.close()


if __name__ == "__main__":
    main()
