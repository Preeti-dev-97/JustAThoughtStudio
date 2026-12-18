
import sqlite3
from pathlib import Path

# Find the main project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Database directory
DATABASE_DIR = BASE_DIR / "database"

# Create database directory if it does not exist
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

# Database file path
DATABASE_PATH = DATABASE_DIR / "JustAThoughtStudio.db"


def get_connection():
    """
    Create and return a SQLite database connection.
    """

    connection = sqlite3.connect(DATABASE_PATH)

    # Enable foreign key constraints
    connection.execute("PRAGMA foreign_keys = ON")

    # Return rows as dictionary-like objects
    connection.row_factory = sqlite3.Row

    return connection


def initialize_database():
    """
    Create the required database tables.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Instagram accounts table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS instagram_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                display_name TEXT,
                account_type TEXT NOT NULL DEFAULT 'creator',
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Brand profiles table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS brand_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand_name TEXT NOT NULL,
                description TEXT,
                niche TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Content categories table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand_id INTEGER NOT NULL,
                category_name TEXT NOT NULL,
                description TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (brand_id)
                    REFERENCES brand_profiles(id)
                    ON DELETE CASCADE,

                UNIQUE (brand_id, category_name)
            )
        """)

        # Index for faster category lookup by brand
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_content_categories_brand_id
            ON content_categories(brand_id)
        """)

        # Media library table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS media (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                title TEXT NOT NULL,
                description TEXT,

                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                storage_path TEXT NOT NULL UNIQUE,

                media_type TEXT NOT NULL
                    CHECK (media_type IN ('image', 'video')),

                mime_type TEXT NOT NULL,
                file_size INTEGER NOT NULL
                    CHECK (file_size >= 0),

                source_type TEXT NOT NULL
                    CHECK (
                        source_type IN (
                            'upload',
                            'internet',
                            'ai',
                            'mixed'
                        )
                    ),

                source_url TEXT,
                creator_name TEXT,

                license_name TEXT,
                license_url TEXT,
                attribution_text TEXT,

                brand_id INTEGER,
                category_id INTEGER,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (brand_id)
                    REFERENCES brand_profiles(id)
                    ON DELETE SET NULL,

                FOREIGN KEY (category_id)
                    REFERENCES content_categories(id)
                    ON DELETE SET NULL
            )
        """)

        # Main content records created through Content Studio.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS contents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                account_id INTEGER NOT NULL,
                brand_id INTEGER,
                category_id INTEGER,

                format TEXT NOT NULL
                    CHECK (format IN ('post', 'story', 'reel')),

                topic TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft', 'approved', 'discarded')),

                selected_variation_id INTEGER,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (account_id)
                    REFERENCES instagram_accounts(id)
                    ON DELETE RESTRICT,

                FOREIGN KEY (brand_id)
                    REFERENCES brand_profiles(id)
                    ON DELETE SET NULL,

                FOREIGN KEY (category_id)
                    REFERENCES content_categories(id)
                    ON DELETE SET NULL
            )
        """)

        # Stores the different AI-generated content options.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_variations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                content_id INTEGER NOT NULL,

                variation_number INTEGER NOT NULL
                    CHECK (variation_number > 0),

                hook TEXT,
                caption TEXT NOT NULL,
                hashtags TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (content_id)
                    REFERENCES contents(id)
                    ON DELETE CASCADE,

                UNIQUE (content_id, variation_number)
            )
        """)

        # Connects content drafts to existing Media Library records.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_media (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                content_id INTEGER NOT NULL,
                media_id INTEGER NOT NULL,

                sort_order INTEGER NOT NULL DEFAULT 1,

                FOREIGN KEY (content_id)
                    REFERENCES contents(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (media_id)
                    REFERENCES media(id)
                    ON DELETE RESTRICT,

                UNIQUE (content_id, media_id)
            )
        """)

        # Improve lookups when filtering content and its related records.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_contents_account_id
            ON contents(account_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_contents_status
            ON contents(status)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_variations_content_id
            ON content_variations(content_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_media_content_id
            ON content_media(content_id)
        """)


        # ==========================================
        # CONTENT PLANS TABLE
        # ==========================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                content_id INTEGER NOT NULL,

                scheduled_at TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'scheduled'
                    CHECK (status IN ('scheduled', 'published', 'cancelled')),

                notes TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (content_id)
                    REFERENCES contents(id)
                    ON DELETE CASCADE,

                UNIQUE (content_id)
            )
        """)

        # Helps retrieve plans efficiently by scheduled date and time.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_plans_scheduled_at
            ON content_plans(scheduled_at)
        """)

        # Helps filter plans by their current status.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_plans_status
            ON content_plans(status)
        """)

        # ==========================================
        # CONTENT APPROVALS TABLE
        # ==========================================

        # Stores the approval status and review feedback for each content item.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_approvals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                content_id INTEGER NOT NULL UNIQUE,

                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (
                        status IN ('pending', 'approved', 'rejected')
                    ),

                review_notes TEXT,

                submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                reviewed_at TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (content_id)
                    REFERENCES contents(id)
                    ON DELETE CASCADE
            )
        """)

        # Helps filter approval records by their status.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_approvals_status
            ON content_approvals(status)
        """)

        # Helps retrieve approval records by submission date.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_approvals_submitted_at
            ON content_approvals(submitted_at)
        """)

        # Index for faster media filtering by brand
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_media_brand_id
            ON media(brand_id)
        """)

        # Index for faster media filtering by category
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_media_category_id
            ON media(category_id)
        """)

        # Index for filtering images and videos
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_media_media_type
            ON media(media_type)
        """)

        # Index for filtering by media source
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_media_source_type
            ON media(source_type)
        """)

        # Stores publishing jobs created for approved content.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS publishing_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                content_id INTEGER NOT NULL,

                scheduled_at TEXT,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN (
                        'pending',
                        'scheduled',
                        'processing',
                        'published',
                        'failed',
                        'cancelled'
                    )),

                platform TEXT NOT NULL DEFAULT 'instagram',

                attempts INTEGER NOT NULL DEFAULT 0,

                error_message TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (content_id)
                    REFERENCES contents(id)
                    ON DELETE CASCADE
            )
        """)

        # Stores the result of each publishing attempt.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS publishing_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                publishing_job_id INTEGER NOT NULL,

                status TEXT NOT NULL
                    CHECK(status IN ('published', 'failed')),

                platform_post_id TEXT,
                platform_post_url TEXT,

                response_message TEXT,

                published_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (publishing_job_id)
                    REFERENCES publishing_jobs(id)
                    ON DELETE CASCADE
            )
        """)

        # Indexes improve filtering and retrieval performance.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_publishing_jobs_status
            ON publishing_jobs(status)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_publishing_jobs_scheduled_at
            ON publishing_jobs(scheduled_at)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_publishing_history_job_id
            ON publishing_history(publishing_job_id)
        """)

        # Stores content-generation preferences for each Instagram account.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS account_preferences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                account_id INTEGER NOT NULL UNIQUE,

                niche TEXT,
                target_audience TEXT,
                content_style TEXT,

                preferred_language TEXT NOT NULL DEFAULT 'English',
                preferred_tone TEXT NOT NULL DEFAULT 'natural',

                content_categories TEXT,
                preferred_formats TEXT,

                hashtag_preferences TEXT,
                keywords TEXT,
                content_instructions TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (account_id)
                    REFERENCES instagram_accounts(id)
                    ON DELETE CASCADE
            )
        """)

        connection.commit()

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_database_info():
    """
    Return the database path and available tables.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)

        tables = [row["name"] for row in cursor.fetchall()]

        return {
            "database": DATABASE_PATH.name,
            "location": str(DATABASE_PATH),
            "tables": tables
        }

    finally:
        connection.close()
