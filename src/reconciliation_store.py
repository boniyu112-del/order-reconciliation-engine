import json

from psycopg.types.json import Jsonb

from src.database import get_connection


def save_reconciliation_run(request_data, result_data):
    """Save a reconciliation request and result. Return the new ID."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO reconciliation_runs
                    (request_data, result_data)
                VALUES (%s, %s)
                RETURNING id
                """,
                (
                    Jsonb(request_data),
                    Jsonb(result_data),
                ),
            )

            row = cursor.fetchone()
            return row[0]


def get_reconciliation_run(record_id):
    """Retrieve a saved reconciliation run by ID."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, request_data, result_data
                FROM reconciliation_runs
                WHERE id = %s
                """,
                (record_id,),
            )

            row = cursor.fetchone()

            if row is None:
                return None

            _, request_data, result_data = row

            if isinstance(request_data, str):
                request_data = json.loads(request_data)

            if isinstance(result_data, str):
                result_data = json.loads(result_data)

            return {
                "id": row[0],
                "request_data": request_data,
                "result_data": result_data,
            }
