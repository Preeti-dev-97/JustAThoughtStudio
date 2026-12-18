
import sqlite3
import uuid

from schemas import MediaUpdate
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from database import get_connection


# Create a separate router for media APIs
router = APIRouter(
    prefix="/api/media",
    tags=["Media Library"]
)


# --------------------------------------------------
# MEDIA STORAGE CONFIGURATION
# --------------------------------------------------

# Find the backend directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Main upload directory
UPLOAD_DIR = BASE_DIR / "uploads"

# Separate directories for images and videos
IMAGE_DIR = UPLOAD_DIR / "images"
VIDEO_DIR = UPLOAD_DIR / "videos"

# Maximum allowed file size: 100 MB
MAX_FILE_SIZE = 100 * 1024 * 1024


# Supported file extensions and their MIME types
ALLOWED_FILES = {
    ".jpg": ("image", ["image/jpeg"]),
    ".jpeg": ("image", ["image/jpeg"]),
    ".png": ("image", ["image/png"]),
    ".webp": ("image", ["image/webp"]),
    ".gif": ("image", ["image/gif"]),

    ".mp4": ("video", ["video/mp4"]),
    ".mov": ("video", ["video/quicktime"]),
    ".webm": ("video", ["video/webm"])
}


def insert_media_record(
    cursor,
    *,
    title,
    description,
    original_filename,
    stored_filename,
    storage_path,
    media_type,
    mime_type,
    file_size,
    source_type,
    source_url=None,
    creator_name=None,
    license_name=None,
    license_url=None,
    attribution_text=None,
    brand_id=None,
    category_id=None
):
    """
    Insert media metadata into the database.

    Shared by manual uploads and internet media imports.
    """

    cursor.execute(
        """
        INSERT INTO media (
            title,
            description,
            original_filename,
            stored_filename,
            storage_path,
            media_type,
            mime_type,
            file_size,
            source_type,
            source_url,
            creator_name,
            license_name,
            license_url,
            attribution_text,
            brand_id,
            category_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title,
            description,
            original_filename,
            stored_filename,
            storage_path,
            media_type,
            mime_type,
            file_size,
            source_type,
            source_url,
            creator_name,
            license_name,
            license_url,
            attribution_text,
            brand_id,
            category_id
        )
    )

    return cursor.lastrowid


# --------------------------------------------------
# UPLOAD MEDIA
# --------------------------------------------------

@router.post(
    "/upload",
    status_code=status.HTTP_201_CREATED
)
async def upload_media(
    file: UploadFile = File(...),

    title: str | None = Form(default=None),
    description: str | None = Form(default=None),

    brand_id: int | None = Form(default=None),
    category_id: int | None = Form(default=None)
):

    # ----------------------------------------------
    # 1. VALIDATE ORIGINAL FILENAME
    # ----------------------------------------------

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    # Remove any directory information from filename
    original_filename = file.filename.replace("\\", "/").split("/")[-1]

    if not original_filename or original_filename in (".", ".."):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    # Extract file extension
    file_extension = Path(original_filename).suffix.lower()

    # Check whether the extension is supported
    if file_extension not in ALLOWED_FILES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format."
        )

    # Get media type and accepted MIME types
    media_type, allowed_mime_types = ALLOWED_FILES[file_extension]

    # Validate the supplied MIME type when available
    if file.content_type and file.content_type not in allowed_mime_types:
        raise HTTPException(
            status_code=400,
            detail="File extension and MIME type do not match."
        )

    mime_type = allowed_mime_types[0]

    # ----------------------------------------------
    # 2. GENERATE UNIQUE FILENAME
    # ----------------------------------------------

    stored_filename = f"{uuid.uuid4().hex}{file_extension}"

    # Select storage directory based on media type
    storage_directory = IMAGE_DIR if media_type == "image" else VIDEO_DIR

    # Create directories if they do not exist
    storage_directory.mkdir(parents=True, exist_ok=True)

    # Complete file path
    file_path = storage_directory / stored_filename

    # Relative path to save in SQLite
    storage_path = file_path.relative_to(BASE_DIR).as_posix()

    # ----------------------------------------------
    # 3. VALIDATE BRAND AND CATEGORY
    # ----------------------------------------------

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether the selected brand exists
        if brand_id is not None:

            cursor.execute(
                "SELECT id FROM brand_profiles WHERE id = ?",
                (brand_id,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Brand profile not found."
                )

        # Check whether the selected category exists
        if category_id is not None:

            cursor.execute(
                """
                SELECT brand_id
                FROM content_categories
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

            # Category must belong to the selected brand
            if brand_id is not None and category["brand_id"] != brand_id:
                raise HTTPException(
                    status_code=400,
                    detail="Selected category does not belong to this brand."
                )

            # If only category is provided, infer its brand
            if brand_id is None:
                brand_id = category["brand_id"]

        # ------------------------------------------
        # 4. SAVE FILE LOCALLY
        # ------------------------------------------

        file_size = 0

        try:
            with open(file_path, "xb") as destination:

                while True:

                    # Read file in 1 MB chunks
                    chunk = await file.read(1024 * 1024)

                    # Stop when no more data is available
                    if not chunk:
                        break

                    file_size += len(chunk)

                    # Enforce maximum file size
                    if file_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="File size exceeds the 100 MB limit."
                        )

                    destination.write(chunk)

            if file_size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty."
                )

        except Exception:
            # Remove incomplete file if upload fails
            if file_path.exists():
                file_path.unlink()

            raise

        # ------------------------------------------
        # 5. SAVE MEDIA METADATA IN SQLITE
        # ------------------------------------------

        # Use original filename as title if no title provided
        media_title = title.strip() if title else Path(original_filename).stem

        if not media_title:
            media_title = Path(original_filename).stem

        
        media_id = insert_media_record(
            cursor,
            title=media_title,
            description=description.strip() if description else None,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=storage_path,
            media_type=media_type,
            mime_type=mime_type,
            file_size=file_size,
            source_type="upload",
            brand_id=brand_id,
            category_id=category_id
        )

        # Save the database transaction
        connection.commit()

        # ------------------------------------------
        # 6. RETURN UPLOADED MEDIA DETAILS
        # ------------------------------------------

        cursor.execute(
            "SELECT * FROM media WHERE id = ?",
            (media_id,)
        )

        media = dict(cursor.fetchone())

        return {
            "message": "Media uploaded successfully.",
            "media": media
        }

    except sqlite3.Error:
        connection.rollback()

        # Remove saved file if database operation fails
        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Database error while saving media."
        )

    finally:
        connection.close()
        await file.close()


# --------------------------------------------------
# GET ALL MEDIA
# --------------------------------------------------

@router.get("")
def get_all_media(
    media_type: str | None = None,
    source_type: str | None = None,
    brand_id: int | None = None,
    category_id: int | None = None,
    limit: int = 50,
    offset: int = 0
):

    # Validate pagination
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100."
        )

    if offset < 0:
        raise HTTPException(
            status_code=400,
            detail="Offset cannot be negative."
        )

    # Validate media type
    if media_type is not None and media_type not in ("image", "video"):
        raise HTTPException(
            status_code=400,
            detail="Invalid media type."
        )

    # Validate source type
    allowed_sources = ("upload", "internet", "ai", "mixed")

    if source_type is not None and source_type not in allowed_sources:
        raise HTTPException(
            status_code=400,
            detail="Invalid source type."
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Start with a base query
        query = "SELECT * FROM media WHERE 1=1"

        # Store filter values separately
        parameters = []

        # Apply media type filter
        if media_type is not None:
            query += " AND media_type = ?"
            parameters.append(media_type)

        # Apply source type filter
        if source_type is not None:
            query += " AND source_type = ?"
            parameters.append(source_type)

        # Apply brand filter
        if brand_id is not None:
            query += " AND brand_id = ?"
            parameters.append(brand_id)

        # Apply category filter
        if category_id is not None:
            query += " AND category_id = ?"
            parameters.append(category_id)

        # Sort newest media first
        query += " ORDER BY id DESC"

        # Apply pagination
        query += " LIMIT ? OFFSET ?"

        parameters.extend([limit, offset])

        cursor.execute(query, parameters)

        media_records = cursor.fetchall()

        return {
            "total": len(media_records),
            "limit": limit,
            "offset": offset,
            "media": [dict(media) for media in media_records]
        }

    finally:
        connection.close()


# --------------------------------------------------
# GET SINGLE MEDIA
# --------------------------------------------------

@router.get("/{media_id}")
def get_single_media(media_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM media
            WHERE id = ?
            """,
            (media_id,)
        )

        media = cursor.fetchone()

        if media is None:
            raise HTTPException(
                status_code=404,
                detail="Media not found."
            )

        return dict(media)

    finally:
        connection.close()


# --------------------------------------------------
# UPDATE MEDIA
# --------------------------------------------------

@router.put("/{media_id}")
def update_media(media_id: int, media: MediaUpdate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether media exists
        cursor.execute(
            "SELECT id FROM media WHERE id = ?",
            (media_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Media not found."
            )

        # Check whether the selected brand exists
        if media.brand_id is not None:

            cursor.execute(
                "SELECT id FROM brand_profiles WHERE id = ?",
                (media.brand_id,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Brand profile not found."
                )

        # Check whether the selected category exists
        if media.category_id is not None:

            cursor.execute(
                """
                SELECT brand_id
                FROM content_categories
                WHERE id = ?
                """,
                (media.category_id,)
            )

            category = cursor.fetchone()

            if category is None:
                raise HTTPException(
                    status_code=404,
                    detail="Category not found."
                )

            # Ensure category belongs to the selected brand
            if (
                media.brand_id is not None
                and category["brand_id"] != media.brand_id
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Selected category does not belong to this brand."
                )

            # Automatically assign category's brand if brand is omitted
            if media.brand_id is None:
                media_brand_id = category["brand_id"]
            else:
                media_brand_id = media.brand_id

        else:
            media_brand_id = media.brand_id

        # Update media metadata
        cursor.execute(
            """
            UPDATE media
            SET
                title = ?,
                description = ?,
                source_type = ?,
                source_url = ?,
                creator_name = ?,
                license_name = ?,
                license_url = ?,
                attribution_text = ?,
                brand_id = ?,
                category_id = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                media.title,
                media.description,
                media.source_type,
                media.source_url,
                media.creator_name,
                media.license_name,
                media.license_url,
                media.attribution_text,
                media_brand_id,
                media.category_id,
                media_id
            )
        )

        connection.commit()

        # Retrieve updated media
        cursor.execute(
            "SELECT * FROM media WHERE id = ?",
            (media_id,)
        )

        updated_media = cursor.fetchone()

        return {
            "message": "Media updated successfully.",
            "media": dict(updated_media)
        }

    except sqlite3.IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=400,
            detail="Unable to update media because of a database constraint."
        )

    finally:
        connection.close()


# --------------------------------------------------
# DELETE MEDIA
# --------------------------------------------------

@router.delete("/{media_id}")
def delete_media(media_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Step 1: Find the media record
        cursor.execute(
            "SELECT * FROM media WHERE id = ?",
            (media_id,)
        )

        media_record = cursor.fetchone()

        if media_record is None:
            raise HTTPException(
                status_code=404,
                detail="Media not found."
            )

        # Step 2: Build the physical file path
        file_path = (
            BASE_DIR / media_record["storage_path"]
        ).resolve()

        # Make sure the file is inside our uploads directory
        if not file_path.is_relative_to(UPLOAD_DIR.resolve()):
            raise HTTPException(
                status_code=400,
                detail="Invalid media storage path."
            )

        # Step 3: Delete the physical file
        try:
            file_path.unlink(missing_ok=True)

        except OSError:
            raise HTTPException(
                status_code=500,
                detail="Unable to delete the media file."
            )

        # Step 4: Delete the database record
        cursor.execute(
            "DELETE FROM media WHERE id = ?",
            (media_id,)
        )

        connection.commit()

        return {
            "message": "Media deleted successfully.",
            "media_id": media_id
        }

    except sqlite3.Error:
        connection.rollback()

        raise HTTPException(
            status_code=500,
            detail="Database error while deleting media."
        )

    finally:
        connection.close()
