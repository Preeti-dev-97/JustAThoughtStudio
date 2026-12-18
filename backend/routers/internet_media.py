
import httpx
import struct
import re
from html import unescape
import time
import asyncio
from routers.media import (
    insert_media_record,
    ALLOWED_FILES,
    IMAGE_DIR,
    VIDEO_DIR,
    BASE_DIR,
    MAX_FILE_SIZE
)
from pathlib import Path
import uuid
import sqlite3
import ipaddress
import socket
from urllib.parse import urlparse, urljoin

from database import get_connection

from config import PIXABAY_API_KEY

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

# Stores temporary download cooldowns for rate-limited hosts.
download_cooldowns = {}

# Create a separate router for internet media features.
router = APIRouter(
    prefix="/api/internet-media",
    tags=["Internet Media"]
)

class InternetMediaImportRequest(BaseModel):
    """
    Information required to import an internet media item.
    """

    title: str = Field(..., min_length=1, max_length=255)

    media_type: str

    source_name: str

    # Optional because NASA and Internet Archive need URL resolution.
    media_url: str | None = None

    asset_url: str | None = None

    metadata_url: str | None = None

    source_url: str | None = None

    creator_name: str | None = None

    license_name: str | None = None

    license_url: str | None = None

    attribution_text: str | None = None

    description: str | None = None

    brand_id: int | None = None

    category_id: int | None = None

# Openverse image search API.
OPENVERSE_API_URL = "https://api.openverse.org/v1/images/"

@router.get("/openverse/search")
async def search_openverse(
    q: str = Query(..., min_length=2, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=20)
):
    """
    Search openly licensed images using Openverse.
    """

    # Parameters sent to the Openverse API.
    params = {
        "q": q,
        "page": page,
        "page_size": page_size,
        "mature": "false"
    }

    try:
        # Create an HTTP client and send the API request.
        async with httpx.AsyncClient(timeout=20.0) as client:

            response = await client.get(
                OPENVERSE_API_URL,
                params=params
            )

            # Raise an exception if Openverse returns an error.
            response.raise_for_status()

            # Convert the JSON response into a Python dictionary.
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Openverse request timed out. Please try again."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)
        raise HTTPException(
            status_code=502,
            detail=f"Openverse API returned status {error.response.status_code}."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Openverse."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Openverse returned an invalid response."
        )
    
    # Convert provider-specific results into our common format.
    results = []

    for item in data.get("results", []):

        results.append({
            "id": item.get("id"),
            "title": item.get("title") or "Untitled image",
            "media_type": "image",
            "source_type": "internet",
            "source_name": "Openverse",

            "preview_url": item.get("thumbnail") or item.get("url"),
            "media_url": item.get("url"),
            "source_url": item.get("foreign_landing_url"),

            "creator_name": item.get("creator"),
            "creator_url": item.get("creator_url"),

            "license_name": item.get("license"),
            "license_version": item.get("license_version"),
            "license_url": item.get("license_url"),

            "attribution_text": item.get("attribution"),

            "width": item.get("width"),
            "height": item.get("height"),

            # Filled using the image detail endpoint below.
            "file_size": None
        })

    # Fetch file sizes for all returned images.
    # Limit concurrent requests to avoid overwhelming Openverse.
    semaphore = asyncio.Semaphore(5)

    
    async def fetch_openverse_file_size(client, media_item):

        image_id = media_item.get("id")

        if not image_id:
            return None

        detail_url = f"{OPENVERSE_API_URL}{image_id}/"

        async with semaphore:
            try:
                # First, ask Openverse for the image's catalog details.
                detail_response = await client.get(detail_url)
                detail_response.raise_for_status()

                detail_data = detail_response.json()

                # Openverse names this field "filesize".
                file_size = detail_data.get("filesize")

                if file_size is not None:
                    try:
                        file_size = int(file_size)
                        if file_size > 0:
                            return file_size
                    except (TypeError, ValueError):
                        pass

            except (httpx.HTTPError, ValueError):
                pass

            # If Openverse has no catalog size, try the original image URL.
            media_url = media_item.get("media_url")

            if not media_url:
                return None

            try:
                # Validate the external URL before making the request.
                await validate_media_url(media_url)

                # Do not follow redirects here. This avoids silently
                # requesting an unvalidated redirect destination.
                head_response = await client.head(
                    media_url,
                    follow_redirects=False
                )

                if head_response.status_code == 200:
                    content_length = head_response.headers.get(
                        "content-length"
                    )

                    if content_length and content_length.isdigit():
                        return int(content_length)

            except (httpx.HTTPError, HTTPException, ValueError):
                pass

        return None


    async with httpx.AsyncClient(timeout=15.0) as detail_client:

        file_sizes = await asyncio.gather(
            *[
                fetch_openverse_file_size(detail_client, item)
                for item in results
            ]
        )

    # Attach the returned sizes to their corresponding results.
    for item, file_size in zip(results, file_sizes):
        item["file_size"] = file_size


    # Return a predictable response to our frontend.
    return {
        "source": "Openverse",
        "query": q,
        "page": data.get("page", page),
        "page_count": data.get("page_count", 0),
        "total_results": data.get("result_count", 0),
        "results": results
    }

# Wikimedia Commons API.
WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"

def clean_wikimedia_metadata(metadata, field):
    """
    Extract readable text from Wikimedia metadata.

    Wikimedia sometimes returns metadata containing HTML tags.
    """

    value = metadata.get(field, {}).get("value", "")

    if not value:
        return None

    # Remove HTML tags.
    value = re.sub(r"<[^>]+>", "", value)

    # Convert HTML entities into normal characters.
    return unescape(value).strip()

@router.get("/wikimedia/search")
async def search_wikimedia(
    q: str = Query(..., min_length=2, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=20)
):
    """
    Search images and videos from Wikimedia Commons.
    """

    # MediaWiki API search parameters.
    params = {
        "action": "query",
        "format": "json",
        "formatversion": 2,
        "generator": "search",
        "gsrsearch": q,
        "gsrnamespace": 6,
        "gsrlimit": page_size,
        "gsroffset": (page - 1) * page_size,
        "prop": "imageinfo",
        "iiprop": "url|mime|size|extmetadata|mediatype",
        "iiurlwidth": 500,
        "iiextmetadatalanguage": "en"
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:

            response = await client.get(
                WIKIMEDIA_API_URL,
                params=params,
                headers={
                    "User-Agent": "JustAThoughtStudio/1.0"
                }
            )

            response.raise_for_status()
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Wikimedia request timed out. Please try again."
        )

    except httpx.HTTPStatusError as error:
        
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)

        raise HTTPException(
            status_code=502,
            detail=f"Wikimedia API returned status {error.response.status_code}."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Wikimedia Commons."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Wikimedia returned an invalid response."
        )

    results = []

    # MediaWiki returns matching file pages under query.pages.
    pages = data.get("query", {}).get("pages", [])

    for page_item in pages:

        image_info_list = page_item.get("imageinfo", [])

        if not image_info_list:
            continue

        info = image_info_list[0]

        mime_type = info.get("mime", "")

        # We currently support images and videos only.
        if not (
            mime_type.startswith("image/")
            or mime_type.startswith("video/")
        ):
            continue

        metadata = info.get("extmetadata", {})

        title = page_item.get("title", "Untitled media")

        results.append({
            "id": str(page_item.get("pageid")),
            "title": title.replace("File:", ""),
            "media_type": (
                "video" if mime_type.startswith("video/") else "image"
            ),
            "source_type": "internet",
            "source_name": "Wikimedia Commons",

            "preview_url": info.get("thumburl") or info.get("url"),
            "media_url": info.get("url"),

            "source_url": (
                "https://commons.wikimedia.org/wiki/"
                + title.replace(" ", "_")
            ),

            "creator_name": clean_wikimedia_metadata(
                metadata, "Artist"
            ),

            "license_name": clean_wikimedia_metadata(
                metadata, "LicenseShortName"
            ),

            "license_url": clean_wikimedia_metadata(
                metadata, "LicenseUrl"
            ),

            "attribution_text": clean_wikimedia_metadata(
                metadata, "Credit"
            ),

            "mime_type": mime_type,
            "width": info.get("width"),
            "height": info.get("height"),
            "file_size": info.get("size")
        })

    return {
        "source": "Wikimedia Commons",
        "query": q,
        "page": page,
        "total_results": None,
        "returned_results": len(results),
        "results": results
    }


# NASA Image and Video Library API.
NASA_API_URL = "https://images-api.nasa.gov"

@router.get("/nasa/search")
async def search_nasa(
    q: str = Query(..., min_length=2, max_length=200),
    media_type: str = Query("image", pattern="^(image|video)$"),
    page: int = Query(1, ge=1, le=100),
    page_size: int = Query(20, ge=1, le=100)
):
    """
    Search images or videos from NASA's media library.
    """

    # Parameters sent to NASA.
    params = {
        "q": q,
        "media_type": media_type,
        "page": page,
        "page_size": page_size
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:

            response = await client.get(
                f"{NASA_API_URL}/search",
                params=params
            )

            response.raise_for_status()
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="NASA request timed out. Please try again."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)
        raise HTTPException(
            status_code=502,
            detail=f"NASA API returned status {error.response.status_code}."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to NASA."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="NASA returned an invalid response."
        )

    collection = data.get("collection", {})
    items = collection.get("items", [])

    results = []

    for item in items:

        # NASA stores descriptive information inside a data list.
        item_data = item.get("data", [])

        if not item_data:
            continue

        details = item_data[0]

        nasa_id = details.get("nasa_id")

        # Find the preview image URL.
        preview_url = None

        for link in item.get("links", []):
            if link.get("rel") == "preview":
                preview_url = link.get("href")
                break

        results.append({
            "id": nasa_id,
            "title": details.get("title") or "Untitled NASA media",
            "description": details.get("description"),

            "media_type": details.get("media_type"),
            "source_type": "internet",
            "source_name": "NASA",

            "preview_url": preview_url,

            # NASA provides a separate asset manifest.
            # We will resolve the actual downloadable file later.
            "media_url": None,
            "asset_url": (
                f"{NASA_API_URL}/asset/{nasa_id}"
                if nasa_id else None
            ),

            "source_url": (
                f"https://images.nasa.gov/details/{nasa_id}"
                if nasa_id else None
            ),

            "creator_name": (
                details.get("photographer")
                or details.get("secondary_creator")
            ),

            "center": details.get("center"),
            "date_created": details.get("date_created"),
            "keywords": details.get("keywords", []),

            # NASA is the source, but individual items can have
            # third-party material or special usage restrictions.
            "license_name": None,
            "license_url": (
                "https://www.nasa.gov/nasa-brand-center/images-and-media/"
            ),

            "attribution_text": (
                f"NASA / {details.get('center')}"
                if details.get("center")
                else "NASA"
            )
        })

    return {
        "source": "NASA",
        "query": q,
        "media_type": media_type,
        "page": page,
        "total_results": collection.get(
            "metadata", {}
        ).get("total_hits", 0),
        "results": results
    }

async def resolve_nasa_asset(asset_url: str):
    """
    Resolve a NASA asset manifest into actual media file URLs.
    """

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(asset_url)
            response.raise_for_status()
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="NASA asset request timed out."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)
        raise HTTPException(
            status_code=502,
            detail=f"NASA asset API returned status {error.response.status_code}."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to NASA asset API."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="NASA returned an invalid asset manifest."
        )

    # NASA returns files inside collection.items.
    collection = data.get("collection", {})
    items = collection.get("items", [])

    if not isinstance(items, list):
        raise HTTPException(
            status_code=502,
            detail="NASA returned an invalid asset list."
        )

    media_files = []

    for item in items:
        if not isinstance(item, dict):
            continue

        file_url = item.get("href")

        if not isinstance(file_url, str):
            continue

        # Ignore metadata and caption files.
        if file_url.lower().endswith(
            (".json", ".srt", ".vtt")
        ):
            continue

        # Convert NASA HTTP URLs to HTTPS.
        file_url = file_url.replace(
            "http://images-assets.nasa.gov/",
            "https://images-assets.nasa.gov/",
            1
        )

        media_files.append(file_url)

    if not media_files:
        raise HTTPException(
            status_code=404,
            detail="No media files found in NASA asset."
        )

    # NASA media paths identify the media category.
    image_files = [
        url for url in media_files
        if "/image/" in url.lower()
    ]

    video_files = [
        url for url in media_files
        if "/video/" in url.lower()
    ]

    return {
        "media_files": media_files,
        "image_files": image_files,
        "video_files": video_files
    }

@router.get("/nasa/resolve")
async def nasa_resolve_asset(
    asset_url: str = Query(..., min_length=10)
):
    """
    Resolve a NASA asset URL into downloadable media files.
    """

    # Only allow NASA asset manifest URLs.
    if not asset_url.startswith(
        "https://images-api.nasa.gov/asset/"
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid NASA asset URL."
        )

    resolved_files = await resolve_nasa_asset(asset_url)

    return {
        "source": "NASA",
        "asset_url": asset_url,
        **resolved_files
    }

# Internet Archive API.
INTERNET_ARCHIVE_SEARCH_URL = (
    "https://archive.org/advancedsearch.php"
)

@router.get("/internet-archive/search")
async def search_internet_archive(
    q: str = Query(..., min_length=2, max_length=200),
    media_type: str = Query(
        "image",
        pattern="^(image|video)$"
    ),
    page: int = Query(1, ge=1, le=100),
    page_size: int = Query(20, ge=1, le=50)
):
    """
    Search images or videos from Internet Archive.
    """

    # Internet Archive uses different media type names.
    archive_media_type = (
        "image" if media_type == "image" else "movies"
    )

    # Build the archive search query.
    search_query = (
        f"({q}) AND mediatype:{archive_media_type}"
    )

    # Request only the metadata fields we need.
    params = [
        ("q", search_query),
        ("fl[]", "identifier"),
        ("fl[]", "title"),
        ("fl[]", "creator"),
        ("fl[]", "description"),
        ("fl[]", "date"),
        ("fl[]", "mediatype"),
        ("fl[]", "licenseurl"),
        ("fl[]", "rights"),
        ("fl[]", "downloads"),
        ("rows", page_size),
        ("page", page),
        ("output", "json")
    ]

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:

            response = await client.get(
                INTERNET_ARCHIVE_SEARCH_URL,
                params=params,
                headers={
                    "User-Agent": "JustAThoughtStudio/1.0"
                }
            )

            response.raise_for_status()
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Internet Archive request timed out."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)
        raise HTTPException(
            status_code=502,
            detail=(
                "Internet Archive API returned status "
                f"{error.response.status_code}."
            )
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Internet Archive."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Internet Archive returned an invalid response."
        )

    # Internet Archive can return an API error inside JSON.
    if data.get("error"):
        raise HTTPException(
            status_code=502,
            detail="Internet Archive search failed."
        )

    archive_response = data.get("response", {})
    documents = archive_response.get("docs", [])

    results = []

    for item in documents:

        identifier = item.get("identifier")

        if not identifier:
            continue

        # Internet Archive provides a thumbnail endpoint.
        preview_url = (
            f"https://archive.org/services/img/{identifier}"
        )

        # Build a link to the original archive item.
        source_url = (
            f"https://archive.org/details/{identifier}"
        )

        results.append({
            "id": identifier,
            "title": item.get("title") or "Untitled archive item",
            "description": item.get("description"),

            "media_type": media_type,
            "source_type": "internet",
            "source_name": "Internet Archive",

            "preview_url": preview_url,

            # The original downloadable file will be resolved
            # from the item's metadata during the import step.
            "media_url": None,

            "metadata_url": (
                f"https://archive.org/metadata/{identifier}"
            ),

            "source_url": source_url,

            "creator_name": item.get("creator"),

            "license_name": None,
            "license_url": item.get("licenseurl"),

            "attribution_text": item.get("rights"),

            "date_created": item.get("date"),
            "downloads": item.get("downloads")
        })

    return {
        "source": "Internet Archive",
        "query": q,
        "media_type": media_type,
        "page": page,
        "total_results": archive_response.get("numFound", 0),
        "results": results
    }


async def resolve_internet_archive_asset(metadata_url: str):
    """
    Resolve an Internet Archive metadata URL
    into actual downloadable media file URLs.
    """

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:

            response = await client.get(
                metadata_url,
                headers={
                    "User-Agent": "JustAThoughtStudio/1.0"
                }
            )

            response.raise_for_status()
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Internet Archive metadata request timed out."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)
        raise HTTPException(
            status_code=502,
            detail=(
                "Internet Archive returned status "
                f"{error.response.status_code}."
            )
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Internet Archive."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Internet Archive returned invalid metadata."
        )

    # Extract the item's files.
    files = data.get("files", [])

    if not isinstance(files, list):
        raise HTTPException(
            status_code=502,
            detail="Internet Archive returned an invalid file list."
        )

    media_files = []

    for item in files:

        if not isinstance(item, dict):
            continue

        filename = item.get("name")
        file_format = item.get("format", "")
        mime_type = item.get("mime", "")

        if not filename:
            continue

        # Ignore metadata and auxiliary files.
        if filename.lower().endswith(
            (".xml", ".json", ".srt", ".vtt", ".torrent")
        ):
            continue

        # Identify supported image and video files.
        is_image = (
            mime_type.startswith("image/")
            or filename.lower().endswith(
                (".jpg", ".jpeg", ".png", ".gif", ".webp")
            )
        )

        is_video = (
            mime_type.startswith("video/")
            or filename.lower().endswith(
                (".mp4", ".mov", ".webm", ".avi")
            )
        )

        if not is_image and not is_video:
            continue

        # Build the downloadable file URL.
        download_url = (
            f"https://archive.org/download/"
            f"{data.get('metadata', {}).get('identifier')}/"
            f"{filename}"
        )

        media_files.append({
            "filename": filename,
            "format": file_format,
            "mime_type": mime_type,
            # Keep file size consistent with our other providers.
            "file_size": (
                int(item["size"])
                if str(item.get("size", "")).isdigit()
                else None
            ),
            "media_type": "image" if is_image else "video",
            "download_url": download_url
        })

    if not media_files:
        raise HTTPException(
            status_code=404,
            detail="No supported media files found in this archive item."
        )

    return {
        "identifier": data.get(
            "metadata", {}
        ).get("identifier"),
        "media_files": media_files,
        "image_files": [
            item for item in media_files
            if item["media_type"] == "image"
        ],
        "video_files": [
            item for item in media_files
            if item["media_type"] == "video"
        ]
    }


@router.get("/internet-archive/resolve")
async def internet_archive_resolve_asset(
    metadata_url: str = Query(..., min_length=10)
):
    """
    Resolve an Internet Archive metadata URL
    into downloadable media files.
    """

    # Only allow Internet Archive metadata URLs.
    if not metadata_url.startswith(
        "https://archive.org/metadata/"
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid Internet Archive metadata URL."
        )

    resolved_files = await resolve_internet_archive_asset(
        metadata_url
    )

    return {
        "source": "Internet Archive",
        "metadata_url": metadata_url,
        **resolved_files
    }


# Pixabay API endpoints.
PIXABAY_IMAGE_API = "https://pixabay.com/api/"
PIXABAY_VIDEO_API = "https://pixabay.com/api/videos/"

# Pixabay requires search results to be cached for 24 hours.
PIXABAY_CACHE_DURATION = 24 * 60 * 60

# Temporary in-memory cache.
pixabay_cache = {}


@router.get("/pixabay/search")
async def search_pixabay(
    q: str = Query(..., min_length=2, max_length=100),
    media_type: str = Query(
        "image",
        pattern="^(image|video)$"
    ),
    page: int = Query(1, ge=1, le=100),
    page_size: int = Query(20, ge=3, le=20)
):
    """
    Search images or videos using Pixabay.
    """

    # The API key must be configured before searching.
    if not PIXABAY_API_KEY:
        raise HTTPException(
            status_code=503,
            detail=(
                "Pixabay API key is not configured. "
                "Add it to the backend .env file."
            )
        )

    # Select the correct Pixabay endpoint.
    api_url = (
        PIXABAY_IMAGE_API
        if media_type == "image"
        else PIXABAY_VIDEO_API
    )

    # Build a unique cache key for this search.
    cache_key = (
        q.strip().lower(),
        media_type,
        page,
        page_size
    )

    current_time = time.time()

    # Return cached results if they are still valid.
    cached_item = pixabay_cache.get(cache_key)

    if cached_item:
        cached_time, cached_data = cached_item

        if current_time - cached_time < PIXABAY_CACHE_DURATION:
            return cached_data

    # Pixabay API request parameters.
    params = {
        "key": PIXABAY_API_KEY,
        "q": q,
        "page": page,
        "per_page": page_size,
        "safesearch": "true",
        "lang": "en"
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:

            response = await client.get(
                api_url,
                params=params
            )

            response.raise_for_status()
            data = response.json()

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Pixabay request timed out. Please try again."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)

        if error.response.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail=(
                    "Pixabay API rate limit reached. "
                    "Please wait before searching again."
                )
            )

        raise HTTPException(
            status_code=502,
            detail=(
                "Pixabay API returned status "
                f"{error.response.status_code}."
            )
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Pixabay."
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Pixabay returned an invalid response."
        )

    results = []

    for item in data.get("hits", []):

        if media_type == "image":

            preview_url = item.get("previewURL")

            media_url = (
                item.get("largeImageURL")
                or item.get("webformatURL")
            )

            width = item.get("imageWidth")
            height = item.get("imageHeight")

            file_size = item.get("imageSize")

        else:

            # Select a video resolution.
            videos = item.get("videos", {})

            selected_video = (
                videos.get("medium")
                or videos.get("small")
                or videos.get("tiny")
                or videos.get("large")
                or {}
            )

            preview_url = selected_video.get("thumbnail")
            media_url = selected_video.get("url")

            width = selected_video.get("width")
            height = selected_video.get("height")

            file_size = selected_video.get("size")

        results.append({
            "id": str(item.get("id")),
            "title": item.get("tags") or "Pixabay media",
            "media_type": media_type,
            "source_type": "internet",
            "source_name": "Pixabay",

            "preview_url": preview_url,
            "media_url": media_url,

            "source_url": item.get("pageURL"),

            "creator_name": item.get("user"),

            "license_name": "Pixabay Content License",
            "license_url": (
                "https://pixabay.com/service/license-summary/"
            ),

            "attribution_text": (
                f"Image/video by {item.get('user') or 'Unknown creator'} "
                "from Pixabay"
            ),

            "width": width,
            "height": height,
            "file_size": file_size,

            "tags": item.get("tags"),
            "views": item.get("views"),
            "downloads": item.get("downloads"),
            "likes": item.get("likes"),

            "duration": item.get("duration")
            if media_type == "video"
            else None
        })

    response_data = {
        "source": "Pixabay",
        "query": q,
        "media_type": media_type,
        "page": page,
        "total_results": data.get("total", 0),
        "results": results
    }

    # Store successful search results for 24 hours.
    pixabay_cache[cache_key] = (
        current_time,
        response_data
    )

    return response_data


# --------------------------------------------------
# UNIFIED INTERNET MEDIA SEARCH
# --------------------------------------------------


@router.get("/search")
async def search_all_internet_media(
    q: str = Query(..., min_length=2, max_length=200),

    source: str = Query(
        "all",
        pattern="^(all|openverse|wikimedia|nasa|internet_archive|pixabay)$"
    ),

    media_type: str = Query(
        "image",
        pattern="^(image|video)$"
    ),

    page: int = Query(1, ge=1, le=100),

    page_size: int = Query(20, ge=3, le=20)
):
    """
    Search selected internet media providers,
    merge their results fairly, remove duplicates,
    and paginate the combined results.
    """

    # Map frontend source names to provider functions.
    providers = {
        "openverse": search_openverse,
        "wikimedia": search_wikimedia,
        "nasa": search_nasa,
        "internet_archive": search_internet_archive,
        "pixabay": search_pixabay
    }

    # Select the providers required for this search.
    if source == "all":
        selected_providers = list(providers.items())

        # Openverse supports images only.
        if media_type == "video":
            selected_providers = [
                item for item in selected_providers
                if item[0] != "openverse"
            ]

    else:
        selected_providers = [
            (source, providers[source])
        ]

        if source == "openverse" and media_type == "video":
            raise HTTPException(
                status_code=400,
                detail="Openverse currently supports image searches only."
            )

    # Fetch up to 20 results from each provider.
    # We always request their first page because global pagination
    # happens after all provider results have been merged.
    # Maximum number of results fetched from each provider per search.
    PROVIDER_FETCH_LIMIT = 20

    provider_page = 1
    provider_page_size = PROVIDER_FETCH_LIMIT

    search_tasks = []

    for provider_name, provider_function in selected_providers:

        if provider_name in ("nasa", "internet_archive", "pixabay"):
            task = provider_function(
                q=q,
                media_type=media_type,
                page=provider_page,
                page_size=provider_page_size
            )
        else:
            task = provider_function(
                q=q,
                page=provider_page,
                page_size=provider_page_size
            )

        search_tasks.append(task)

    # Run provider searches concurrently.
    responses = await asyncio.gather(
        *search_tasks,
        return_exceptions=True
    )

    # Store each provider's results separately.
    provider_result_batches = []

    provider_errors = []
    successful_sources = []
    provider_status = []

    # Track duplicate URLs across all providers.
    seen_media_keys = set()

    # This is the sum of provider-reported totals.
    # It may include duplicates across providers.
    provider_reported_total = 0

    # Process provider responses.
    for (provider_name, _), response in zip(
        selected_providers,
        responses
    ):

        provider_results = []

        # Handle individual provider failures.
        if isinstance(response, Exception):

            if isinstance(response, HTTPException):
                error_message = response.detail
                error_status = response.status_code
            else:
                error_message = "Unexpected provider error."
                error_status = 502

            provider_errors.append({
                "provider": provider_name,
                "status_code": error_status,
                "message": error_message
            })

            provider_status.append({
                "provider": provider_name,
                "status": "failed"
            })

            continue

        successful_sources.append(response.get("source"))

        # Get the provider's reported total.
        provider_total = response.get("total_results")

        # Keep the sum separate from our unique result count.
        if isinstance(provider_total, (int, float)):
            provider_reported_total += provider_total

        # Extract this provider's results.
        provider_items = response.get("results", [])

        # Normalize and deduplicate this provider's results.
        for item in provider_items:

            # Keep only the requested media type.
            if item.get("media_type") != media_type:
                continue

            # Common fields shared by all providers.
            common_fields = {
                "id": None,
                "title": "Untitled media",
                "description": None,
                "media_type": media_type,
                "source_type": "internet",
                "source_name": response.get("source"),
                "file_size": None,
                "preview_url": None,
                "media_url": None,
                "source_url": None,
                "creator_name": None,
                "license_name": None,
                "license_url": None,
                "attribution_text": None
            }

            # Preserve provider-specific fields too.
            normalized_item = {
                **common_fields,
                **item
            }

            # Use source URL or media URL for duplicate detection.
            media_key = (
                normalized_item.get("source_url")
                or normalized_item.get("media_url")
            )

            # Fall back to provider name and ID if necessary.
            if not media_key and normalized_item.get("id"):
                media_key = (
                    f"{provider_name}:{normalized_item['id']}"
                )

            # Skip duplicates.
            if media_key and media_key in seen_media_keys:
                continue

            if media_key:
                seen_media_keys.add(media_key)

            provider_results.append(normalized_item)

        # Keep this provider's results as a separate batch.
        provider_result_batches.append(provider_results)

        provider_status.append({
            "provider": provider_name,
            "status": "success",

            # None means the provider does not report a global result count.
            "total_results": provider_total,

            # Number of unique results fetched from this provider.
            "returned_results": len(provider_results),

            # Whether the provider supplied a global result count.
            "total_count_available": isinstance(
                provider_total, (int, float)
            )
        })

    # If every provider failed, return an error.
    if not successful_sources:
        raise HTTPException(
            status_code=502,
            detail={
                "message": "All selected media providers failed.",
                "provider_errors": provider_errors
            }
        )

    # Merge provider batches in round-robin order.
    # This prevents one provider from occupying all early results.
    combined_results = []

    max_batch_length = max(
        (len(batch) for batch in provider_result_batches),
        default=0
    )

    for index in range(max_batch_length):

        for provider_results in provider_result_batches:

            if index < len(provider_results):
                combined_results.append(provider_results[index])

    # Count the unique results actually fetched and merged.
    total_matching_results = len(combined_results)

    # Calculate pagination from the merged unique results.
    total_pages = max(
        1,
        (total_matching_results + page_size - 1) // page_size
    )

    # Calculate the requested page's slice.
    start_index = (page - 1) * page_size
    end_index = start_index + page_size

    paginated_results = combined_results[
        start_index:end_index
    ]

    return {
        "source": source,
        "query": q,
        "media_type": media_type,

        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
 
        "returned_results": len(paginated_results),

        # Unique results fetched and merged in this search.
        "total_results": total_matching_results,

        # Sum of provider-reported totals; may include duplicates.
        "provider_reported_total": provider_reported_total,

        # Indicates that total_results is a fetched count, not a global count.
        "result_count_type": "fetched_unique_results",

        # Indicates whether every successful provider reported a global count.
        "all_provider_totals_available": all(
            isinstance(
                status.get("total_results"), (int, float)
            )
            for status in provider_status
            if status.get("status") == "success"
        ),

        "successful_sources": successful_sources,
        "provider_status": provider_status,
        "provider_errors": provider_errors,

        "results": paginated_results
    }


def validate_file_signature(file_path: Path, extension: str):
    """
    Verify that the downloaded file contains the expected file format.

    File signatures (magic bytes) help identify the real file type,
    independently of its filename and HTTP MIME type.
    """

    # Read the first 16 bytes of the downloaded file.
    with open(file_path, "rb") as file:
        file_header = file.read(16)

    # Define signatures for supported file formats.
    signatures = {
        ".jpg": [
            (b"\xff\xd8\xff", 0)
        ],
        ".jpeg": [
            (b"\xff\xd8\xff", 0)
        ],
        ".png": [
            (b"\x89PNG\r\n\x1a\n", 0)
        ],
        ".gif": [
            (b"GIF87a", 0),
            (b"GIF89a", 0)
        ],
        ".webp": [
            (b"RIFF", 0)
        ],
        ".mp4": [
            (b"ftyp", 4)
        ],
        ".mov": [
            (b"ftyp", 4)
        ],
        ".webm": [
            (b"\x1a\x45\xdf\xa3", 0)
        ]
    }

    # Get signatures for the supplied extension.
    expected_signatures = signatures.get(extension.lower())

    if not expected_signatures:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file signature."
        )

    # Check whether at least one expected signature matches.
    signature_matches = any(
        file_header[offset:offset + len(signature)] == signature
        for signature, offset in expected_signatures
    )

    if not signature_matches:
        raise HTTPException(
            status_code=400,
            detail="Downloaded file content does not match its file extension."
        )

    return True


async def download_media_file(media_url: str, destination_path: Path):
    """
    Download an internet media file safely.

    Supports redirects while validating every redirect destination.
    Downloads in chunks to avoid loading the complete file into memory.
    """

    max_file_size = 100 * 1024 * 1024  # 100 MB
    allowed_redirects = 5

    response = None

    try:
        current_url = media_url

        async with httpx.AsyncClient(
            timeout=60.0,
            follow_redirects=False,
            headers={
                "User-Agent": "JustAThoughtStudio/1.0"
            }
        ) as client:

            # Follow redirects manually so each destination is validated.
            for redirect_count in range(allowed_redirects + 1):
                parsed_url = urlparse(current_url)

                # Check whether this download host is in its cooldown period.
                download_host = (parsed_url.hostname or "").lower()
                cooldown_until = download_cooldowns.get(download_host)

                if cooldown_until is not None:
                    remaining_seconds = max(
                        0,
                        int(cooldown_until - time.monotonic() + 0.999)
                    )

                    if remaining_seconds > 0:
                        raise HTTPException(
                            status_code=429,
                            detail=(
                                f"Download temporarily paused for {download_host}. "
                                f"Please wait {remaining_seconds} seconds before retrying."
                            ),
                            headers={
                                "Retry-After": str(remaining_seconds)
                            }
                        )

                    download_cooldowns.pop(download_host, None)

                print(
                    "MEDIA DOWNLOAD URL:",
                    parsed_url.scheme,
                    parsed_url.hostname
                )

                # Validate every URL before making an HTTP request.
                await validate_media_url(current_url)

                response = await client.send(
                    client.build_request("GET", current_url),
                    stream=True
                )

                # Handle HTTP redirects manually.
                if response.status_code in (301, 302, 303, 307, 308):

                    redirect_url = response.headers.get("location")

                    await response.aclose()
                    response = None

                    if not redirect_url:
                        raise HTTPException(
                            status_code=502,
                            detail="Download server returned an invalid redirect."
                        )

                    if redirect_count >= allowed_redirects:
                        raise HTTPException(
                            status_code=502,
                            detail="Too many download redirects."
                        )

                    current_url = urljoin(current_url, redirect_url)

                    # The next loop iteration validates this URL.
                    continue

                # Raise an error for unsuccessful HTTP responses.
                response.raise_for_status()

                content_type = response.headers.get(
                    "content-type", ""
                ).split(";")[0].lower()

                file_size = 0

                with open(destination_path, "xb") as destination:

                    async for chunk in response.aiter_bytes(1024 * 1024):

                        if not chunk:
                            continue

                        file_size += len(chunk)

                        if file_size > max_file_size:
                            raise HTTPException(
                                status_code=413,
                                detail="Media file exceeds the 100 MB limit."
                            )

                        destination.write(chunk)

                if file_size == 0:
                    raise HTTPException(
                        status_code=400,
                        detail="Downloaded media file is empty."
                    )

                return file_size, content_type

            raise HTTPException(
                status_code=502,
                detail="Unable to complete the media download."
            )

    except HTTPException:
        if destination_path.exists():
            destination_path.unlink()
        raise

    except httpx.TimeoutException:
        if destination_path.exists():
            destination_path.unlink()

        raise HTTPException(
            status_code=504,
            detail="Media download timed out."
        )

    except httpx.HTTPStatusError as error:
        failed_url = str(error.request.url)
        failed_host = urlparse(failed_url).hostname

        print("DOWNLOAD HTTP ERROR")
        print("STATUS CODE:", error.response.status_code)
        print("FAILED HOST:", failed_host)
        print("FAILED URL:", failed_url)

        if error.response.status_code == 403:
            print("403 DOWNLOAD URL:", urlparse(
                str(error.request.url)
            ).hostname)

            print("403 RESPONSE HEADERS:", dict(
                error.response.headers
            ))

            try:
                error_body = await error.response.aread()

                print(
                    "403 RESPONSE BODY:",
                    error_body[:500].decode(
                        "utf-8",
                        errors="replace"
                    )
                )
            except Exception:
                print("Could not read 403 response body.")

        if destination_path.exists():
            destination_path.unlink()
        if error.response.status_code == 429:
            print("RATE LIMIT HEADERS:", dict(error.response.headers))

            # Read the streaming response before accessing its body.
            try:
                error_body = await error.response.aread()
                print("RATE LIMIT BODY:", error_body[:500].decode(
                    "utf-8",
                    errors="replace"
                ))
            except Exception:
                print("Could not read rate-limit response body.")

        status_code = error.response.status_code

        # Respect the download server's rate limit.
        if status_code == 429:
            retry_after = error.response.headers.get("Retry-After")

            try:
                retry_seconds = int(retry_after or 0)
            except (TypeError, ValueError):
                retry_seconds = 0

            if retry_seconds > 0 and failed_host:
                download_cooldowns[failed_host.lower()] = (
                    time.monotonic() + retry_seconds
                )

            detail = (
                f"{failed_host} is temporarily rate-limiting downloads. "
                "Please try again later or select another media source."
            )

            if retry_after:
                detail += f" Retry-After: {retry_after}"

            raise HTTPException(
                status_code=429,
                detail=detail,
                headers={
                    "Retry-After": retry_after
                } if retry_after else None
            )

        raise HTTPException(
            status_code=502,
            detail=f"Download server returned HTTP status {status_code}."
        )

    except httpx.RequestError:
        if destination_path.exists():
            destination_path.unlink()

        raise HTTPException(
            status_code=502,
            detail="Network error while downloading media."
        )

    except Exception:
        if destination_path.exists():
            destination_path.unlink()

        raise

    finally:
        if response is not None:
            await response.aclose()

@router.post("/import")
async def import_internet_media(
    request: InternetMediaImportRequest
):
    """
    Download internet media and save it in the existing Media Library.
    """

    # 1. Validate the requested media type.
    media_type = request.media_type.lower().strip()

    if media_type not in ("image", "video"):
        raise HTTPException(
            status_code=400,
            detail="Media type must be image or video."
        )

    # 2. Validate the provider name.
    allowed_sources = {
        "Openverse",
        "Wikimedia Commons",
        "NASA",
        "Internet Archive",
        "Pixabay"
    }

    if request.source_name not in allowed_sources:
        raise HTTPException(
            status_code=400,
            detail="Unsupported media source."
        )

    # 3. Resolve the actual downloadable media URL.
    download_url = request.media_url
    original_filename = None

    if request.source_name == "NASA":

        if not request.asset_url:
            raise HTTPException(
                status_code=400,
                detail="NASA asset URL is required."
            )

        parsed_asset_url = urlparse(request.asset_url)

        if (
            parsed_asset_url.scheme != "https"
            or parsed_asset_url.hostname != "images-api.nasa.gov"
            or not parsed_asset_url.path.startswith("/asset/")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid NASA asset URL."
            )

        resolved = await resolve_nasa_asset(request.asset_url)

        available_files = (
            resolved["image_files"]
            if media_type == "image"
            else resolved["video_files"]
        )

        if not available_files:
            raise HTTPException(
                status_code=404,
                detail=f"No NASA {media_type} file found."
            )

        # Prefer the original NASA image when available.
        if media_type == "image":
            download_url = next(
                (
                    url for url in available_files
                    if "~orig." in url.lower()
                ),
                available_files[0]
            )
        else:
            download_url = available_files[0]

    elif request.source_name == "Internet Archive":

        if not request.metadata_url:
            raise HTTPException(
                status_code=400,
                detail="Internet Archive metadata URL is required."
            )

        parsed_metadata_url = urlparse(request.metadata_url)

        if (
            parsed_metadata_url.scheme != "https"
            or parsed_metadata_url.hostname != "archive.org"
            or not parsed_metadata_url.path.startswith("/metadata/")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid Internet Archive metadata URL."
            )

        resolved = await resolve_internet_archive_asset(
            request.metadata_url
        )

        available_files = (
            resolved["image_files"]
            if media_type == "image"
            else resolved["video_files"]
        )

        if not available_files:
            raise HTTPException(
                status_code=404,
                detail=f"No Internet Archive {media_type} file found."
            )

        # Prefer an original file rather than a thumbnail.
        selected_file = next(
            (
                file for file in available_files
                if "_thumb" not in file["filename"].lower()
                and not file["filename"].lower().startswith("__ia_thumb")
            ),
            available_files[0]
        )

        download_url = selected_file["download_url"]
        original_filename = selected_file["filename"]

    # Other providers should already provide a direct media URL.
    if not download_url:
        raise HTTPException(
            status_code=400,
            detail="No downloadable media URL was provided."
        )
    # Use a stable provider reference to identify duplicate imports.
    media_source_url = (
        request.source_url
        or request.metadata_url
        or request.asset_url
        or request.media_url
        or download_url
    )

    # 4. Validate the downloadable URL before using it.
    await validate_media_url(download_url)

    parsed_download_url = urlparse(download_url)

    if parsed_download_url.scheme != "https":
        raise HTTPException(
            status_code=400,
            detail="Only HTTPS media URLs are supported."
        )

    # 5. Determine the file extension.
    if not original_filename:
        original_filename = Path(
            parsed_download_url.path
        ).name

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported media file extension: {extension}"
        )

    # ALLOWED_FILES maps each extension to its media type and MIME types.
    allowed_media_type, allowed_mime_types = ALLOWED_FILES[extension]

    if allowed_media_type != media_type:
        raise HTTPException(
            status_code=400,
            detail="The selected file does not match the requested media type."
        )

    # 6. Generate a safe local filename.
    stored_filename = f"{uuid.uuid4().hex}{extension}"

    destination_directory = (
        IMAGE_DIR if media_type == "image" else VIDEO_DIR
    )

    destination_path = destination_directory / stored_filename

    # 7. Check brand/category IDs before downloading.
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Check whether this internet media item was already imported.
        cursor.execute(
            """
            SELECT id, title
            FROM media
            WHERE source_url = ?
            AND source_type = 'internet'
            LIMIT 1
            """,
            (media_source_url,)
        )

        existing_media = cursor.fetchone()

        if existing_media:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "This media item has already been imported.",
                    "media_id": existing_media[0],
                    "title": existing_media[1]
                }
            )

        if request.brand_id is not None:
            cursor.execute(
                "SELECT id FROM brand_profiles WHERE id = ?",
                (request.brand_id,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Selected brand was not found."
                )

        if request.category_id is not None:
            cursor.execute(
                "SELECT id FROM content_categories WHERE id = ?",
                (request.category_id,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Selected category was not found."
                )

    finally:
        connection.close()

    # 8. Download the media file.
    file_size, content_type = await download_media_file(
        download_url,
        destination_path
    )

    # 9. Verify the downloaded MIME type.
    if (
        content_type not in allowed_mime_types
        and content_type != "application/octet-stream"
    ):
        if destination_path.exists():
            destination_path.unlink()

        raise HTTPException(
            status_code=400,
            detail=f"Downloaded file has an unsupported MIME type: {content_type}"
        )
    
    # 9.1 Verify the actual file content using its signature.
    try:
        validate_file_signature(
            destination_path,
            extension
        )

    except HTTPException:
        if destination_path.exists():
            destination_path.unlink()

        raise

    # 10. Save the media metadata in SQLite.
    connection = get_connection()

    try:
        cursor = connection.cursor()

        media_id = insert_media_record(
            cursor,
            title=request.title.strip(),
            description=request.description,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=str(destination_path.relative_to(BASE_DIR)),
            media_type=media_type,
            mime_type=content_type,
            file_size=file_size,
            source_type="internet",
            source_url=media_source_url,
            creator_name=request.creator_name,
            license_name=request.license_name,
            license_url=request.license_url,
            attribution_text=request.attribution_text,
            brand_id=request.brand_id,
            category_id=request.category_id
        )

        connection.commit()

    except Exception:
        connection.rollback()

        if destination_path.exists():
            destination_path.unlink()

        raise

    finally:
        connection.close()

    # 11. Return the imported media details.
    return {
        "message": "Internet media imported successfully.",
        "media": {
            "id": media_id,
            "title": request.title,
            "media_type": media_type,
            "source_name": request.source_name,
            "stored_filename": stored_filename,
            "file_size": file_size,
            "mime_type": content_type,
            "source_url": media_source_url
        }
    }

async def validate_media_url(media_url: str):
    """
    Validate an external HTTPS URL before downloading media.

    Rejects local, private and non-public network addresses.
    """

    parsed_url = urlparse(media_url)

    # Only HTTPS URLs are accepted.
    if parsed_url.scheme != "https":
        raise HTTPException(
            status_code=400,
            detail="Only HTTPS media URLs are allowed."
        )

    # A valid hostname is required.
    hostname = parsed_url.hostname

    if not hostname:
        raise HTTPException(
            status_code=400,
            detail="Invalid media URL."
        )

    # Only the standard HTTPS port is accepted.
    if parsed_url.port not in (None, 443):
        raise HTTPException(
            status_code=400,
            detail="Invalid media URL port."
        )

    # Resolve hostname to IP addresses.
    try:
        addresses = await asyncio.get_running_loop().getaddrinfo(
            hostname,
            443,
            type=socket.SOCK_STREAM
        )

    except socket.gaierror:
        raise HTTPException(
            status_code=400,
            detail="Unable to resolve media hostname."
        )

    # Reject private, local or otherwise non-public IP addresses.
    for address in addresses:

        ip_address = ipaddress.ip_address(address[4][0])

        if not ip_address.is_global:
            raise HTTPException(
                status_code=400,
                detail="Media URL points to a non-public address."
            )

    return True