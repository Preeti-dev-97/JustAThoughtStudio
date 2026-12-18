
// =====================================
// Common API Helper
// =====================================

// Stores the ID of the content currently being edited.
// null means we are creating new content.
let editingContentId = null;

async function apiRequest(url, options = {}) {
    const response = await fetch(`${API_BASE_URL}${url}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...options.headers
        }
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.detail || "Something went wrong.");
    }

    return data;
}


// =====================================
// HTML Escape Helper
// =====================================

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        };

        return entities[character];
    });
}

// Stores the current approval status of each content record.
let contentApprovalStatuses = new Map();


// Load approval statuses from the Approval Manager API.
async function loadContentApprovalStatuses() {

    try {

        const approvals = await apiRequest("/api/approvals/");

        // Map content ID to its current approval status.
        contentApprovalStatuses = new Map(
            approvals.map(approval => [
                Number(approval.content_id),
                approval.status
            ])
        );

    } catch (error) {

        console.error("Unable to load approval statuses:", error);

        contentApprovalStatuses = new Map();
    }
}

// =====================================
// Load Instagram Accounts
// =====================================

async function loadContentAccounts() {
    try {
        const accounts = await apiRequest("/api/accounts");

        const accountSelect = document.getElementById("contentAccount");
        const filterSelect = document.getElementById("filterContentAccount");

        accountSelect.innerHTML =
            '<option value="">Select Instagram account</option>';

        filterSelect.innerHTML =
            '<option value="">All accounts</option>';

        accounts.forEach(account => {
            const option = `
                <option value="${account.id}">
                    ${escapeHTML(account.username)}
                </option>
            `;

            accountSelect.insertAdjacentHTML("beforeend", option);
            filterSelect.insertAdjacentHTML("beforeend", option);
        });

    } catch (error) {
        console.error("Account loading error:", error);
        alert("Unable to load Instagram accounts: " + error.message);
    }
}


// =====================================
// Load Brand Profiles
// =====================================

async function loadContentBrands() {
    try {
        const brands = await apiRequest("/api/brands");

        const brandSelect = document.getElementById("contentBrand");

        brandSelect.innerHTML =
            '<option value="">Select brand (optional)</option>';

        brands.forEach(brand => {
            brandSelect.insertAdjacentHTML(
                "beforeend",
                `<option value="${brand.id}">
                    ${escapeHTML(brand.brand_name)}
                </option>`
            );
        });

    } catch (error) {
        console.error("Brand loading error:", error);
        alert("Unable to load brands: " + error.message);
    }
}


// =====================================
// Load Categories by Brand
// =====================================

async function loadContentCategories(brandId) {
    const categorySelect = document.getElementById("contentCategory");

    categorySelect.innerHTML =
        '<option value="">Select category (optional)</option>';

    if (!brandId) {
        return;
    }

    try {
        const categories = await apiRequest(
            `/api/categories?brand_id=${encodeURIComponent(brandId)}`
        );

        categories.forEach(category => {
            categorySelect.insertAdjacentHTML(
                "beforeend",
                `<option value="${category.id}">
                    ${escapeHTML(category.category_name)}
                </option>`
            );
        });

    } catch (error) {
        console.error("Category loading error:", error);
        alert("Unable to load categories: " + error.message);
    }
}


// =====================================
// Create Content Draft
// =====================================

async function createContent(event) {
    event.preventDefault();

    const button = document.getElementById("createContentBtn");

    const accountId = document.getElementById("contentAccount").value;
    const brandId = document.getElementById("contentBrand").value;
    const categoryId = document.getElementById("contentCategory").value;
    const format = document.getElementById("contentFormat").value;
    const topic = document.getElementById("contentTopic").value.trim();

    const payload = {
        account_id: Number(accountId),
        brand_id: brandId ? Number(brandId) : null,
        category_id: categoryId ? Number(categoryId) : null,
        format: format,
        topic: topic
    };

    button.disabled = true;
    button.innerHTML = "Saving...";

    try {
        if (editingContentId !== null) {

            // Include the selected status when updating.
            payload.status = document.getElementById("contentStatus").value;

            // Update the existing content only once.
            await apiRequest(`/api/content/${editingContentId}`, {
                method: "PUT",
                body: JSON.stringify(payload)
            });

            alert("Content updated successfully!");

            editingContentId = null;

        } else {

            // Create a new content record.
            await apiRequest("/api/content/", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            alert("Content draft created successfully!");
        }

        // Reset the form after successful saving.
        document.getElementById("contentCreateForm").reset();

        document.getElementById("contentCategory").innerHTML =
            '<option value="">Select category (optional)</option>';

        await loadAllContent();

    } catch (error) {
        alert(error.message);

    } finally {
        button.disabled = false;

        if (editingContentId !== null) {
            button.innerHTML =
                '<i class="bi bi-check-lg me-1"></i> Update Content';
        } else {
            button.innerHTML =
                '<i class="bi bi-plus-lg me-1"></i> Create Draft';

            document.getElementById("contentStatusWrapper")
                .classList.add("d-none");

            document.getElementById("cancelEditBtn")
                .classList.add("d-none");
        }
    }
}


// =====================================
// Load Saved Content
// =====================================

async function loadAllContent() {
    const list = document.getElementById("contentList");

    const accountId =
        document.getElementById("filterContentAccount").value;

    const format =
        document.getElementById("filterContentFormat").value;

    const status =
        document.getElementById("filterContentStatus").value;

    const params = new URLSearchParams();

    if (accountId) params.append("account_id", accountId);
    if (format) params.append("format", format);
    if (status) params.append("status", status);

    const queryString = params.toString();

    list.innerHTML = `
        <div class="text-center py-5 text-muted">
            Loading content...
        </div>
    `;

    try {
        const contents = await apiRequest(
            `/api/content/${queryString ? "?" + queryString : ""}`
        );

        // Load approval information before rendering content cards.
        await loadContentApprovalStatuses();

        renderContentList(contents);

    } catch (error) {
        list.innerHTML = `
            <div class="alert alert-danger">
                ${escapeHTML(error.message)}
            </div>
        `;
    }
}


// =====================================
// Display Content Records
// =====================================

function renderContentList(contents) {
    const list = document.getElementById("contentList");

    if (!contents.length) {
        list.innerHTML = `
            <div class="content-empty-state">
                <i class="bi bi-file-earmark-text"></i>
                <h6>No content found</h6>
                <p class="mb-0">
                    Create your first content draft to get started.
                </p>
            </div>
        `;

        return;
    }

    list.innerHTML = `
        <div class="content-list">
            ${contents.map(content => `
                <div class="content-item">

                    <div class="content-item-main">

                        <h6>${escapeHTML(content.topic)}</h6>

                        <div class="content-item-meta">

                            <span>
                                <i class="bi bi-instagram me-1"></i>
                                ${escapeHTML(content.account_username)}
                            </span>

                            <span class="content-format">
                                ${escapeHTML(content.format)}
                            </span>

                            <span>
                                <i class="bi bi-building me-1"></i>
                                ${escapeHTML(content.brand_name || "No brand")}
                            </span>

                            <span>
                                ${content.variation_count} variations
                            </span>

                            <span>
                                ${content.media_count} media files
                            </span>

                            <span class="content-status content-status-${escapeHTML(content.status)}">
                                ${escapeHTML(content.status)}
                            </span>

                        </div>

                    </div>

                    <div class="content-item-actions">

                        <button
                            type="button"
                            class="btn btn-outline-primary"
                            onclick="viewContent(${content.id})"
                        >
                            <i class="bi bi-eye"></i>
                            View
                        </button>
                        <button
                            type="button"
                            class="btn btn-outline-warning"
                            onclick="editContent(${content.id})"
                        >
                            <i class="bi bi-pencil"></i>
                            Edit
                        </button>

                        ${content.status === "draft" &&
                                        (
                                            !contentApprovalStatuses.has(Number(content.id)) ||
                                            contentApprovalStatuses.get(Number(content.id)) === "rejected"
                                        )
                                        ? `
                                <button
                                    type="button"
                                    class="btn btn-outline-success"
                                    onclick="submitContentForApproval(${content.id})"
                                >
                                    <i class="bi bi-send"></i>
                                    ${contentApprovalStatuses.get(Number(content.id)) === "rejected"
                                            ? "Resubmit"
                                            : "Submit for Approval"}
                                </button>
                            `
                                        : ""
                                    }

                        <button
                            type="button"
                            class="btn btn-outline-danger"
                            onclick="deleteContent(${content.id})"
                        >
                            <i class="bi bi-trash"></i>
                            Delete
                        </button>

                    </div>

                </div>
            `).join("")}
        </div>
    `;
}

// =====================================
// Edit Existing Content
// =====================================

async function editContent(contentId) {
    try {
        // Fetch the complete content record from the backend.
        const content = await apiRequest(`/api/content/${contentId}`);

        // Remember which content record is being edited.
        editingContentId = contentId;

        // Populate the existing form fields.
        document.getElementById("contentAccount").value =
            content.account_id;

        document.getElementById("contentBrand").value =
            content.brand_id || "";

        // Load categories belonging to the selected brand.
        await loadContentCategories(content.brand_id || "");

        // Select the existing category after categories are loaded.
        document.getElementById("contentCategory").value =
            content.category_id || "";

        document.getElementById("contentFormat").value =
            content.format;

        document.getElementById("contentTopic").value =
            content.topic;

        // Populate the existing content status.
        document.getElementById("contentStatus").value = content.status;

        // Show the status field and Cancel Edit button.
        document.getElementById("contentStatusWrapper")
            .classList.remove("d-none");

        document.getElementById("cancelEditBtn")
            .classList.remove("d-none");

        // Change the form button to indicate edit mode.
        const button = document.getElementById("createContentBtn");

        button.innerHTML =
            '<i class="bi bi-check-lg me-1"></i> Update Content';

        // Scroll to the form so the user can edit it.
        document.getElementById("contentCreateForm")
            .scrollIntoView({ behavior: "smooth" });

    } catch (error) {
        alert("Unable to load content for editing: " + error.message);
    }
}

// =====================================
// Cancel Content Editing
// =====================================

function cancelContentEdit() {

    // Exit edit mode.
    editingContentId = null;

    // Clear the form.
    document.getElementById("contentCreateForm").reset();

    // Reset category options.
    document.getElementById("contentCategory").innerHTML =
        '<option value="">Select category (optional)</option>';

    // Hide edit-only controls.
    document.getElementById("contentStatusWrapper")
        .classList.add("d-none");

    document.getElementById("cancelEditBtn")
        .classList.add("d-none");

    // Restore the Create Draft button.
    document.getElementById("createContentBtn").innerHTML =
        '<i class="bi bi-plus-lg me-1"></i> Create Draft';
}


// =====================================
// View Content Details
// =====================================

async function viewContent(contentId) {
    try {
        const content = await apiRequest(`/api/content/${contentId}`);

        const variations = content.variations.length
            ? content.variations.map(variation => `
                <div class="border rounded p-3 mb-3">

                    <h6 class="fw-bold">
                        Variation ${variation.variation_number}
                        ${content.selected_variation_id === variation.id
                    ? '<span class="badge bg-success ms-2">Selected</span>'
                    : ''
                }
                    </h6>

                    <p class="mb-2">
                        <strong>Hook:</strong>
                        ${escapeHTML(variation.hook || "No hook")}
                    </p>

                    <p class="mb-2">
                        <strong>Caption:</strong>
                        ${escapeHTML(variation.caption)}
                    </p>

                    <p class="mb-0">
                        <strong>Hashtags:</strong>
                        ${escapeHTML(variation.hashtags || "No hashtags")}
                    </p>

                </div>
            `).join("")
            : "<p>No variations added yet.</p>";

        const media = content.media.length
            ? content.media.map(file => `
                <div class="border rounded p-2 mb-2">
                    <strong>${escapeHTML(file.title)}</strong>
                    <span class="text-muted small">
                        (${escapeHTML(file.media_type)})
                    </span>
                    <div class="small text-muted">
                        Order: ${file.sort_order}
                    </div>
                </div>
            `).join("")
            : "<p>No media attached yet.</p>";

        const details = `
            <div class="mb-3">
                <strong>Topic:</strong>
                ${escapeHTML(content.topic)}
            </div>

            <div class="mb-3">
                <strong>Format:</strong>
                ${escapeHTML(content.format)}
            </div>

            <div class="mb-3">
                <strong>Status:</strong>
                ${escapeHTML(content.status)}
            </div>

            <hr>

            <h6 class="fw-bold mb-3">Content Variations</h6>
            ${variations}

            <hr>

            <h6 class="fw-bold mb-3">Attached Media</h6>
            ${media}
        `;

        // Display details using a Bootstrap modal.
        let modalElement = document.getElementById("contentDetailsModal");

        if (!modalElement) {
            document.body.insertAdjacentHTML("beforeend", `
                <div class="modal fade" id="contentDetailsModal" tabindex="-1">
                    <div class="modal-dialog modal-lg modal-dialog-scrollable">
                        <div class="modal-content">

                            <div class="modal-header">
                                <h5 class="modal-title">Content Details</h5>

                                <button
                                    type="button"
                                    class="btn-close"
                                    data-bs-dismiss="modal"
                                ></button>
                            </div>

                            <div class="modal-body" id="contentDetailsBody"></div>

                        </div>
                    </div>
                </div>
            `);

            modalElement = document.getElementById("contentDetailsModal");
        }

        document.getElementById("contentDetailsBody").innerHTML = details;

        const modal = bootstrap.Modal.getOrCreateInstance(modalElement);
        modal.show();

    } catch (error) {
        alert(error.message);
    }
}


// =====================================
// Delete Content
// =====================================

async function deleteContent(contentId) {
    const confirmed = confirm(
        "Are you sure you want to delete this content? Its variations and media attachments will also be removed."
    );

    if (!confirmed) return;

    try {
        await apiRequest(`/api/content/${contentId}`, {
            method: "DELETE"
        });

        alert("Content deleted successfully.");

        await loadAllContent();

    } catch (error) {
        alert(error.message);
    }
}

// =====================================
// Submit Content for Approval
// =====================================

async function submitContentForApproval(contentId) {

    const confirmed = confirm(
        "Are you sure you want to submit this content for approval?"
    );

    if (!confirmed) return;

    try {

        await apiRequest("/api/approvals/", {

            method: "POST",

            body: JSON.stringify({
                content_id: Number(contentId)
            })

        });

        alert("Content submitted for approval successfully!");

        // Refresh content cards to show the updated approval state.
        await loadAllContent();

    } catch (error) {

        alert(error.message);

    }
}


// =====================================
// Initialize Content Studio
// =====================================

document.addEventListener("DOMContentLoaded", async () => {

    document.getElementById("contentCreateForm")
        .addEventListener("submit", createContent);

    document.getElementById("contentBrand")
        .addEventListener("change", event => {
            loadContentCategories(event.target.value);
        });

    document.getElementById("filterContentAccount")
        .addEventListener("change", loadAllContent);

    document.getElementById("filterContentFormat")
        .addEventListener("change", loadAllContent);

    document.getElementById("filterContentStatus")
        .addEventListener("change", loadAllContent);

    await Promise.all([
        loadContentAccounts(),
        loadContentBrands()
    ]);

    await loadAllContent();
});