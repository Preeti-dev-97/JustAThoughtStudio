
import sqlite3
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, status
from routers.categories import router as category_router
from routers.media import router as media_router
from routers.internet_media import router as internet_media_router
from routers.content import router as content_router
from routers.planner import router as planner_router
from routers.approvals import router as approvals_router
from routers.ai_studio import router as ai_studio_router
from pathlib import Path
from fastapi.staticfiles import StaticFiles

from database import initialize_database, get_database_info, get_connection

from schemas import (
    AccountCreate,
    AccountUpdate,
    BrandCreate,
    BrandUpdate,
    AccountPreferencesUpdate
)

# Initialize database when application starts
@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="Just a Thought Studio API",
    description="Backend API for managing Instagram content and brands.",
    version="1.0.0",
    lifespan=lifespan
)

# Directory containing uploaded images and videos
UPLOADS_DIR = Path(__file__).resolve().parent / "uploads"

# Create the directory before mounting it.
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Serve uploaded files through the /uploads URL
app.mount(
    "/uploads",
    StaticFiles(directory=UPLOADS_DIR),
    name="uploads"
)

# Find the frontend directory relative to this Python file.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

# Serve frontend files under the /app URL.
app.mount(
    "/app",
    StaticFiles(directory=FRONTEND_DIR, html=True),
    name="frontend"
)

app.include_router(category_router)
app.include_router(media_router)
app.include_router(internet_media_router)
app.include_router(content_router)
app.include_router(planner_router)
app.include_router(approvals_router)
app.include_router(ai_studio_router)

# --------------------------------------------------
# GENERAL ENDPOINTS
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to Just a Thought Studio!",
        "application": "Just a Thought Studio",
        "status": "Running"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Backend is working successfully",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/api/info")
def application_info():
    return {
        "name": "Just a Thought Studio",
        "version": "1.0.0",
        "description": "An AI-powered and real-content Instagram studio",
        "features": [
            "Instagram account management",
            "Brand management",
            "Content planning",
            "Real media discovery and downloads",
            "AI content generation",
            "Mixed media creation"
        ]
    }


@app.get("/api/database")
def database_info():
    return get_database_info()


# --------------------------------------------------
# INSTAGRAM ACCOUNT CRUD
# --------------------------------------------------

# CREATE ACCOUNT
@app.post(
    "/api/accounts",
    status_code=status.HTTP_201_CREATED
)
def create_account(account: AccountCreate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO instagram_accounts
            (username, display_name, account_type)
            VALUES (?, ?, ?)
            """,
            (
                account.username,
                account.display_name,
                account.account_type
            )
        )

        account_id = cursor.lastrowid

        connection.commit()

        cursor.execute(
            "SELECT * FROM instagram_accounts WHERE id = ?",
            (account_id,)
        )

        return dict(cursor.fetchone())

    except sqlite3.IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="This Instagram username already exists."
        )

    finally:
        connection.close()


# READ ALL ACCOUNTS
@app.get("/api/accounts")
def get_accounts():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM instagram_accounts ORDER BY id DESC"
        )

        accounts = cursor.fetchall()

        return [dict(account) for account in accounts]

    finally:
        connection.close()


# READ SINGLE ACCOUNT
@app.get("/api/accounts/{account_id}")
def get_account(account_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM instagram_accounts WHERE id = ?",
            (account_id,)
        )

        account = cursor.fetchone()

        if account is None:
            raise HTTPException(
                status_code=404,
                detail="Instagram account not found."
            )

        return dict(account)

    finally:
        connection.close()


# UPDATE ACCOUNT
@app.put("/api/accounts/{account_id}")
def update_account(account_id: int, account: AccountUpdate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE instagram_accounts
            SET username = ?,
                display_name = ?,
                account_type = ?,
                is_active = ?
            WHERE id = ?
            """,
            (
                account.username,
                account.display_name,
                account.account_type,
                int(account.is_active),
                account_id
            )
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Instagram account not found."
            )

        connection.commit()

        cursor.execute(
            "SELECT * FROM instagram_accounts WHERE id = ?",
            (account_id,)
        )

        return dict(cursor.fetchone())

    except sqlite3.IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="This Instagram username already exists."
        )

    finally:
        connection.close()


# DELETE ACCOUNT
@app.delete("/api/accounts/{account_id}")
def delete_account(account_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM instagram_accounts WHERE id = ?",
            (account_id,)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Instagram account not found."
            )

        connection.commit()

        return {
            "message": "Instagram account deleted successfully."
        }

    finally:
        connection.close()


# --------------------------------------------------
# BRAND PROFILE CRUD
# --------------------------------------------------

# CREATE BRAND
@app.post(
    "/api/brands",
    status_code=status.HTTP_201_CREATED
)
def create_brand(brand: BrandCreate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO brand_profiles
            (brand_name, description, niche)
            VALUES (?, ?, ?)
            """,
            (
                brand.brand_name,
                brand.description,
                brand.niche
            )
        )

        brand_id = cursor.lastrowid

        connection.commit()

        cursor.execute(
            "SELECT * FROM brand_profiles WHERE id = ?",
            (brand_id,)
        )

        return dict(cursor.fetchone())

    finally:
        connection.close()


# READ ALL BRANDS
@app.get("/api/brands")
def get_brands():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM brand_profiles ORDER BY id DESC"
        )

        brands = cursor.fetchall()

        return [dict(brand) for brand in brands]

    finally:
        connection.close()


# READ SINGLE BRAND
@app.get("/api/brands/{brand_id}")
def get_brand(brand_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM brand_profiles WHERE id = ?",
            (brand_id,)
        )

        brand = cursor.fetchone()

        if brand is None:
            raise HTTPException(
                status_code=404,
                detail="Brand profile not found."
            )

        return dict(brand)

    finally:
        connection.close()


# UPDATE BRAND
@app.put("/api/brands/{brand_id}")
def update_brand(brand_id: int, brand: BrandUpdate):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE brand_profiles
            SET brand_name = ?,
                description = ?,
                niche = ?
            WHERE id = ?
            """,
            (
                brand.brand_name,
                brand.description,
                brand.niche,
                brand_id
            )
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Brand profile not found."
            )

        connection.commit()

        cursor.execute(
            "SELECT * FROM brand_profiles WHERE id = ?",
            (brand_id,)
        )

        return dict(cursor.fetchone())

    finally:
        connection.close()


# DELETE BRAND
@app.delete("/api/brands/{brand_id}")
def delete_brand(brand_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM brand_profiles WHERE id = ?",
            (brand_id,)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Brand profile not found."
            )

        connection.commit()

        return {
            "message": "Brand profile deleted successfully."
        }

    finally:
        connection.close()

# --------------------------------------------------
# ACCOUNT CONTENT PREFERENCES
# --------------------------------------------------

@app.get("/api/accounts/{account_id}/preferences")
def get_account_preferences(account_id: int):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Confirm that the Instagram account exists.
        cursor.execute(
            """
            SELECT id
            FROM instagram_accounts
            WHERE id = ?
            """,
            (account_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Instagram account not found."
            )

        cursor.execute(
            """
            SELECT *
            FROM account_preferences
            WHERE account_id = ?
            """,
            (account_id,)
        )

        preferences = cursor.fetchone()

        if preferences is None:
            return {
                "account_id": account_id,
                "niche": "",
                "target_audience": "",
                "content_style": "",
                "preferred_language": "English",
                "preferred_tone": "natural",
                "content_categories": [],
                "preferred_formats": ["post", "reel", "story"],
                "hashtag_preferences": "",
                "keywords": [],
                "content_instructions": ""
            }

        result = dict(preferences)

        # Convert JSON strings back into Python lists.
        result["content_categories"] = json.loads(
            result["content_categories"] or "[]"
        )

        result["preferred_formats"] = json.loads(
            result["preferred_formats"] or "[]"
        )

        result["keywords"] = json.loads(
            result["keywords"] or "[]"
        )

        return result

    finally:
        connection.close()


@app.put("/api/accounts/{account_id}/preferences")
def update_account_preferences(
    account_id: int,
    preferences: AccountPreferencesUpdate
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id
            FROM instagram_accounts
            WHERE id = ?
            """,
            (account_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Instagram account not found."
            )

        cursor.execute(
            """
            INSERT INTO account_preferences (
                account_id,
                niche,
                target_audience,
                content_style,
                preferred_language,
                preferred_tone,
                content_categories,
                preferred_formats,
                hashtag_preferences,
                keywords,
                content_instructions
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(account_id)
            DO UPDATE SET
                niche = excluded.niche,
                target_audience = excluded.target_audience,
                content_style = excluded.content_style,
                preferred_language = excluded.preferred_language,
                preferred_tone = excluded.preferred_tone,
                content_categories = excluded.content_categories,
                preferred_formats = excluded.preferred_formats,
                hashtag_preferences = excluded.hashtag_preferences,
                keywords = excluded.keywords,
                content_instructions = excluded.content_instructions,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                account_id,
                preferences.niche,
                preferences.target_audience,
                preferences.content_style,
                preferences.preferred_language,
                preferences.preferred_tone,
                json.dumps(preferences.content_categories),
                json.dumps(preferences.preferred_formats),
                preferences.hashtag_preferences,
                json.dumps(preferences.keywords),
                preferences.content_instructions
            )
        )

        connection.commit()

        return {
            "message": "Account content preferences saved successfully.",
            "account_id": account_id
        }

    finally:
        connection.close()