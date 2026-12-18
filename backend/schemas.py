
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


# --------------------------------------------------
# INSTAGRAM ACCOUNT SCHEMAS
# --------------------------------------------------

class AccountCreate(InputModel):
    username: str = Field(min_length=1, max_length=30)
    display_name: str | None = Field(default=None, max_length=100)
    account_type: Literal["creator", "business"] = "creator"


class AccountUpdate(InputModel):
    username: str = Field(min_length=1, max_length=30)
    display_name: str | None = Field(default=None, max_length=100)
    account_type: Literal["creator", "business"]
    is_active: bool

# --------------------------------------------------
# ACCOUNT CONTENT PREFERENCES
# --------------------------------------------------

class AccountPreferencesUpdate(InputModel):

    niche: str | None = Field(default=None, max_length=200)

    target_audience: str | None = Field(
        default=None,
        max_length=500
    )

    content_style: str | None = Field(
        default=None,
        max_length=500
    )

    preferred_language: str = Field(
        default="English",
        max_length=50
    )

    preferred_tone: str = Field(
        default="natural",
        max_length=50
    )

    content_categories: list[str] = Field(
        default_factory=list,
        max_length=30
    )

    preferred_formats: list[
        Literal["post", "reel", "story", "carousel"]
    ] = Field(
        default_factory=lambda: ["post", "reel", "story"]
    )

    hashtag_preferences: str | None = Field(
        default=None,
        max_length=1000
    )

    keywords: list[str] = Field(
        default_factory=list,
        max_length=50
    )

    content_instructions: str | None = Field(
        default=None,
        max_length=2000
    )

# --------------------------------------------------
# BRAND SCHEMAS
# --------------------------------------------------

class BrandCreate(InputModel):
    brand_name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    niche: str | None = Field(default=None, max_length=100)


class BrandUpdate(InputModel):
    brand_name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    niche: str | None = Field(default=None, max_length=100)


# --------------------------------------------------
# CONTENT CATEGORY SCHEMAS
# --------------------------------------------------

class CategoryCreate(InputModel):
    brand_id: int = Field(gt=0)
    category_name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class CategoryUpdate(InputModel):
    brand_id: int = Field(gt=0)
    category_name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


# --------------------------------------------------
# MEDIA LIBRARY SCHEMAS
# --------------------------------------------------

class MediaUpdate(InputModel):
    title: str = Field(min_length=1, max_length=200)

    description: str | None = Field(default=None, max_length=1000)

    source_type: Literal["upload", "internet", "ai", "mixed"]

    source_url: str | None = Field(default=None, max_length=2000)

    creator_name: str | None = Field(default=None, max_length=200)

    license_name: str | None = Field(default=None, max_length=200)

    license_url: str | None = Field(default=None, max_length=2000)

    attribution_text: str | None = Field(default=None, max_length=1000)

    brand_id: int | None = Field(default=None, gt=0)

    category_id: int | None = Field(default=None, gt=0)

# -------------------------
# Content Studio Schemas
# -------------------------

class ContentCreate(InputModel):
    account_id: int = Field(gt=0)
    brand_id: int | None = Field(default=None, gt=0)
    category_id: int | None = Field(default=None, gt=0)

    format: Literal["post", "story", "reel"]
    topic: str = Field(min_length=1, max_length=300)


class ContentUpdate(InputModel):
    account_id: int = Field(gt=0)
    brand_id: int | None = Field(default=None, gt=0)
    category_id: int | None = Field(default=None, gt=0)

    format: Literal["post", "story", "reel"]
    topic: str = Field(min_length=1, max_length=300)
    status: Literal["draft", "approved", "discarded"]


class ContentVariationCreate(InputModel):
    variation_number: int = Field(ge=1, le=3)
    hook: str | None = Field(default=None, max_length=500)
    caption: str = Field(min_length=1, max_length=5000)
    hashtags: str | None = Field(default=None, max_length=2000)


class ContentVariationSelect(InputModel):
    variation_id: int = Field(gt=0)


class ContentMediaAttach(InputModel):
    media_id: int = Field(gt=0)
    sort_order: int = Field(default=1, ge=1)


# --------------------------------------------------
# CONTENT PLANNER SCHEMAS
# --------------------------------------------------

class ContentPlanCreate(InputModel):
    # ID of the existing content to schedule.
    content_id: int = Field(gt=0)

    # Planned publishing date and time.
    scheduled_at: datetime

    # Optional notes for this planned content.
    notes: str | None = Field(default=None, max_length=1000)


class ContentPlanUpdate(InputModel):
    # New publishing date and time.
    scheduled_at: datetime

    # Current planning status.
    status: Literal["scheduled", "published", "cancelled"]

    # Optional planning notes.
    notes: str | None = Field(default=None, max_length=1000)
