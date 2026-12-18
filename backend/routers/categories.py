
import sqlite3

from fastapi import APIRouter, HTTPException, status

from database import get_connection
from schemas import CategoryCreate, CategoryUpdate


# Create a separate router for category APIs
router = APIRouter(
    prefix="/api/categories",
    tags=["Categories"]
)

# --------------------------------------------------
# CREATE CATEGORY
# --------------------------------------------------

@router.post("", status_code=status.HTTP_201_CREATED)
def create_category(category: CategoryCreate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether the brand exists
        cursor.execute(
            "SELECT id FROM brand_profiles WHERE id = ?",
            (category.brand_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Brand profile not found."
            )

        # Insert category
        cursor.execute(
            """
            INSERT INTO content_categories
            (brand_id, category_name, description)
            VALUES (?, ?, ?)
            """,
            (
                category.brand_id,
                category.category_name,
                category.description
            )
        )

        category_id = cursor.lastrowid

        connection.commit()

        # Retrieve newly created category
        cursor.execute(
            "SELECT * FROM content_categories WHERE id = ?",
            (category_id,)
        )

        return dict(cursor.fetchone())

    except sqlite3.IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="This category already exists for this brand."
        )

    finally:
        connection.close()


# --------------------------------------------------
# GET ALL CATEGORIES
# --------------------------------------------------

@router.get("")
def get_categories(brand_id: int | None = None):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        if brand_id is not None:

            cursor.execute(
                """
                SELECT * FROM content_categories
                WHERE brand_id = ?
                ORDER BY id DESC
                """,
                (brand_id,)
            )

        else:

            cursor.execute(
                """
                SELECT * FROM content_categories
                ORDER BY id DESC
                """
            )

        categories = cursor.fetchall()

        return [dict(category) for category in categories]

    finally:
        connection.close()

# --------------------------------------------------
# GET SINGLE CATEGORY
# --------------------------------------------------

@router.get("/{category_id}")
def get_category(category_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT * FROM content_categories
            WHERE id = ?
            """,
            (category_id,)
        )

        category = cursor.fetchone()

        if category is None:
            raise HTTPException(
                status_code=404,
                detail="Category not found."
            )

        return dict(category)

    finally:
        connection.close()

# --------------------------------------------------
# UPDATE CATEGORY
# --------------------------------------------------

@router.put("/{category_id}")
def update_category(category_id: int, category: CategoryUpdate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether category exists
        cursor.execute(
            "SELECT id FROM content_categories WHERE id = ?",
            (category_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Category not found."
            )

        # Check whether new brand exists
        cursor.execute(
            "SELECT id FROM brand_profiles WHERE id = ?",
            (category.brand_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Brand profile not found."
            )

        cursor.execute(
            """
            UPDATE content_categories
            SET brand_id = ?,
                category_name = ?,
                description = ?
            WHERE id = ?
            """,
            (
                category.brand_id,
                category.category_name,
                category.description,
                category_id
            )
        )

        connection.commit()

        cursor.execute(
            "SELECT * FROM content_categories WHERE id = ?",
            (category_id,)
        )

        return dict(cursor.fetchone())

    except sqlite3.IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="This category already exists for this brand."
        )

    finally:
        connection.close()

# --------------------------------------------------
# DELETE CATEGORY
# --------------------------------------------------

@router.delete("/{category_id}")
def delete_category(category_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM content_categories
            WHERE id = ?
            """,
            (category_id,)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Category not found."
            )

        connection.commit()

        return {
            "message": "Category deleted successfully."
        }

    finally:
        connection.close()
