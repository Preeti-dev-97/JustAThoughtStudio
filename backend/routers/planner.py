
import sqlite3

from fastapi import APIRouter, HTTPException, status

from database import get_connection
from schemas import ContentPlanCreate, ContentPlanUpdate


# Create a separate API router for the Content Planner.
router = APIRouter(
    prefix="/api/planner",
    tags=["Content Planner"]
)


def get_plan_details(cursor, plan_id: int):
    """
    Fetch one scheduled plan along with its related content
    and Instagram account details.
    """

    cursor.execute(
        """
        SELECT
            cp.id,
            cp.content_id,
            cp.scheduled_at,
            cp.status,
            cp.notes,
            cp.created_at,
            cp.updated_at,
            c.topic,
            c.format,
            c.status AS content_status,
            ia.username
        FROM content_plans cp
        JOIN contents c ON c.id = cp.content_id
        JOIN instagram_accounts ia ON ia.id = c.account_id
        WHERE cp.id = ?
        """,
        (plan_id,)
    )

    plan = cursor.fetchone()

    return dict(plan) if plan else None


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_plan(plan_data: ContentPlanCreate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Confirm that the selected content exists.
        cursor.execute(
            "SELECT id FROM contents WHERE id = ?",
            (plan_data.content_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found."
            )

        # Store the date and time as an ISO-formatted string.
        scheduled_at = plan_data.scheduled_at.isoformat()

        cursor.execute(
            """
            INSERT INTO content_plans
                (content_id, scheduled_at, notes)
            VALUES (?, ?, ?)
            """,
            (
                plan_data.content_id,
                scheduled_at,
                plan_data.notes
            )
        )

        plan_id = cursor.lastrowid
        connection.commit()

        return get_plan_details(cursor, plan_id)

    except sqlite3.IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This content already has a planner entry."
        )

    finally:
        connection.close()


@router.get("/")
def get_all_plans(
    plan_status: str | None = None
):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                cp.id,
                cp.content_id,
                cp.scheduled_at,
                cp.status,
                cp.notes,
                cp.created_at,
                cp.updated_at,
                c.topic,
                c.format,
                c.status AS content_status,
                ia.username
            FROM content_plans cp
            JOIN contents c ON c.id = cp.content_id
            JOIN instagram_accounts ia ON ia.id = c.account_id
        """

        parameters = []

        # Apply the status filter only when one is provided.
        if plan_status:
            query += " WHERE cp.status = ?"
            parameters.append(plan_status)

        query += " ORDER BY cp.scheduled_at ASC"

        cursor.execute(query, parameters)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


@router.get("/{plan_id}")
def get_plan(plan_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        plan = get_plan_details(cursor, plan_id)

        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Planner entry not found."
            )

        return plan

    finally:
        connection.close()


@router.put("/{plan_id}")
def update_plan(
    plan_id: int,
    plan_data: ContentPlanUpdate
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether this planner entry exists.
        cursor.execute(
            "SELECT id FROM content_plans WHERE id = ?",
            (plan_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Planner entry not found."
            )

        cursor.execute(
            """
            UPDATE content_plans
            SET
                scheduled_at = ?,
                status = ?,
                notes = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                plan_data.scheduled_at.isoformat(),
                plan_data.status,
                plan_data.notes,
                plan_id
            )
        )

        connection.commit()

        return get_plan_details(cursor, plan_id)

    finally:
        connection.close()


@router.delete("/{plan_id}")
def delete_plan(plan_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM content_plans WHERE id = ?",
            (plan_id,)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Planner entry not found."
            )

        connection.commit()

        return {
            "message": "Planner entry deleted successfully."
        }

    finally:
        connection.close()
