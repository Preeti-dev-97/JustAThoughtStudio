import sqlite3

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from database import get_connection


# Create a separate router for Approval Manager APIs.
router = APIRouter(
    prefix="/api/approvals",
    tags=["Approval Manager"]
)


# --------------------------------------------------
# REQUEST SCHEMA
# --------------------------------------------------

class ApprovalSubmit(BaseModel):
    # The content item that needs approval.
    content_id: int = Field(gt=0)


class ApprovalReview(BaseModel):
    # Optional feedback from the reviewer.
    review_notes: str | None = Field(default=None, max_length=1000)


# --------------------------------------------------
# HELPER: GET APPROVAL DETAILS
# --------------------------------------------------

def get_approval_details(cursor, approval_id):
    """
    Retrieve approval information along with its content,
    Instagram account, brand, and selected caption.
    """

    cursor.execute(
        """
        SELECT
            ca.*,

            c.topic,
            c.format,
            c.status AS content_status,

            ia.username,
            ia.display_name,

            bp.brand_name,

            cv.hook,
            cv.caption,
            cv.hashtags

        FROM content_approvals ca

        JOIN contents c
            ON ca.content_id = c.id

        JOIN instagram_accounts ia
            ON c.account_id = ia.id

        LEFT JOIN brand_profiles bp
            ON c.brand_id = bp.id

        LEFT JOIN content_variations cv
            ON c.selected_variation_id = cv.id

        WHERE ca.id = ?
        """,
        (approval_id,)
    )

    approval = cursor.fetchone()

    return dict(approval) if approval else None


# --------------------------------------------------
# SUBMIT CONTENT FOR APPROVAL
# --------------------------------------------------

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED
)
def submit_for_approval(data: ApprovalSubmit):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether the content exists.
        cursor.execute(
            """
            SELECT id, status
            FROM contents
            WHERE id = ?
            """,
            (data.content_id,)
        )

        content = cursor.fetchone()

        if content is None:
            raise HTTPException(
                status_code=404,
                detail="Content not found."
            )

        # Discarded content cannot be submitted.
        if content["status"] == "discarded":
            raise HTTPException(
                status_code=400,
                detail="Discarded content cannot be submitted for approval."
            )

        # Check whether an approval record already exists.
        cursor.execute(
            """
            SELECT id, status
            FROM content_approvals
            WHERE content_id = ?
            """,
            (data.content_id,)
        )

        existing_approval = cursor.fetchone()

        if existing_approval:

            # Only rejected content can be submitted again.
            if existing_approval["status"] != "rejected":
                raise HTTPException(
                    status_code=409,
                    detail="This content already has an active or completed approval record."
                )

            # Resubmit previously rejected content.
            cursor.execute(
                """
                UPDATE content_approvals

                SET status = 'pending',
                    review_notes = NULL,
                    submitted_at = CURRENT_TIMESTAMP,
                    reviewed_at = NULL,
                    updated_at = CURRENT_TIMESTAMP

                WHERE content_id = ?
                """,
                (data.content_id,)
            )

            approval_id = existing_approval["id"]

        else:

            # Create a new approval request.
            cursor.execute(
                """
                INSERT INTO content_approvals (content_id)
                VALUES (?)
                """,
                (data.content_id,)
            )

            approval_id = cursor.lastrowid

        connection.commit()

        return get_approval_details(cursor, approval_id)

    except sqlite3.IntegrityError:

        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to create the approval request."
        )

    finally:
        connection.close()


# --------------------------------------------------
# GET ALL APPROVAL REQUESTS
# --------------------------------------------------

@router.get("/")
def get_approvals(
    approval_status: str | None = None,
    account_id: int | None = None
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                ca.*,

                c.topic,
                c.format,
                c.status AS content_status,

                ia.username,
                ia.display_name,

                bp.brand_name

            FROM content_approvals ca

            JOIN contents c
                ON ca.content_id = c.id

            JOIN instagram_accounts ia
                ON c.account_id = ia.id

            LEFT JOIN brand_profiles bp
                ON c.brand_id = bp.id

            WHERE 1 = 1
        """

        parameters = []

        # Filter by approval status.
        if approval_status:

            if approval_status not in (
                "pending",
                "approved",
                "rejected"
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid approval status."
                )

            query += " AND ca.status = ?"
            parameters.append(approval_status)

        # Filter by Instagram account.
        if account_id is not None:

            query += " AND c.account_id = ?"
            parameters.append(account_id)

        query += " ORDER BY ca.submitted_at DESC"

        cursor.execute(query, parameters)

        approvals = cursor.fetchall()

        return [
            dict(approval)
            for approval in approvals
        ]

    finally:
        connection.close()


# --------------------------------------------------
# GET SINGLE APPROVAL REQUEST
# --------------------------------------------------

@router.get("/{approval_id}")
def get_approval(approval_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        approval = get_approval_details(
            cursor,
            approval_id
        )

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found."
            )

        return approval

    finally:
        connection.close()


# --------------------------------------------------
# APPROVE CONTENT
# --------------------------------------------------

@router.put("/{approval_id}/approve")
def approve_content(
    approval_id: int,
    data: ApprovalReview
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT content_id, status
            FROM content_approvals
            WHERE id = ?
            """,
            (approval_id,)
        )

        approval = cursor.fetchone()

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found."
            )

        if approval["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail="Only pending content can be approved."
            )

        # Update the approval record.
        cursor.execute(
            """
            UPDATE content_approvals

            SET status = 'approved',
                review_notes = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (data.review_notes, approval_id)
        )

        # Keep Content Studio status synchronized.
        cursor.execute(
            """
            UPDATE contents

            SET status = 'approved',
                updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (approval["content_id"],)
        )

        connection.commit()

        return get_approval_details(cursor, approval_id)

    finally:
        connection.close()


# --------------------------------------------------
# REJECT CONTENT
# --------------------------------------------------

@router.put("/{approval_id}/reject")
def reject_content(
    approval_id: int,
    data: ApprovalReview
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT content_id, status
            FROM content_approvals
            WHERE id = ?
            """,
            (approval_id,)
        )

        approval = cursor.fetchone()

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found."
            )

        if approval["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail="Only pending content can be rejected."
            )

        # Update the approval record.
        cursor.execute(
            """
            UPDATE content_approvals

            SET status = 'rejected',
                review_notes = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (data.review_notes, approval_id)
        )

        # Rejected content returns to draft status.
        cursor.execute(
            """
            UPDATE contents

            SET status = 'draft',
                updated_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (approval["content_id"],)
        )

        connection.commit()

        return get_approval_details(cursor, approval_id)

    finally:
        connection.close()


# --------------------------------------------------
# DELETE APPROVAL REQUEST
# --------------------------------------------------

@router.delete("/{approval_id}")
def delete_approval(approval_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT status
            FROM content_approvals
            WHERE id = ?
            """,
            (approval_id,)
        )

        approval = cursor.fetchone()

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found."
            )

        # Do not delete completed approval history.
        if approval["status"] == "approved":
            raise HTTPException(
                status_code=400,
                detail="Approved records cannot be deleted."
            )

        cursor.execute(
            """
            DELETE FROM content_approvals
            WHERE id = ?
            """,
            (approval_id,)
        )

        connection.commit()

        return {
            "message": "Approval request deleted successfully."
        }

    finally:
        connection.close()