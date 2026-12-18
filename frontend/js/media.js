
// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

const API_BASE_URL = "";


// --------------------------------------------------
// HTML ELEMENT REFERENCES
// --------------------------------------------------

const mediaBrand = document.getElementById("mediaBrand");

const mediaCategory = document.getElementById("mediaCategory");
const filterMediaType = document.getElementById("filterMediaType");
const filterSourceType = document.getElementById("filterSourceType");
const filterBrand = document.getElementById("filterBrand");
const searchMedia = document.getElementById("searchMedia");
const mediaCount = document.getElementById("mediaCount");
const clearMediaFilters = document.getElementById("clearMediaFilters");


// --------------------------------------------------
// PREVIEW SELECTED MEDIA BEFORE UPLOAD
// --------------------------------------------------

const mediaFile = document.getElementById("mediaFile");
const uploadPreview = document.getElementById("uploadPreview");

let previewObjectUrl = null;

mediaFile.addEventListener("change", function () {

    const file = mediaFile.files[0];

    // Clear the previous preview.
    uploadPreview.innerHTML = "";

    if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl);
        previewObjectUrl = null;
    }

    if (!file) {
        return;
    }

    const allowedTypes = [
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/gif",
        "video/mp4",
        "video/quicktime",
        "video/webm"
    ];

    if (!allowedTypes.includes(file.type)) {
        uploadPreview.innerHTML = `
            <p class="text-danger small">
                Unsupported file type.
            </p>
        `;
        mediaFile.value = "";
        return;
    }

    // Backend upload limit is 100 MB.
    const maxSize = 100 * 1024 * 1024;

    if (file.size > maxSize) {
        uploadPreview.innerHTML = `
            <p class="text-danger small">
                File size must not exceed 100 MB.
            </p>
        `;
        mediaFile.value = "";
        return;
    }

    previewObjectUrl = URL.createObjectURL(file);

    const fileSize = (file.size / (1024 * 1024)).toFixed(2);

    const previewElement = file.type.startsWith("image/")
        ? `
            <img
                src="${previewObjectUrl}"
                class="upload-preview-media"
                alt="Selected media preview"
            >
        `
        : `
            <video
                src="${previewObjectUrl}"
                class="upload-preview-media"
                controls
            ></video>
        `;

    uploadPreview.innerHTML = `
        <div class="upload-preview-container">
            ${previewElement}

            <div class="upload-preview-info">
                <strong>${escapeHTML(file.name)}</strong>
                <div>Size: ${fileSize} MB</div>
            </div>
        </div>
    `;
});



// --------------------------------------------------
// API HELPER
// --------------------------------------------------

async function requestAPI(endpoint, options = {}) {

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,

        headers: {
            "Content-Type": "application/json",
            ...options.headers
        }
    });

    const data = await response.json().catch(() => null);


    if (!response.ok) {

        const detail = data?.detail;

        // FastAPI errors can be either plain text or an object.
        const errorMessage =
            typeof detail === "string"
                ? detail
                : detail?.message || JSON.stringify(detail) ||
                `Request failed with status ${response.status}`;

        throw new Error(errorMessage);
    }

    return data;

}


// --------------------------------------------------
// ESCAPE HTML
// --------------------------------------------------

function escapeHTML(value) {

    const element = document.createElement("div");

    element.textContent = value ?? "";

    return element.innerHTML;

}


// --------------------------------------------------
// LOAD BRANDS
// --------------------------------------------------


async function loadBrands() {

    mediaBrand.innerHTML = `
        <option value="">Loading brands...</option>
    `;

    filterBrand.innerHTML = `
        <option value="">Loading brands...</option>
    `;

    try {

        const brands = await requestAPI("/api/brands");

        // Populate upload brand dropdown.
        mediaBrand.innerHTML = `
            <option value="">No brand selected</option>
        `;

        brands.forEach(brand => {

            mediaBrand.innerHTML += `
                <option value="${brand.id}">
                    ${escapeHTML(brand.brand_name)}
                </option>
            `;

        });

        // Populate filter brand dropdown only once.
        filterBrand.innerHTML = `
            <option value="">All Brands</option>

            ${brands.map(brand => `
                <option value="${brand.id}">
                    ${escapeHTML(brand.brand_name)}
                </option>
            `).join("")}
        `;

        // Populate Internet Media Search brand dropdown.
        internetMediaBrand.innerHTML = `
            <option value="">No brand selected</option>
            ${brands.map(brand => `
                <option value="${brand.id}">
                    ${escapeHTML(brand.brand_name)}
                </option>
            `).join("")}
        `;

    } catch (error) {

        console.error("Unable to load brands:", error);

        mediaBrand.innerHTML = `
            <option value="">Unable to load brands</option>
        `;

        filterBrand.innerHTML = `
            <option value="">Unable to load brands</option>
        `;

        internetMediaBrand.innerHTML = `
            <option value="">Unable to load brands</option>
        `;

    }

}



// --------------------------------------------------
// LOAD CATEGORIES BY BRAND
// --------------------------------------------------

async function loadCategories(brandId) {

    // Reset category dropdown before loading new categories.
    mediaCategory.innerHTML = `
        <option value="">Loading categories...</option>
    `;

    // Disable dropdown while categories are loading.
    mediaCategory.disabled = true;

    try {

        const categories = await requestAPI(
            `/api/categories?brand_id=${encodeURIComponent(brandId)}`
        );

        mediaCategory.innerHTML = `
            <option value="">No category selected</option>
        `;

        categories.forEach(category => {

            mediaCategory.innerHTML += `
                <option value="${category.id}">
                    ${escapeHTML(category.category_name)}
                </option>
            `;

        });

        // Enable dropdown after loading.
        mediaCategory.disabled = false;

    } catch (error) {

        console.error("Unable to load categories:", error);

        mediaCategory.innerHTML = `
            <option value="">Unable to load categories</option>
        `;

    }

}

// --------------------------------------------------
// LOAD INTERNET MEDIA CATEGORIES BY BRAND
// --------------------------------------------------

async function loadInternetMediaCategories(brandId) {

    internetMediaCategory.innerHTML = `
        <option value="">Loading categories...</option>
    `;

    internetMediaCategory.disabled = true;

    try {

        const categories = await requestAPI(
            `/api/categories?brand_id=${encodeURIComponent(brandId)}`
        );

        internetMediaCategory.innerHTML = `
            <option value="">No category selected</option>
        `;

        categories.forEach(category => {

            internetMediaCategory.innerHTML += `
                <option value="${category.id}">
                    ${escapeHTML(category.category_name)}
                </option>
            `;

        });

        internetMediaCategory.disabled = false;

    } catch (error) {

        console.error(
            "Unable to load Internet Media categories:",
            error
        );

        internetMediaCategory.innerHTML = `
            <option value="">Unable to load categories</option>
        `;

    }
}


// --------------------------------------------------
// BRAND CHANGE EVENT
// --------------------------------------------------

mediaBrand.addEventListener("change", function () {

    const brandId = this.value;

    // If no brand is selected, reset category dropdown.
    if (!brandId) {

        mediaCategory.innerHTML = `
            <option value="">Select a brand first</option>
        `;

        mediaCategory.disabled = true;

        return;

    }

    // Load categories belonging to the selected brand.
    loadCategories(brandId);

});

internetMediaBrand.addEventListener("change", () => {

    const brandId = internetMediaBrand.value;

    if (!brandId) {

        internetMediaCategory.innerHTML = `
            <option value="">Select a brand first</option>
        `;

        internetMediaCategory.disabled = true;

        return;
    }

    loadInternetMediaCategories(brandId);

});


// --------------------------------------------------
// UPLOAD MEDIA
// --------------------------------------------------

const mediaUploadForm = document.getElementById("mediaUploadForm");

const uploadMessage = document.getElementById("uploadMessage");


mediaUploadForm.addEventListener("submit", async function (event) {

    // Prevent normal browser form submission.
    event.preventDefault();

    const file = document.getElementById("mediaFile").files[0];

    const title = document.getElementById("mediaTitle").value.trim();

    const brandId = mediaBrand.value;

    const categoryId = mediaCategory.value;

    const description =
        document.getElementById("mediaDescription").value.trim();


    // Prepare multipart form data.
    const formData = new FormData();

    formData.append("file", file);

    formData.append("title", title);

    formData.append("description", description);

    // Send IDs only when the user selected them.
    if (brandId) {
        formData.append("brand_id", brandId);
    }

    if (categoryId) {
        formData.append("category_id", categoryId);
    }


    // Find the submit button.
    const submitButton = mediaUploadForm.querySelector(
        'button[type="submit"]'
    );

    try {

        // Show uploading status.
        submitButton.disabled = true;

        submitButton.innerHTML = `
            <span class="spinner-border spinner-border-sm me-2"></span>
            Uploading...
        `;

        uploadMessage.textContent = "";


        // Send the file to FastAPI.
        const response = await fetch("/api/media/upload", {

            method: "POST",

            body: formData

        });

        const data = await response.json().catch(() => null);


        // Handle API errors.
        if (!response.ok) {

            throw new Error(
                data?.detail || "Unable to upload media."
            );

        }


        // Show success message.
        uploadMessage.textContent = "Media uploaded successfully!";

        uploadMessage.className = "text-success small mt-3";


        // Reset form after successful upload.
        mediaUploadForm.reset();

        uploadPreview.innerHTML = "";

        if (previewObjectUrl) {
            URL.revokeObjectURL(previewObjectUrl);
            previewObjectUrl = null;
        }


        // Reset category dropdown.
        mediaCategory.innerHTML = `
            <option value="">Select a brand first</option>
        `;

        mediaCategory.disabled = true;
        // Refresh the media library without reloading the page.
        await loadMedia();


    } catch (error) {

        console.error("Media upload failed:", error);

        uploadMessage.textContent = error.message;

        uploadMessage.className = "text-danger small mt-3";


    } finally {

        // Restore submit button.
        submitButton.disabled = false;

        submitButton.innerHTML = `
            <i class="bi bi-cloud-arrow-up me-1"></i>
            Upload Media
        `;

    }

});


// --------------------------------------------------
// FORMAT FILE SIZE
// --------------------------------------------------

function formatFileSize(bytes) {

    if (bytes < 1024) {
        return `${bytes} Bytes`;
    }

    if (bytes < 1024 * 1024) {
        return `${(bytes / 1024).toFixed(2)} KB`;
    }

    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}



// --------------------------------------------------
// LOAD AND DISPLAY MEDIA
// --------------------------------------------------

const mediaContainer = document.getElementById("mediaContainer");


// --------------------------------------------------
// LOAD AND FILTER MEDIA
// --------------------------------------------------

async function loadMedia() {
    try {
        const params = new URLSearchParams();

        // Add selected filters to the API query.
        if (filterMediaType.value) {
            params.append("media_type", filterMediaType.value);
        }

        if (filterSourceType.value) {
            params.append("source_type", filterSourceType.value);
        }

        if (filterBrand.value) {
            params.append("brand_id", filterBrand.value);
        }

        const queryString = params.toString();

        const endpoint = queryString
            ? `/api/media?${queryString}`
            : "/api/media";

        const response = await requestAPI(endpoint);

        let mediaItems = response.media;
        // Display the number of matching media items.
        mediaCount.textContent =
            `${mediaItems.length} media item(s) found`;

        // Search titles locally.
        const searchText = searchMedia.value.trim().toLowerCase();

        if (searchText) {
            mediaItems = mediaItems.filter(media =>
                media.title.toLowerCase().includes(searchText)
            );
        }

        if (!mediaItems.length) {
            mediaContainer.innerHTML = `
                <div class="empty-state">
                    <i class="bi bi-search"></i>
                    <h5>No media found</h5>
                    <p>Try changing your filters or search term.</p>
                </div>
            `;
            return;
        }

        mediaContainer.innerHTML = mediaItems.map(media => {

            const filePath = media.storage_path.replace(
                /^uploads[\\/]/,
                ""
            );

            const mediaUrl = `/uploads/${filePath}`;

            const preview = media.media_type === "image"
                ? `
                    <img
                        src="${escapeHTML(mediaUrl)}"
                        alt="${escapeHTML(media.title)}"
                        class="media-preview"
                    >
                `
                : `
                    <video
                        src="${escapeHTML(mediaUrl)}"
                        class="media-preview"
                        controls
                    ></video>
                `;

            return `
                <div class="media-card">
                    <div class="media-card-preview">
                        ${preview}
                    </div>


                    <div class="media-card-body">

                        <h6 class="mb-1 media-title">
                            ${escapeHTML(media.title || "Untitled")}
                        </h6>

                        <p class="text-muted small mb-2">
                            ${escapeHTML(media.media_type.toUpperCase())}
                            ·
                            ${escapeHTML(media.source_type.toUpperCase())}
                        </p>

                        <p class="small mb-2 media-description">
                            ${escapeHTML(media.description || "No description")}
                        </p>

                        <div class="media-details small text-muted">

                            <div class="mb-1 media-filename">
                                <i class="bi bi-file-earmark me-1"></i>
                                ${escapeHTML(media.original_filename || "Unknown filename")}
                            </div>

                            <div class="mb-1">
                                <i class="bi bi-hdd me-1"></i>
                                ${formatFileSize(media.file_size)}
                            </div>

                            <div class="mb-1">
                                <i class="bi bi-calendar me-1"></i>
                                ${escapeHTML(media.created_at)}
                            </div>

                            ${media.source_url ? `
                                <div class="mb-2">
                                    <i class="bi bi-link-45deg me-1"></i>
                                    <a
                                        href="${escapeHTML(media.source_url)}"
                                        target="_blank"
                                        rel="noopener noreferrer"
                                    >
                                        View Source
                                    </a>
                                </div>
                            ` : ""}

                        </div>

                        <div class="d-flex gap-2 flex-wrap">

                            <button
                                type="button"
                                class="btn btn-sm btn-outline-secondary view-media-btn"
                                data-media-id="${media.id}"
                            >
                                <i class="bi bi-eye"></i>
                                View
                            </button>

                            <button
                                type="button"
                                class="btn btn-sm btn-outline-primary edit-media-btn"
                                data-media-id="${media.id}"
                            >
                                <i class="bi bi-pencil"></i>
                                Edit
                            </button>

                            <button
                                type="button"
                                class="btn btn-sm btn-outline-danger delete-media-btn"
                                data-media-id="${media.id}"
                            >
                                <i class="bi bi-trash"></i>
                                Delete
                            </button>

                        </div>

                    </div>

                </div>
            `;
        }).join("");

    } catch (error) {
        console.error("Unable to load media:", error);
        mediaCount.textContent = "Unable to load media";

        mediaContainer.innerHTML = `
            <div class="alert alert-danger">
                Unable to load media. Please try again.
            </div>
        `;
    }
}

// Refresh media whenever a filter changes.
filterMediaType.addEventListener("change", loadMedia);
filterSourceType.addEventListener("change", loadMedia);
filterBrand.addEventListener("change", loadMedia);

// Search locally as the user types.
searchMedia.addEventListener("input", loadMedia);

// --------------------------------------------------
// CLEAR MEDIA FILTERS
// --------------------------------------------------

clearMediaFilters.addEventListener("click", function () {

    filterMediaType.value = "";
    filterSourceType.value = "";
    filterBrand.value = "";
    searchMedia.value = "";

    loadMedia();
});


// --------------------------------------------------
// VIEW MEDIA DETAILS
// --------------------------------------------------

const viewMediaModalElement =
    document.getElementById("viewMediaModal");

const viewMediaModal =
    new bootstrap.Modal(viewMediaModalElement);

const viewMediaContent =
    document.getElementById("viewMediaContent");

mediaContainer.addEventListener("click", async function (event) {

    const viewButton = event.target.closest(".view-media-btn");

    if (!viewButton) {
        return;
    }

    const mediaId = viewButton.dataset.mediaId;

    try {

        viewMediaContent.innerHTML = `
            <p class="text-muted">Loading media details...</p>
        `;

        viewMediaModal.show();

        // Fetch complete media information from the backend.
        const media = await requestAPI(`/api/media/${mediaId}`);

        // Convert stored path into its public URL.
        const filePath = media.storage_path.replace(
            /^uploads[\\/]/,
            ""
        );

        const mediaUrl = `/uploads/${filePath}`;

        // Display the image or video.
        const preview = media.media_type === "image"
            ? `
                <img
                    src="${escapeHTML(mediaUrl)}"
                    class="details-media-preview"
                    alt="${escapeHTML(media.title)}"
                >
            `
            : `
                <video
                    src="${escapeHTML(mediaUrl)}"
                    class="details-media-preview"
                    controls
                ></video>
            `;

        // Only make HTTP/HTTPS source URLs clickable.
        let sourceUrlHTML = "Not available";

        if (media.source_url) {

            try {
                const parsedUrl = new URL(media.source_url);

                if (
                    parsedUrl.protocol === "http:" ||
                    parsedUrl.protocol === "https:"
                ) {
                    sourceUrlHTML = `
                        <a
                            href="${escapeHTML(parsedUrl.href)}"
                            target="_blank"
                            rel="noopener noreferrer"
                        >
                            ${escapeHTML(media.source_url)}
                        </a>
                    `;
                } else {
                    sourceUrlHTML = escapeHTML(media.source_url);
                }

            } catch {
                sourceUrlHTML = escapeHTML(media.source_url);
            }
        }

        viewMediaContent.innerHTML = `
            ${preview}

            <h5 class="mt-4">
                ${escapeHTML(media.title)}
            </h5>

            <p class="text-muted">
                ${escapeHTML(media.description || "No description")}
            </p>

            <hr>

            <div class="row g-3">

                <div class="col-md-6">
                    <strong>Media Type</strong>
                    <p>${escapeHTML(media.media_type)}</p>
                </div>

                <div class="col-md-6">
                    <strong>Source Type</strong>
                    <p>${escapeHTML(media.source_type)}</p>
                </div>

                <div class="col-md-6">
                    <strong>Original Filename</strong>
                    <p>${escapeHTML(media.original_filename)}</p>
                </div>

                <div class="col-md-6">
                    <strong>File Size</strong>
                    <p>${formatFileSize(media.file_size)}</p>
                </div>

                <div class="col-md-6">
                    <strong>MIME Type</strong>
                    <p>${escapeHTML(media.mime_type)}</p>
                </div>

                <div class="col-md-6">
                    <strong>Brand ID</strong>
                    <p>${media.brand_id ?? "Not assigned"}</p>
                </div>

                <div class="col-md-6">
                    <strong>Category ID</strong>
                    <p>${media.category_id ?? "Not assigned"}</p>
                </div>

                <div class="col-md-6">
                    <strong>Creator</strong>
                    <p>${escapeHTML(media.creator_name || "Not available")}</p>
                </div>

                <div class="col-md-6">
                    <strong>License</strong>
                    <p>${escapeHTML(media.license_name || "Not available")}</p>
                </div>

                <div class="col-md-6">
                    <strong>License URL</strong>
                    <p>${escapeHTML(media.license_url || "Not available")}</p>
                </div>

                <div class="col-md-6">
                    <strong>Source URL</strong>
                    <p>${sourceUrlHTML}</p>
                </div>

                <div class="col-12">
                    <strong>Attribution</strong>
                    <p>${escapeHTML(media.attribution_text || "Not available")}</p>
                </div>

                <div class="col-md-6">
                    <strong>Created At</strong>
                    <p>${escapeHTML(media.created_at)}</p>
                </div>

                <div class="col-md-6">
                    <strong>Updated At</strong>
                    <p>${escapeHTML(media.updated_at)}</p>
                </div>

            </div>
        `;

    } catch (error) {

        console.error("Unable to load media details:", error);

        viewMediaContent.innerHTML = `
            <div class="alert alert-danger">
                ${escapeHTML(error.message || "Unable to load media details.")}
            </div>
        `;
    }

});


// --------------------------------------------------
// EDIT MEDIA
// --------------------------------------------------

const editMediaModalElement = document.getElementById("editMediaModal");
const editMediaModal = new bootstrap.Modal(editMediaModalElement);

const editMediaForm = document.getElementById("editMediaForm");
const editMediaMessage = document.getElementById("editMediaMessage");

let selectedMedia = null;

// Open the edit modal when an Edit button is clicked.
mediaContainer.addEventListener("click", async function (event) {

    const editButton = event.target.closest(".edit-media-btn");

    if (!editButton) {
        return;
    }

    const mediaId = editButton.dataset.mediaId;

    try {
        // Fetch the latest media details from the backend.
        selectedMedia = await requestAPI(`/api/media/${mediaId}`);

        // Fill the modal with existing values.
        document.getElementById("editMediaTitle").value =
            selectedMedia.title;

        document.getElementById("editMediaDescription").value =
            selectedMedia.description || "";

        document.getElementById("editMediaSourceType").value =
            selectedMedia.source_type;

        document.getElementById("editMediaSourceUrl").value =
            selectedMedia.source_url || "";

        editMediaMessage.textContent = "";

        editMediaModal.show();

    } catch (error) {
        console.error("Unable to load media details:", error);
        alert(error.message || "Unable to load media details.");
    }
});


// Save updated media details.
editMediaForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    if (!selectedMedia) {
        return;
    }

    const submitButton = editMediaForm.querySelector(
        'button[type="submit"]'
    );

    const updatedData = {
        title: document.getElementById("editMediaTitle").value.trim(),

        description:
            document.getElementById("editMediaDescription").value.trim() || null,

        source_type:
            document.getElementById("editMediaSourceType").value,

        source_url:
            document.getElementById("editMediaSourceUrl").value.trim() || null,

        // Preserve existing metadata that this modal does not edit.
        creator_name: selectedMedia.creator_name,
        license_name: selectedMedia.license_name,
        license_url: selectedMedia.license_url,
        attribution_text: selectedMedia.attribution_text,
        brand_id: selectedMedia.brand_id,
        category_id: selectedMedia.category_id
    };

    try {
        submitButton.disabled = true;
        submitButton.textContent = "Saving...";

        await requestAPI(`/api/media/${selectedMedia.id}`, {
            method: "PUT",
            body: JSON.stringify(updatedData)
        });

        editMediaModal.hide();

        // Refresh cards to show the updated information.
        await loadMedia();

    } catch (error) {
        console.error("Media update failed:", error);

        editMediaMessage.textContent =
            error.message || "Unable to update media.";

        editMediaMessage.className = "text-danger small";

    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Save Changes";
    }
});


// --------------------------------------------------
// DELETE MEDIA
// --------------------------------------------------

mediaContainer.addEventListener("click", async function (event) {

    // Check whether the clicked element is a delete button.
    const deleteButton = event.target.closest(".delete-media-btn");

    if (!deleteButton) {
        return;
    }

    const mediaId = deleteButton.dataset.mediaId;

    // Ask for confirmation before permanently deleting media.
    const confirmed = confirm(
        "Are you sure you want to delete this media?"
    );

    if (!confirmed) {
        return;
    }

    try {
        deleteButton.disabled = true;
        deleteButton.innerHTML = `
            <span class="spinner-border spinner-border-sm"></span>
            Deleting...
        `;

        // Call the backend DELETE API.
        await requestAPI(`/api/media/${mediaId}`, {
            method: "DELETE"
        });

        // Refresh the media library.
        await loadMedia();

    } catch (error) {
        console.error("Media deletion failed:", error);

        alert(error.message || "Unable to delete media.");

        deleteButton.disabled = false;
        deleteButton.innerHTML = `
            <i class="bi bi-trash"></i>
            Delete
        `;
    }
});



// --------------------------------------------------
// INTERNET MEDIA SEARCH
// --------------------------------------------------

const internetMediaSearchForm =
    document.getElementById("internetMediaSearchForm");

const internetMediaKeyword =
    document.getElementById("internetMediaKeyword");

const internetMediaSource =
    document.getElementById("internetMediaSource");

const internetMediaType =
    document.getElementById("internetMediaType");

const internetMediaSearchButton =
    document.getElementById("internetMediaSearchButton");

const internetMediaSearchMessage =
    document.getElementById("internetMediaSearchMessage");

const internetMediaResultsSummary =
    document.getElementById("internetMediaResultsSummary");

const internetMediaResults =
    document.getElementById("internetMediaResults");

// Pagination state for Internet Media Search.
let currentInternetMediaPage = 1;
let currentInternetMediaTotalPages = 1;
const INTERNET_MEDIA_PAGE_SIZE = 5;

// Keep the latest search results available for the Import buttons.
let currentInternetMediaResults = [];


// --------------------------------------------------
// FORMAT INTERNET MEDIA FILE SIZE
// --------------------------------------------------

function formatInternetFileSize(bytes) {

    if (bytes === null || bytes === undefined || bytes === "") {
        return "Size unavailable";
    }

    const fileSize = Number(bytes);

    if (!Number.isFinite(fileSize) || fileSize < 0) {
        return "Size unavailable";
    }

    return formatFileSize(fileSize);
}


// --------------------------------------------------
// VALIDATE EXTERNAL URL
// --------------------------------------------------

function getSafePreviewUrl(value) {

    if (!value) {
        return null;
    }

    try {

        const url = new URL(value);

        if (url.protocol !== "https:") {
            return null;
        }

        return url.href;

    } catch {
        return null;
    }
}


// --------------------------------------------------
// CHECK WHETHER A RESULT CAN BE IMPORTED
// --------------------------------------------------

function canImportInternetMedia(media) {

    if (media.source_name === "NASA") {
        return Boolean(media.asset_url);
    }

    if (media.source_name === "Internet Archive") {
        return Boolean(media.metadata_url);
    }

    return Boolean(media.media_url);
}


// --------------------------------------------------
// DISPLAY INTERNET MEDIA RESULTS
// --------------------------------------------------

function displayInternetMediaResults(data) {

    const results = data.results || [];

    // Store the total number of pages returned by the backend.
    currentInternetMediaTotalPages = Math.max(
        1,
        Number(data.total_pages || 1)
    );

    // Save results so each Import button can identify its item.
    currentInternetMediaResults = results;

    const providerStatusHTML = (data.provider_status || [])
        .map(provider => {

            const successful = provider.status === "success";

            return `
                <span class="badge ${successful ? "text-bg-success" : "text-bg-danger"
                } me-1 mb-1">
                    ${escapeHTML(provider.provider)}
                    ·
                    ${escapeHTML(provider.status)}
                </span>
            `;

        }).join("");


    internetMediaResultsSummary.innerHTML = `
        <div>
            <p class="text-muted small mb-1">
                <strong>
                    ${Number(data.total_results || 0).toLocaleString()}
                    unique results fetched
                </strong>
                · ${results.length} displayed on this page
            </p>

            <p class="text-muted small mb-2">
                Provider-reported total:
                ${data.provider_reported_total != null
                ? Number(data.provider_reported_total).toLocaleString()
                : "Unavailable"}
                ${data.all_provider_totals_available
                ? ""
                : "(some providers do not report total counts)"}
            </p>

            <p class="text-muted small mb-2">
                Results are limited to the first 20 fetched from each provider.
            </p>

            <div>
                ${providerStatusHTML}
            </div>

            <div class="d-flex justify-content-between align-items-center mt-3">

                <button
                    type="button"
                    class="btn btn-sm btn-outline-secondary"
                    id="internetMediaPreviousPage"
                    ${currentInternetMediaPage <= 1 ? "disabled" : ""}
                >
                    <i class="bi bi-chevron-left"></i>
                    Previous
                </button>

                <span class="small text-muted">
                    Page ${currentInternetMediaPage}
                    of ${currentInternetMediaTotalPages}
                </span>

                <button
                    type="button"
                    class="btn btn-sm btn-outline-secondary"
                    id="internetMediaNextPage"
                    ${currentInternetMediaPage >= currentInternetMediaTotalPages ? "disabled" : ""}
                >
                    Next
                    <i class="bi bi-chevron-right"></i>
                </button>

            </div>
        </div>
    `;


    // Show errors from individual providers.
    if (data.provider_errors && data.provider_errors.length) {

        const errorMessages = data.provider_errors.map(error => {
            if (typeof error === "string") {
                return error;
            }

            return `${error.provider || "Provider"}: ${error.message || "Search failed"
                }`;
        }).join(" | ");

        internetMediaSearchMessage.textContent =
            `Some providers could not be searched: ${errorMessages}`;

        internetMediaSearchMessage.className =
            "text-warning small mt-3";

    } else {

        internetMediaSearchMessage.textContent = "";

    }


    if (!results.length) {

        internetMediaResults.innerHTML = `
            <div class="internet-media-empty">
                <i class="bi bi-search"></i>
                <h6>No media found</h6>
                <p>Try another keyword or media source.</p>
            </div>
        `;

        return;
    }


    internetMediaResults.innerHTML = results.map((media, index) => {

        const previewUrl = getSafePreviewUrl(media.preview_url);

        const sourceUrl = getSafePreviewUrl(media.source_url);

        const preview = previewUrl
            ? `
                <img
                    src="${escapeHTML(previewUrl)}"
                    alt="${escapeHTML(media.title || "Media preview")}"
                    loading="lazy"
                    referrerpolicy="no-referrer"
                >
            `
            : `
                <div class="text-muted text-center">
                    <i class="bi bi-${media.media_type === "video"
                ? "camera-video"
                : "image"
            } fs-1"></i>

                    <div class="small mt-2">
                        Preview unavailable
                    </div>
                </div>
            `;

        const dimensions = media.width && media.height
            ? `${media.width} × ${media.height}`
            : "Not available";

        const importAvailable = canImportInternetMedia(media);

        return `
            <div class="internet-media-card">

                <div class="internet-media-preview">
                    ${preview}
                </div>

                <div class="internet-media-card-body">

                    <h6>
                        ${escapeHTML(media.title || "Untitled media")}
                    </h6>

                    <div class="internet-media-info">
                        <i class="bi bi-globe me-1"></i>
                        ${escapeHTML(media.source_name || "Unknown source")}
                    </div>

                    <div class="internet-media-info">
                        <i class="bi bi-file-earmark me-1"></i>
                        ${escapeHTML(media.media_type || "Unknown type")}
                    </div>

                    <div class="internet-media-info">
                        <i class="bi bi-hdd me-1"></i>
                        ${formatInternetFileSize(media.file_size)}
                    </div>

                    <div class="internet-media-info">
                        <i class="bi bi-aspect-ratio me-1"></i>
                        ${escapeHTML(dimensions)}
                    </div>

                    <div class="internet-media-info">
                        <i class="bi bi-person me-1"></i>
                        ${escapeHTML(
            media.creator_name || "Creator unavailable"
        )}
                    </div>

                    <div class="internet-media-info mb-2">
                        <i class="bi bi-award me-1"></i>
                        ${escapeHTML(
            media.license_name || "License unavailable"
        )}
                    </div>

                    <button
                        type="button"
                        class="btn btn-sm btn-outline-primary w-100 internet-media-import-btn"
                        data-result-index="${index}"
                        ${importAvailable ? "" : "disabled"}
                    >
                        <i class="bi bi-download me-1"></i>
                        ${importAvailable
                ? "Import to Media Library"
                : "Import unavailable"}
                    </button>

                    ${sourceUrl ? `
                        <a
                            href="${escapeHTML(sourceUrl)}"
                            target="_blank"
                            rel="noopener noreferrer"
                            class="btn btn-sm btn-light w-100 mt-2"
                        >
                            <i class="bi bi-box-arrow-up-right me-1"></i>
                            View Original Source
                        </a>
                    ` : ""}

                </div>

            </div>
        `;

    }).join("");

}

// --------------------------------------------------
// INTERNET MEDIA PAGINATION
// --------------------------------------------------

internetMediaResultsSummary.addEventListener("click", function (event) {

    // Handle Previous button.
    if (event.target.closest("#internetMediaPreviousPage")) {

        if (currentInternetMediaPage > 1) {
            loadInternetMediaPage(currentInternetMediaPage - 1);
        }

        return;
    }

    // Handle Next button.
    if (event.target.closest("#internetMediaNextPage")) {

        if (
            currentInternetMediaPage <
            currentInternetMediaTotalPages
        ) {
            loadInternetMediaPage(currentInternetMediaPage + 1);
        }

    }

});

// --------------------------------------------------
// LOAD INTERNET MEDIA PAGE
// --------------------------------------------------

async function loadInternetMediaPage(page) {

    const keyword = internetMediaKeyword.value.trim();

    if (!keyword) {
        return;
    }

    const params = new URLSearchParams({
        q: keyword,
        source: internetMediaSource.value,
        media_type: internetMediaType.value,
        page: String(page),
        page_size: String(INTERNET_MEDIA_PAGE_SIZE)
    });

    try {

        internetMediaSearchButton.disabled = true;

        internetMediaSearchMessage.textContent =
            `Loading page ${page}...`;

        internetMediaSearchMessage.className =
            "text-muted small mt-3";

        const data = await requestAPI(
            `/api/internet-media/search?${params.toString()}`
        );

        currentInternetMediaPage = page;

        displayInternetMediaResults(data);

    } catch (error) {

        console.error("Internet media pagination failed:", error);

        internetMediaSearchMessage.textContent =
            error.message || "Unable to load this page.";

        internetMediaSearchMessage.className =
            "text-danger small mt-3";

    } finally {

        internetMediaSearchButton.disabled = false;

    }
}


// --------------------------------------------------
// SEARCH INTERNET MEDIA
// --------------------------------------------------

internetMediaSearchForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const keyword = internetMediaKeyword.value.trim();

    if (!keyword) {

        internetMediaSearchMessage.textContent =
            "Please enter a search keyword.";

        internetMediaSearchMessage.className =
            "text-danger small mt-3";

        return;
    }

    const params = new URLSearchParams({
        q: keyword,
        source: internetMediaSource.value,
        media_type: internetMediaType.value,
        page: "1",
        page_size: "5"
    });

    try {

        internetMediaResults.innerHTML = "";
        internetMediaResultsSummary.innerHTML = "";

        currentInternetMediaResults = [];

        // Always start a fresh search from page 1.
        currentInternetMediaPage = 1;

        await loadInternetMediaPage(1);

    } catch (error) {

        console.error("Internet media search failed:", error);

        internetMediaSearchMessage.textContent =
            error.message || "Unable to search internet media.";

        internetMediaSearchMessage.className =
            "text-danger small mt-3";

    }

});


// --------------------------------------------------
// IMPORT INTERNET MEDIA
// --------------------------------------------------

internetMediaResults.addEventListener("click", async function (event) {

    const importButton = event.target.closest(
        ".internet-media-import-btn"
    );

    if (!importButton) {
        return;
    }

    const resultIndex = Number(importButton.dataset.resultIndex);

    const media = currentInternetMediaResults[resultIndex];

    if (!media) {
        alert("Media result not found. Please search again.");
        return;
    }

    if (!canImportInternetMedia(media)) {
        alert("This result does not have a downloadable media URL.");
        return;
    }

    // Build the request expected by the FastAPI import endpoint.
    const importData = {
        title: media.title || "Imported internet media",
        media_type: media.media_type,
        source_name: media.source_name,

        media_url: media.media_url || null,
        asset_url: media.asset_url || null,
        metadata_url: media.metadata_url || null,

        source_url: media.source_url || null,

        creator_name: media.creator_name || null,
        license_name: media.license_name || null,
        license_url: media.license_url || null,
        attribution_text: media.attribution_text || null,

        description: media.description || null,

        brand_id: internetMediaBrand.value
            ? Number(internetMediaBrand.value)
            : null,

        category_id: internetMediaCategory.value
            ? Number(internetMediaCategory.value)
            : null
    };

    try {

        // Prevent multiple clicks while this item is importing.
        importButton.disabled = true;

        importButton.innerHTML = `
            <span class="spinner-border spinner-border-sm me-2"></span>
            Importing...
        `;

        internetMediaSearchMessage.textContent =
            `Importing "${media.title || "media"}"...`;

        internetMediaSearchMessage.className =
            "text-muted small mt-3";

        const response = await requestAPI(
            "/api/internet-media/import",
            {
                method: "POST",
                body: JSON.stringify(importData)
            }
        );

        console.log("Internet media imported:", response);

        importButton.innerHTML = `
            <i class="bi bi-check-circle me-1"></i>
            Imported
        `;

        importButton.classList.remove("btn-outline-primary");
        importButton.classList.add("btn-success");

        internetMediaSearchMessage.textContent =
            response.message || "Media imported successfully!";

        internetMediaSearchMessage.className =
            "text-success small mt-3";

        // Refresh the existing Media Library cards.
        await loadMedia();

    } catch (error) {

        console.error("Internet media import failed:", error);

        internetMediaSearchMessage.textContent =
            error.message || "Unable to import this media.";

        internetMediaSearchMessage.className =
            "text-danger small mt-3";

        // Restore the button so the user can retry if appropriate.
        importButton.disabled = false;

        importButton.innerHTML = `
            <i class="bi bi-download me-1"></i>
            Retry Import
        `;

    }

});



// --------------------------------------------------
// MOBILE SIDEBAR
// --------------------------------------------------

document.getElementById("menuToggle").addEventListener(
    "click",
    function () {

        document.getElementById("sidebar").classList.toggle("show");

    }
);


// --------------------------------------------------
// INITIALIZE PAGE
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", function () {

    loadBrands();
    loadMedia();
});

