import json
import os
import urllib.error
import urllib.request

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from database import get_connection


# --------------------------------------------------
# ROUTER CONFIGURATION
# --------------------------------------------------

router = APIRouter(
    prefix="/api/ai-studio",
    tags=["AI Studio"]
)


# Ollama runs locally on the user's computer.
# These values can later be changed through environment variables.
OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen2.5:3b"
)


# --------------------------------------------------
# REQUEST SCHEMA
# --------------------------------------------------

class GenerationRequest(BaseModel):

    account_id: int = Field(gt=0)

    brand_id: int | None = Field(default=None, gt=0)

    category_id: int | None = Field(default=None, gt=0)

    format: Literal["post", "story", "reel"]

    generation_type: Literal[
        "caption",
        "content_ideas",
        "reel_script",
        "story",
        "carousel",
        "hashtags",
        "repurpose"
    ]

    topic: str = Field(min_length=1, max_length=300)

    tone: str = Field(default="natural", max_length=50)

    language: str = Field(default="English", max_length=50)

    variation_count: int = Field(default=3, ge=1, le=3)

    instructions: str | None = Field(
        default=None,
        max_length=2000
    )


# --------------------------------------------------
# CHECK OLLAMA CONNECTION
# --------------------------------------------------

def check_ollama_connection():

    url = f"{OLLAMA_BASE_URL}/api/tags"

    try:

        request = urllib.request.Request(
            url,
            method="GET"
        )

        with urllib.request.urlopen(
            request,
            timeout=5
        ) as response:

            data = json.loads(response.read().decode("utf-8"))

        available_models = [
            model.get("name")
            for model in data.get("models", [])
        ]

        model_available = (
            OLLAMA_MODEL in available_models
            or f"{OLLAMA_MODEL}:latest" in available_models
        )

        return {
            "connected": True,
            "model": OLLAMA_MODEL,
            "model_available": model_available,
            "available_models": available_models
        }

    except Exception:

        return {
            "connected": False,
            "model": OLLAMA_MODEL,
            "model_available": False,
            "available_models": []
        }


# --------------------------------------------------
# VALIDATE SELECTED DATABASE RECORDS
# --------------------------------------------------

def validate_generation_references(data):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        # Confirm that the selected Instagram account exists.
        cursor.execute(
            """
            SELECT id
            FROM instagram_accounts
            WHERE id = ?
              AND is_active = 1
            """,
            (data.account_id,)
        )

        if cursor.fetchone() is None:

            raise HTTPException(
                status_code=404,
                detail="Selected Instagram account was not found or is inactive."
            )

        # A brand is optional.
        if data.brand_id is not None:

            cursor.execute(
                """
                SELECT id
                FROM brand_profiles
                WHERE id = ?
                """,
                (data.brand_id,)
            )

            if cursor.fetchone() is None:

                raise HTTPException(
                    status_code=404,
                    detail="Selected brand profile was not found."
                )

        # A category is optional, but it must belong to the selected brand.
        if data.category_id is not None:

            if data.brand_id is None:

                raise HTTPException(
                    status_code=400,
                    detail="Select a brand before selecting a category."
                )

            cursor.execute(
                """
                SELECT id
                FROM content_categories
                WHERE id = ?
                  AND brand_id = ?
                """,
                (
                    data.category_id,
                    data.brand_id
                )
            )

            if cursor.fetchone() is None:

                raise HTTPException(
                    status_code=404,
                    detail="Selected category does not belong to the selected brand."
                )

    finally:

        connection.close()


# --------------------------------------------------
# BUILD AI PROMPT
# --------------------------------------------------

def build_generation_prompt(data):

    instructions = data.instructions or "None"

    return f"""
You are an expert Instagram content creator and social media strategist.

Create Instagram content using the following requirements.

TOPIC:
{data.topic}

CONTENT FORMAT:
{data.format}

GENERATION TYPE:
{data.generation_type}

TONE:
{data.tone}

LANGUAGE:
{data.language}

ADDITIONAL INSTRUCTIONS:
{instructions}

NUMBER OF VARIATIONS:
{data.variation_count}

REQUIREMENTS:

1. Create exactly {data.variation_count} different variations.
2. Make every variation original and engaging.
3. Keep the content appropriate for Instagram.
4. Follow the requested language and tone.
5. Avoid unnecessary explanations outside the content.
6. For hashtags, return relevant hashtags.
7. For reel scripts, structure the caption field as a usable script.
8. For carousel content, include slide-wise content in the caption field.
9. For content ideas, provide a distinct idea in each variation.

Return ONLY valid JSON in this exact structure:

{{
    "variations": [
        {{
            "hook": "Opening hook",
            "caption": "Main content",
            "hashtags": "#example #instagram"
        }}
    ]
}}
"""


# --------------------------------------------------
# GENERATE CONTENT USING OLLAMA
# --------------------------------------------------

def generate_with_ollama(prompt):

    url = f"{OLLAMA_BASE_URL}/api/chat"

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You generate high-quality Instagram content and return valid JSON only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.8
        }
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=180
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        message = result.get("message", {}).get("content", "")

        if not message:

            raise HTTPException(
                status_code=502,
                detail="The AI model returned an empty response."
            )

        try:

            generated_data = json.loads(message)

        except json.JSONDecodeError:

            raise HTTPException(
                status_code=502,
                detail="The AI model returned an invalid JSON response."
            )

        return generated_data

    except urllib.error.URLError:

        raise HTTPException(
            status_code=503,
            detail="Unable to connect to Ollama. Make sure Ollama is running."
        )

    except TimeoutError:

        raise HTTPException(
            status_code=504,
            detail="AI generation timed out. Please try again."
        )


# --------------------------------------------------
# AI STUDIO STATUS
# --------------------------------------------------

@router.get("/status")
def get_ai_studio_status():

    ollama = check_ollama_connection()

    return {
        "provider": "ollama",
        "connected": ollama["connected"],
        "model": ollama["model"],
        "model_available": ollama["model_available"],
        "available_models": ollama["available_models"]
    }


# --------------------------------------------------
# GENERATE CONTENT
# --------------------------------------------------

@router.post("/generate")
def generate_content(data: GenerationRequest):

    # Validate the account, brand and category before generation.
    validate_generation_references(data)

    # Check whether Ollama is running.
    ollama_status = check_ollama_connection()

    if not ollama_status["connected"]:

        raise HTTPException(
            status_code=503,
            detail="Ollama is not running. Start Ollama and try again."
        )

    if not ollama_status["model_available"]:

        raise HTTPException(
            status_code=503,
            detail=f"The configured model '{OLLAMA_MODEL}' is not installed in Ollama."
        )

    # Build the prompt from the user's form selections.
    prompt = build_generation_prompt(data)

    # Send the prompt to the local AI model.
    generated_data = generate_with_ollama(prompt)

    variations = generated_data.get("variations")

    if not isinstance(variations, list):

        raise HTTPException(
            status_code=502,
            detail="The AI model returned an unexpected response structure."
        )

    # Validate and normalize the model's output.
    cleaned_variations = []

    for index, variation in enumerate(
        variations[:data.variation_count],
        start=1
    ):

        if not isinstance(variation, dict):

            continue

        caption = str(
            variation.get("caption") or ""
        ).strip()

        if not caption:

            continue

        cleaned_variations.append({
            "variation_number": index,
            "hook": str(
                variation.get("hook") or ""
            ).strip(),
            "caption": caption,
            "hashtags": str(
                variation.get("hashtags") or ""
            ).strip()
        })

    if len(cleaned_variations) != data.variation_count:

        raise HTTPException(
            status_code=502,
            detail="The AI model did not generate the requested number of valid variations. Please try again."
        )

    return {
        "message": "Content generated successfully.",
        "provider": "ollama",
        "model": OLLAMA_MODEL,
        "variations": cleaned_variations
    }