
import sqlite3

from fastapi import APIRouter, HTTPException

from database import get_connection
from schemas import (
    ContentCreate,
    ContentUpdate,
    ContentVariationCreate,
    ContentVariationSelect,
    ContentMediaAttach,
)

router = APIRouter(
    prefix="/api/content",
    tags=["Content Studio"]
)

# --------------------------------------------------
# Helper: Validate account, brand and category IDs
# --------------------------------------------------

def validate_content_references(cursor, account_id, brand_id, category_id):
    # Every content draft must belong to an existing Instagram account.
    cursor.execute(
        "SELECT id FROM instagram_accounts WHERE id = ?",
        (account_id,)
    )

    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="Instagram account not found")

    # Brand is optional, but if supplied it must exist.
    if brand_id is not None:
        cursor.execute(
            "SELECT id FROM brand_profiles WHERE id = ?",
            (brand_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Brand not found")

    # Category is optional, but if supplied it must exist.
    if category_id is not None:
        cursor.execute(
            "SELECT brand_id FROM content_categories WHERE id = ?",
            (category_id,)
        )

        category = cursor.fetchone()

        if not category:
            raise HTTPException(status_code=404, detail="Category not found")

        # A category must belong to the selected brand, when a brand is selected.
        if brand_id is not None and category["brand_id"] != brand_id:
            raise HTTPException(
                status_code=400,
                detail="Selected category does not belong to the selected brand"
            )

# --------------------------------------------------
# Helper: Get content with its variations and media
# --------------------------------------------------

def get_content_details(cursor, content_id):
    cursor.execute(
        "SELECT * FROM contents WHERE id = ?",
        (content_id,)
    )

    content = cursor.fetchone()

    if not content:
        return None

    # Fetch all variations belonging to this content.
    cursor.execute("""
        SELECT *
        FROM content_variations
        WHERE content_id = ?
        ORDER BY variation_number
    """, (content_id,))

    variations = [dict(row) for row in cursor.fetchall()]

    # Fetch attached Media Library records in display order.
    cursor.execute("""
        SELECT
            cm.id AS attachment_id,
            cm.media_id,
            cm.sort_order,
            m.title,
            m.media_type,
            m.storage_path,
            m.original_filename,
            m.mime_type,
            m.file_size
        FROM content_media cm
        JOIN media m ON m.id = cm.media_id
        WHERE cm.content_id = ?
        ORDER BY cm.sort_order, cm.id
    """, (content_id,))

    media_files = [dict(row) for row in cursor.fetchall()]

    result = dict(content)
    result["variations"] = variations
    result["media"] = media_files

    return result

# --------------------------------------------------
# 1. Create Content
# --------------------------------------------------

@router.post("/")
def create_content(data: ContentCreate):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        validate_content_references(
            cursor,
            data.account_id,
            data.brand_id,
            data.category_id
        )

        cursor.execute("""
            INSERT INTO contents (
                account_id,
                brand_id,
                category_id,
                format,
                topic
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            data.account_id,
            data.brand_id,
            data.category_id,
            data.format,
            data.topic
        ))

        content_id = cursor.lastrowid

        connection.commit()

        return {
            "message": "Content draft created successfully",
            "content_id": content_id
        }

    finally:
        connection.close()

# --------------------------------------------------
# 2. Get All Content
# --------------------------------------------------

@router.get("/")
def get_all_content(
    account_id: int | None = None,
    status: str | None = None,
    format: str | None = None
):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Build filters only when the user supplies them.
        query = """
            SELECT
                c.*,
                a.username AS account_username,
                b.brand_name,
                COUNT(DISTINCT cv.id) AS variation_count,
                COUNT(DISTINCT cm.id) AS media_count
            FROM contents c
            JOIN instagram_accounts a ON a.id = c.account_id
            LEFT JOIN brand_profiles b ON b.id = c.brand_id
            LEFT JOIN content_variations cv ON cv.content_id = c.id
            LEFT JOIN content_media cm ON cm.content_id = c.id
            WHERE 1 = 1
        """

        params = []

        if account_id is not None:
            query += " AND c.account_id = ?"
            params.append(account_id)

        if status is not None:
            if status not in ("draft", "approved", "discarded"):
                raise HTTPException(status_code=400, detail="Invalid content status")

            query += " AND c.status = ?"
            params.append(status)

        if format is not None:
            if format not in ("post", "story", "reel"):
                raise HTTPException(status_code=400, detail="Invalid content format")

            query += " AND c.format = ?"
            params.append(format)

        query += """
            GROUP BY c.id
            ORDER BY c.created_at DESC, c.id DESC
        """

        cursor.execute(query, params)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()

# --------------------------------------------------
# 3. Get One Content with Variations and Media
# --------------------------------------------------

@router.get("/{content_id}")
def get_content(content_id: int):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        content = get_content_details(cursor, content_id)

        if not content:
            raise HTTPException(status_code=404, detail="Content not found")

        return content

    finally:
        connection.close()

# --------------------------------------------------
# 4. Update Content
# --------------------------------------------------

@router.put("/{content_id}")
def update_content(content_id: int, data: ContentUpdate):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM contents WHERE id = ?",
            (content_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Content not found")

        validate_content_references(
            cursor,
            data.account_id,
            data.brand_id,
            data.category_id
        )

        cursor.execute("""
            UPDATE contents
            SET
                account_id = ?,
                brand_id = ?,
                category_id = ?,
                format = ?,
                topic = ?,
                status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (
            data.account_id,
            data.brand_id,
            data.category_id,
            data.format,
            data.topic,
            data.status,
            content_id
        ))

        connection.commit()

        return {"message": "Content updated successfully"}

    finally:
        connection.close()

# --------------------------------------------------
# 5. Delete Content
# --------------------------------------------------

@router.delete("/{content_id}")
def delete_content(content_id: int):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM contents WHERE id = ?",
            (content_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Content not found")

        # Foreign-key CASCADE removes variations and media links.
        # Original Media Library files remain untouched.
        cursor.execute(
            "DELETE FROM contents WHERE id = ?",
            (content_id,)
        )

        connection.commit()

        return {"message": "Content deleted successfully"}

    finally:
        connection.close()

# --------------------------------------------------
# 6. Add a Content Variation
# --------------------------------------------------

@router.post("/{content_id}/variations")
def add_content_variation(content_id: int, data: ContentVariationCreate):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM contents WHERE id = ?",
            (content_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Content not found")

        cursor.execute("""
            INSERT INTO content_variations (
                content_id,
                variation_number,
                hook,
                caption,
                hashtags
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            content_id,
            data.variation_number,
            data.hook,
            data.caption,
            data.hashtags
        ))

        variation_id = cursor.lastrowid

        connection.commit()

        return {
            "message": "Content variation added successfully",
            "variation_id": variation_id
        }

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="This variation number already exists for this content"
        )

    finally:
        connection.close()

# --------------------------------------------------
# 7. Select a Content Variation
# --------------------------------------------------

@router.put("/{content_id}/select-variation")
def select_content_variation(
    content_id: int,
    data: ContentVariationSelect
):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Verify the content exists.
        cursor.execute(
            "SELECT id FROM contents WHERE id = ?",
            (content_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Content not found")

        # Verify that the selected variation belongs to this content.
        cursor.execute("""
            SELECT id
            FROM content_variations
            WHERE id = ? AND content_id = ?
        """, (data.variation_id, content_id))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail="Variation not found for this content"
            )

        cursor.execute("""
            UPDATE contents
            SET selected_variation_id = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (data.variation_id, content_id))

        connection.commit()

        return {"message": "Content variation selected successfully"}

    finally:
        connection.close()

# --------------------------------------------------
# 8. Attach Existing Media Library File
# --------------------------------------------------

@router.post("/{content_id}/media")
def attach_content_media(content_id: int, data: ContentMediaAttach):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM contents WHERE id = ?",
            (content_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Content not found")

        cursor.execute(
            "SELECT id FROM media WHERE id = ?",
            (data.media_id,)
        )

        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Media file not found")

        cursor.execute("""
            INSERT INTO content_media (
                content_id,
                media_id,
                sort_order
            )
            VALUES (?, ?, ?)
        """, (
            content_id,
            data.media_id,
            data.sort_order
        ))

        attachment_id = cursor.lastrowid

        connection.commit()

        return {
            "message": "Media attached successfully",
            "attachment_id": attachment_id
        }

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="This media file is already attached to this content"
        )

    finally:
        connection.close()

# --------------------------------------------------
# 9. Remove Media from Content
# --------------------------------------------------

@router.delete("/{content_id}/media/{media_id}")
def remove_content_media(content_id: int, media_id: int):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM content_media
            WHERE content_id = ? AND media_id = ?
        """, (content_id, media_id))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Media attachment not found"
            )

        connection.commit()

        return {"message": "Media detached successfully"}

    finally:
        connection.close()
