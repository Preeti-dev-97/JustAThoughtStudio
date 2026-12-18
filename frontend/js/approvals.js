// --------------------------------------------------
// APPROVAL MANAGER STATE
// --------------------------------------------------

// Stores all approval records loaded from the backend.
let allApprovals = [];

// Stores existing content that can be submitted for approval.
let availableContent = [];

// Bootstrap modal instance.
let approvalReviewModal;


// --------------------------------------------------
// API HELPER
// --------------------------------------------------

async function approvalApiRequest(endpoint, options = {}) {

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    // Convert the response into JSON.
    const data = await response.json().catch(() => ({}));

    // Show backend errors in a readable way.
    if (!response.ok) {

        throw new Error(
            data.detail || "Something went wrong."
        );
    }

    return data;
}


// --------------------------------------------------
// HTML ESCAPING
// --------------------------------------------------

function escapeApprovalHTML(value) {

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


// --------------------------------------------------
// LOAD ACCOUNTS
// --------------------------------------------------

async function loadApprovalAccounts() {

    const select = document.getElementById("approvalAccountFilter");

    try {

        const accounts = await approvalApiRequest("/api/accounts");

        select.innerHTML = '<option value="">All accounts</option>';

        accounts.forEach(account => {

            const option = document.createElement("option");

            option.value = account.id;

            option.textContent =
                account.display_name || account.username;

            select.appendChild(option);
        });

    } catch (error) {

        console.error("Unable to load accounts:", error);

    }
}


// --------------------------------------------------
// LOAD CONTENT AVAILABLE FOR APPROVAL
// --------------------------------------------------

async function loadAvailableContent() {

    const select = document.getElementById("approvalContentSelect");

    try {

        const contents = await approvalApiRequest("/api/content/");

        availableContent = Array.isArray(contents) ? contents : [];

        // Only draft content without an existing approval record
        // or rejected content can be submitted.
        const approvalContentIds = new Set(
            allApprovals.map(item => Number(item.content_id))
        );

        const eligibleContent = availableContent.filter(content => {

            const isDraft = content.status === "draft";

            const existingApproval = allApprovals.find(
                item => Number(item.content_id) === Number(content.id)
            );

            const isRejected =
                existingApproval?.status === "rejected";

            return isDraft &&
                (!approvalContentIds.has(Number(content.id)) || isRejected);
        });

        select.innerHTML = '<option value="">Choose content</option>';

        eligibleContent.forEach(content => {

            const option = document.createElement("option");

            option.value = content.id;

            option.textContent =
                `${content.topic} (${content.format})`;

            select.appendChild(option);
        });

        if (eligibleContent.length === 0) {

            select.innerHTML =
                '<option value="">No eligible content available</option>';

        }

    } catch (error) {

        console.error("Unable to load content:", error);

        select.innerHTML =
            '<option value="">Unable to load content</option>';
    }
}


// --------------------------------------------------
// LOAD APPROVAL REQUESTS
// --------------------------------------------------

async function loadApprovalEntries() {

    const list = document.getElementById("approvalList");

    list.innerHTML = `
        <div class="approval-loading">
            <div class="spinner-border spinner-border-sm"></div>
            Loading approval requests...
        </div>
    `;

    try {

        // Load all approval records.
        allApprovals = await approvalApiRequest("/api/approvals/");

        // Update summary cards.
        updateApprovalSummary();

        // Apply selected filters.
        applyApprovalFilters();

        // Refresh the content submission dropdown.
        await loadAvailableContent();

    } catch (error) {

        console.error("Unable to load approvals:", error);

        list.innerHTML = `
            <div class="approval-empty-state">
                <i class="bi bi-exclamation-circle"></i>
                <h6>Unable to load approvals</h6>
                <p>${escapeApprovalHTML(error.message)}</p>
            </div>
        `;
    }
}


// --------------------------------------------------
// UPDATE SUMMARY CARDS
// --------------------------------------------------

function updateApprovalSummary() {

    document.getElementById("totalApprovals").textContent =
        allApprovals.length;

    document.getElementById("pendingApprovals").textContent =
        allApprovals.filter(item => item.status === "pending").length;

    document.getElementById("approvedApprovals").textContent =
        allApprovals.filter(item => item.status === "approved").length;

    document.getElementById("rejectedApprovals").textContent =
        allApprovals.filter(item => item.status === "rejected").length;
}


// --------------------------------------------------
// APPLY FILTERS
// --------------------------------------------------

function applyApprovalFilters() {

    const accountId =
        document.getElementById("approvalAccountFilter").value;

    const approvalStatus =
        document.getElementById("approvalStatusFilter").value;

    const filteredApprovals = allApprovals.filter(approval => {

        const matchesAccount =
            !accountId ||
            Number(approval.account_id) === Number(accountId);

        const matchesStatus =
            !approvalStatus ||
            approval.status === approvalStatus;

        return matchesAccount && matchesStatus;
    });

    renderApprovalEntries(filteredApprovals);
}


// --------------------------------------------------
// FORMAT DATE
// --------------------------------------------------

function formatApprovalDate(value) {

    if (!value) {
        return "Not available";
    }

    const date = new Date(value.replace(" ", "T") + "Z");

    if (Number.isNaN(date.getTime())) {
        return value;
    }

    return date.toLocaleString();
}


// --------------------------------------------------
// RENDER APPROVAL REQUESTS
// --------------------------------------------------

function renderApprovalEntries(approvals) {

    const list = document.getElementById("approvalList");

    if (approvals.length === 0) {

        list.innerHTML = `
            <div class="approval-empty-state">
                <i class="bi bi-clipboard-check"></i>
                <h6>No approval requests found</h6>
                <p>Submit content for approval or change your filters.</p>
            </div>
        `;

        return;
    }

    list.innerHTML = approvals.map(approval => {

        const status = escapeApprovalHTML(approval.status);

        const hook = approval.hook
            ? `
                <div class="approval-hook">
                    ${escapeApprovalHTML(approval.hook)}
                </div>
            `
            : "";

        const caption = approval.caption
            ? `
                <div class="approval-caption">
                    <div class="approval-caption-label">Caption</div>
                    <p>${escapeApprovalHTML(approval.caption)}</p>

                    ${approval.hashtags
                ? `<div class="approval-hashtags">${escapeApprovalHTML(approval.hashtags)}</div>`
                : ""
            }
                </div>
            `
            : `
                <div class="approval-caption">
                    <p>No selected caption available.</p>
                </div>
            `;

        const reviewNotes = approval.review_notes
            ? `
                <div class="approval-review-notes">
                    <strong>Review Feedback</strong>
                    <p>${escapeApprovalHTML(approval.review_notes)}</p>
                </div>
            `
            : "";

        const actions = approval.status === "pending"
            ? `
                <button
                    class="btn btn-approve"
                    onclick="openApprovalReview(${approval.id}, 'approve')"
                >
                    <i class="bi bi-check-lg me-1"></i>
                    Approve
                </button>

                <button
                    class="btn btn-reject"
                    onclick="openApprovalReview(${approval.id}, 'reject')"
                >
                    <i class="bi bi-x-lg me-1"></i>
                    Reject
                </button>
            `
            : approval.status === "rejected"
                ? `
                    <button
                        class="btn btn-delete"
                        onclick="deleteApproval(${approval.id})"
                    >
                        <i class="bi bi-trash me-1"></i>
                        Delete Request
                    </button>
                `
                : "";

        return `
            <article class="approval-card">

                <div class="approval-card-top">

                    <div>
                        <h6>${escapeApprovalHTML(approval.topic)}</h6>

                        <div class="approval-meta">

                            <span>
                                <i class="bi bi-instagram"></i>
                                ${escapeApprovalHTML(approval.username)}
                            </span>

                            <span>
                                <i class="bi bi-collection"></i>
                                ${escapeApprovalHTML(approval.format)}
                            </span>

                            ${approval.brand_name
                ? `
                                        <span>
                                            <i class="bi bi-briefcase"></i>
                                            ${escapeApprovalHTML(approval.brand_name)}
                                        </span>
                                    `
                : ""
            }

                        </div>
                    </div>

                    <span class="approval-status ${status}">
                        <i class="bi bi-circle-fill"></i>
                        ${status}
                    </span>

                </div>

                ${hook}

                ${caption}

                ${reviewNotes}

                <div class="approval-card-footer">

                    <span class="approval-date">
                        <i class="bi bi-clock me-1"></i>
                        Submitted: ${formatApprovalDate(approval.submitted_at)}
                    </span>

                    <div class="approval-actions">
                        ${actions}
                    </div>

                </div>

            </article>
        `;

    }).join("");
}


// --------------------------------------------------
// SHOW SUBMISSION FORM
// --------------------------------------------------

function showApprovalSubmitForm() {

    const panel = document.getElementById("approvalSubmitPanel");

    panel.classList.remove("d-none");

    panel.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}


// --------------------------------------------------
// HIDE SUBMISSION FORM
// --------------------------------------------------

function hideApprovalSubmitForm() {

    document.getElementById("approvalSubmitPanel")
        .classList.add("d-none");

    document.getElementById("approvalSubmitForm").reset();
}


// --------------------------------------------------
// SUBMIT CONTENT FOR APPROVAL
// --------------------------------------------------

async function submitApproval(event) {

    event.preventDefault();

    const contentId =
        document.getElementById("approvalContentSelect").value;

    const button =
        document.getElementById("submitApprovalBtn");

    if (!contentId) {
        alert("Please select content first.");
        return;
    }

    button.disabled = true;
    button.textContent = "Submitting...";

    try {

        await approvalApiRequest("/api/approvals/", {
            method: "POST",

            body: JSON.stringify({
                content_id: Number(contentId)
            })
        });

        alert("Content submitted for approval successfully.");

        hideApprovalSubmitForm();

        await loadApprovalEntries();

    } catch (error) {

        alert(error.message);

    } finally {

        button.disabled = false;

        button.innerHTML = `
            <i class="bi bi-send me-2"></i>
            Submit for Approval
        `;
    }
}


// --------------------------------------------------
// OPEN APPROVAL REVIEW MODAL
// --------------------------------------------------

function openApprovalReview(approvalId, action) {

    const title = action === "approve"
        ? "Approve Content"
        : "Reject Content";

    const description = action === "approve"
        ? "Confirm that this content is ready to move forward."
        : "Provide feedback explaining what needs improvement.";

    document.getElementById("approvalReviewTitle").textContent = title;

    document.getElementById("reviewDescription").textContent = description;

    document.getElementById("reviewApprovalId").value = approvalId;

    document.getElementById("reviewAction").value = action;

    document.getElementById("reviewNotes").value = "";

    const confirmButton =
        document.getElementById("confirmReviewBtn");

    confirmButton.textContent =
        action === "approve" ? "Approve Content" : "Reject Content";

    confirmButton.className =
        action === "approve"
            ? "btn btn-primary-custom"
            : "btn btn-danger";

    approvalReviewModal.show();
}


// --------------------------------------------------
// SAVE APPROVAL OR REJECTION
// --------------------------------------------------

async function submitApprovalReview(event) {

    event.preventDefault();

    const approvalId =
        document.getElementById("reviewApprovalId").value;

    const action =
        document.getElementById("reviewAction").value;

    const reviewNotes =
        document.getElementById("reviewNotes").value.trim();

    const button =
        document.getElementById("confirmReviewBtn");

    const endpoint =
        action === "approve"
            ? `/api/approvals/${approvalId}/approve`
            : `/api/approvals/${approvalId}/reject`;

    button.disabled = true;
    button.textContent = "Saving...";

    try {

        await approvalApiRequest(endpoint, {

            method: "PUT",

            body: JSON.stringify({
                review_notes: reviewNotes || null
            })

        });

        approvalReviewModal.hide();

        alert(
            action === "approve"
                ? "Content approved successfully."
                : "Content rejected successfully."
        );

        await loadApprovalEntries();

    } catch (error) {

        alert(error.message);

    } finally {

        button.disabled = false;

        button.textContent =
            action === "approve" ? "Approve Content" : "Reject Content";
    }
}


// --------------------------------------------------
// DELETE REJECTED APPROVAL
// --------------------------------------------------

async function deleteApproval(approvalId) {

    const confirmed = confirm(
        "Are you sure you want to delete this rejected approval request?"
    );

    if (!confirmed) {
        return;
    }

    try {

        await approvalApiRequest(`/api/approvals/${approvalId}`, {
            method: "DELETE"
        });

        alert("Approval request deleted successfully.");

        await loadApprovalEntries();

    } catch (error) {

        alert(error.message);
    }
}


// --------------------------------------------------
// RESET FILTERS
// --------------------------------------------------

function resetApprovalFilters() {

    document.getElementById("approvalAccountFilter").value = "";

    document.getElementById("approvalStatusFilter").value = "";

    applyApprovalFilters();
}


// --------------------------------------------------
// INITIALIZE PAGE
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", async function () {

    // Initialize Bootstrap modal.
    approvalReviewModal = new bootstrap.Modal(
        document.getElementById("approvalReviewModal")
    );

    // Load accounts and approval records.
    await Promise.all([
        loadApprovalAccounts(),
        loadApprovalEntries()
    ]);

    // Open submission form.
    document.getElementById("showSubmitFormBtn")
        .addEventListener("click", showApprovalSubmitForm);

    // Close submission form.
    document.getElementById("cancelSubmitFormBtn")
        .addEventListener("click", hideApprovalSubmitForm);

    // Submit content.
    document.getElementById("approvalSubmitForm")
        .addEventListener("submit", submitApproval);

    // Submit review.
    document.getElementById("approvalReviewForm")
        .addEventListener("submit", submitApprovalReview);

    // Apply filters.
    document.getElementById("approvalAccountFilter")
        .addEventListener("change", applyApprovalFilters);

    document.getElementById("approvalStatusFilter")
        .addEventListener("change", applyApprovalFilters);

    // Reset filters.
    document.getElementById("resetApprovalFiltersBtn")
        .addEventListener("click", resetApprovalFilters);

    // Refresh records.
    document.getElementById("refreshApprovalsBtn")
        .addEventListener("click", loadApprovalEntries);

});