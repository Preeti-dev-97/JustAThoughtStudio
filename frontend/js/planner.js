
// --------------------------------------------------
// CONTENT PLANNER
// --------------------------------------------------

// Stores the ID of the planner entry currently being edited.
// null means we are creating a new schedule.
let editingPlanId = null;

// Stores all planner entries loaded from the backend.
// We use this array for filtering without repeatedly calling the API.
let allPlannerEntries = [];

// Currently displayed calendar month.
let plannerCurrentDate = new Date();

// Current view: list or calendar.
let plannerViewMode = "list";

// Stores entries after applying account and status filters.
let filteredPlannerEntries = [];


// --------------------------------------------------
// API HELPER
// --------------------------------------------------

async function plannerApiRequest(url, options = {}) {

    const response = await fetch(`${API_BASE_URL}${url}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...options.headers
        }
    });

    // Read the API response.
    const data = await response.json().catch(() => ({}));

    // Convert unsuccessful API responses into JavaScript errors.
    if (!response.ok) {
        throw new Error(
            data.detail || "Something went wrong. Please try again."
        );
    }

    return data;
}


// --------------------------------------------------
// HTML ESCAPING
// --------------------------------------------------

function escapePlannerHTML(value) {

    // Prevent user-provided content from being interpreted as HTML.
    const element = document.createElement("div");

    element.textContent = value ?? "";

    return element.innerHTML;
}


// --------------------------------------------------
// LOAD EXISTING CONTENT
// --------------------------------------------------

async function loadPlannerContent() {

    const contentSelect = document.getElementById("plannerContent");

    try {

        // Fetch content already created in Content Studio.
        const contents = await plannerApiRequest("/api/content/");

        contentSelect.innerHTML = `
            <option value="">Select Content</option>
        `;

        // Only show content that is not discarded.
        const availableContents = contents.filter(
            content => content.status !== "discarded"
        );

        if (availableContents.length === 0) {

            contentSelect.innerHTML = `
                <option value="">No available content found</option>
            `;

            return;
        }

        availableContents.forEach(content => {

            const option = document.createElement("option");

            option.value = content.id;

            option.textContent =
                `${content.topic} (${content.format}) - @${content.account_username}`;

            contentSelect.appendChild(option);

        });

    } catch (error) {

        console.error("Error loading content:", error);

        contentSelect.innerHTML = `
            <option value="">Unable to load content</option>
        `;

        alert(error.message);
    }
}


// --------------------------------------------------
// LOAD INSTAGRAM ACCOUNTS FOR FILTER
// --------------------------------------------------

async function loadPlannerAccounts() {

    const accountSelect = document.getElementById(
        "plannerAccountFilter"
    );

    try {

        const accounts = await plannerApiRequest("/api/accounts");

        accountSelect.innerHTML = `
            <option value="">All Accounts</option>
        `;

        accounts.forEach(account => {

            const option = document.createElement("option");

            option.value = account.username;

            option.textContent =
                account.display_name || `@${account.username}`;

            accountSelect.appendChild(option);

        });

    } catch (error) {

        console.error("Error loading accounts:", error);
    }
}


// --------------------------------------------------
// LOAD PLANNER ENTRIES
// --------------------------------------------------

async function loadPlannerEntries() {

    const plannerList = document.getElementById("plannerList");

    plannerList.innerHTML = `
        <div class="planner-empty-state">
            <i class="bi bi-arrow-repeat"></i>
            <p>Loading planner entries...</p>
        </div>
    `;

    try {

        // Retrieve all planner entries from the backend.
        allPlannerEntries = await plannerApiRequest("/api/planner/");

        // Update the summary cards.
        updatePlannerSummary();

        // Display entries using the selected filters.
        applyPlannerFilters();

    } catch (error) {

        console.error("Error loading planner entries:", error);

        plannerList.innerHTML = `
            <div class="planner-empty-state">
                <i class="bi bi-exclamation-circle"></i>
                <p>Unable to load planner entries.</p>
            </div>
        `;

        alert(error.message);
    }
}


// --------------------------------------------------
// UPDATE SUMMARY CARDS
// --------------------------------------------------

function updatePlannerSummary() {

    const total = allPlannerEntries.length;

    const scheduled = allPlannerEntries.filter(
        plan => plan.status === "scheduled"
    ).length;

    const cancelled = allPlannerEntries.filter(
        plan => plan.status === "cancelled"
    ).length;

    document.getElementById("totalPlans").textContent = total;

    document.getElementById("scheduledPlans").textContent = scheduled;

    document.getElementById("cancelledPlans").textContent = cancelled;
}


// --------------------------------------------------
// APPLY FILTERS
// --------------------------------------------------

function applyPlannerFilters() {

    const selectedAccount = document.getElementById(
        "plannerAccountFilter"
    ).value;

    const selectedStatus = document.getElementById(
        "plannerStatusFilter"
    ).value;

    // Filter the already-loaded planner entries.
    const filteredEntries = allPlannerEntries.filter(plan => {

        const matchesAccount =
            !selectedAccount || plan.username === selectedAccount;

        const matchesStatus =
            !selectedStatus || plan.status === selectedStatus;

        return matchesAccount && matchesStatus;

    });

    renderPlannerEntries(filteredEntries);
}


// --------------------------------------------------
// FORMAT DATE AND TIME
// --------------------------------------------------

function formatPlannerDate(dateValue) {

    if (!dateValue) {
        return "Date unavailable";
    }

    const date = new Date(dateValue);

    if (Number.isNaN(date.getTime())) {
        return "Invalid date";
    }

    return date.toLocaleString([], {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
    });
}


// --------------------------------------------------
// CONVERT DATE TO DATETIME-LOCAL INPUT FORMAT
// --------------------------------------------------

function toDateTimeLocal(dateValue) {

    if (!dateValue) {
        return "";
    }

    // SQLite stores the ISO date string.
    // Remove the timezone suffix without converting the clock time.
    const value = String(dateValue);

    return value.slice(0, 16).replace(" ", "T");
}


// --------------------------------------------------
// RENDER PLANNER ENTRIES
// --------------------------------------------------


function renderPlannerEntries(plans) {

    // Keep the filtered entries available to both views.
    filteredPlannerEntries = plans;

    const plannerList = document.getElementById("plannerList");
    const calendarView = document.getElementById("plannerCalendarView");

    // Show the selected view.
    if (plannerViewMode === "calendar") {

        plannerList.classList.add("d-none");
        calendarView.classList.remove("d-none");

        renderPlannerCalendar(plans);

        return;
    }

    calendarView.classList.add("d-none");
    plannerList.classList.remove("d-none");

    if (plans.length === 0) {

        plannerList.innerHTML = `
            <div class="planner-empty-state">
                <i class="bi bi-calendar3"></i>
                <p>No planner entries found.</p>
            </div>
        `;

        return;
    }

    let html = `<div class="planner-list">`;

    plans.forEach(plan => {

        const topic = escapePlannerHTML(plan.topic);
        const username = escapePlannerHTML(plan.username);
        const notes = escapePlannerHTML(plan.notes);
        const format = escapePlannerHTML(plan.format);
        const status = escapePlannerHTML(plan.status);
        const date = formatPlannerDate(plan.scheduled_at);

        html += `
            <div class="planner-card">

                <div class="planner-card-content">

                    <h6>${topic}</h6>

                    <div class="planner-meta">

                        <span>
                            <i class="bi bi-instagram"></i>
                            @${username}
                        </span>

                        <span>
                            <i class="bi bi-file-earmark"></i>
                            ${format}
                        </span>

                        <span>
                            <i class="bi bi-calendar-event"></i>
                            ${escapePlannerHTML(date)}
                        </span>

                    </div>

                    ${notes
                ? `<p class="planner-notes">${notes}</p>`
                : ""
            }

                </div>

                <div class="planner-card-actions">

                    <span class="planner-status ${status}">
                        ${status}
                    </span>

                    ${plan.status === "scheduled" ? `
                        <button
                            class="btn btn-sm btn-light"
                            onclick="editPlannerEntry(${plan.id})"
                            title="Edit schedule">
                            <i class="bi bi-pencil"></i>
                        </button>

                        <button
                            class="btn btn-sm btn-light"
                            onclick="cancelPlannerEntry(${plan.id})"
                            title="Cancel schedule">
                            <i class="bi bi-x-circle"></i>
                        </button>
                    ` : ""}

                    <button
                        class="btn btn-sm btn-light"
                        onclick="deletePlannerEntry(${plan.id})"
                        title="Delete schedule">
                        <i class="bi bi-trash"></i>
                    </button>

                </div>

            </div>
        `;

    });

    html += `</div>`;

    plannerList.innerHTML = html;
}


// --------------------------------------------------
// CALENDAR DATE HELPERS
// --------------------------------------------------

// Convert a date into YYYY-MM-DD using local calendar dates.
function getPlannerDateKey(date) {

    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
}


// Get the local date key for a scheduled entry.
function getPlanDateKey(plan) {

    const date = new Date(plan.scheduled_at);

    if (Number.isNaN(date.getTime())) {
        return null;
    }

    return getPlannerDateKey(date);
}


// --------------------------------------------------
// RENDER MONTHLY CALENDAR
// --------------------------------------------------

function renderPlannerCalendar(plans) {

    const calendarGrid = document.getElementById(
        "plannerCalendarGrid"
    );

    const monthLabel = document.getElementById(
        "plannerMonthLabel"
    );

    const year = plannerCurrentDate.getFullYear();
    const month = plannerCurrentDate.getMonth();

    // Update displayed month and year.
    monthLabel.textContent = plannerCurrentDate.toLocaleDateString(
        [],
        {
            month: "long",
            year: "numeric"
        }
    );

    // First day and last day of the selected month.
    const firstDay = new Date(year, month, 1);
    const lastDay = new Date(year, month + 1, 0);

    // Convert Sunday-first JavaScript numbering to Monday-first.
    const startingDay = (firstDay.getDay() + 6) % 7;

    const totalDays = lastDay.getDate();

    const todayKey = getPlannerDateKey(new Date());

    const weekdays = [
        "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"
    ];

    let html = "";

    // Calendar weekday headings.
    weekdays.forEach(day => {

        html += `
            <div class="planner-calendar-weekday">
                ${day}
            </div>
        `;

    });

    // Empty cells before the first day.
    for (let i = 0; i < startingDay; i++) {

        html += `
            <div class="planner-calendar-day empty"></div>
        `;

    }

    // Render each day.
    for (let day = 1; day <= totalDays; day++) {

        const currentDate = new Date(year, month, day);

        const dateKey = getPlannerDateKey(currentDate);

        const isToday = dateKey === todayKey;

        // Find all plans scheduled on this date.
        const dayPlans = plans.filter(plan => {
            return getPlanDateKey(plan) === dateKey;
        });

        html += `
            <div class="planner-calendar-day ${isToday ? "today" : ""}">

                <div class="planner-calendar-date">
                    ${day}
                </div>

                <div class="planner-calendar-events">
        `;

        dayPlans.forEach(plan => {

            const topic = escapePlannerHTML(plan.topic);
            const status = escapePlannerHTML(plan.status);

            const scheduledDate = new Date(plan.scheduled_at);

            const time = Number.isNaN(scheduledDate.getTime())
                ? ""
                : scheduledDate.toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit"
                });

            html += `
                <button
                    type="button"
                    class="planner-calendar-event ${status}"
                    onclick="showPlannerDetails(${plan.id})"
                    title="${topic}">

                    <span>${escapePlannerHTML(time)}</span>
                    ${topic}

                </button>
            `;

        });

        html += `
                </div>

            </div>
        `;

    }

    // Complete the final calendar row with empty cells.
    const totalCells = startingDay + totalDays;
    const remainingCells = (7 - (totalCells % 7)) % 7;

    for (let i = 0; i < remainingCells; i++) {

        html += `
            <div class="planner-calendar-day empty"></div>
        `;

    }

    calendarGrid.innerHTML = html;
}


// --------------------------------------------------
// CALENDAR NAVIGATION
// --------------------------------------------------

function changePlannerMonth(amount) {

    // Always use day 1 to avoid skipping a month when
    // navigating from dates such as January 31.
    plannerCurrentDate = new Date(
        plannerCurrentDate.getFullYear(),
        plannerCurrentDate.getMonth() + amount,
        1
    );

    renderPlannerCalendar(filteredPlannerEntries);
}


function goToPlannerToday() {

    plannerCurrentDate = new Date();

    renderPlannerCalendar(filteredPlannerEntries);
}


// --------------------------------------------------
// SWITCH BETWEEN LIST AND CALENDAR
// --------------------------------------------------

function switchPlannerView(view) {

    plannerViewMode = view;

    const listButton = document.getElementById(
        "plannerListViewBtn"
    );

    const calendarButton = document.getElementById(
        "plannerCalendarViewBtn"
    );

    listButton.classList.toggle("active", view === "list");

    calendarButton.classList.toggle(
        "active",
        view === "calendar"
    );

    renderPlannerEntries(filteredPlannerEntries);
}


// --------------------------------------------------
// SHOW CALENDAR ENTRY DETAILS
// --------------------------------------------------

function showPlannerDetails(planId) {

    const plan = allPlannerEntries.find(
        item => item.id === planId
    );

    if (!plan) {
        return;
    }

    const body = document.getElementById("plannerDetailsBody");

    const topic = escapePlannerHTML(plan.topic);
    const username = escapePlannerHTML(plan.username);
    const format = escapePlannerHTML(plan.format);
    const notes = escapePlannerHTML(plan.notes);
    const status = escapePlannerHTML(plan.status);

    body.innerHTML = `
        <div class="planner-detail-item">
            <label>Content</label>
            <p>${topic}</p>
        </div>

        <div class="planner-detail-item">
            <label>Instagram Account</label>
            <p>@${username}</p>
        </div>

        <div class="planner-detail-item">
            <label>Format</label>
            <p>${format}</p>
        </div>

        <div class="planner-detail-item">
            <label>Publishing Date & Time</label>
            <p>${escapePlannerHTML(
        formatPlannerDate(plan.scheduled_at)
    )}</p>
        </div>

        <div class="planner-detail-item">
            <label>Status</label>
            <p>
                <span class="planner-status ${status}">
                    ${status}
                </span>
            </p>
        </div>

        <div class="planner-detail-item">
            <label>Notes</label>
            <p>${notes || "No notes added."}</p>
        </div>
    `;

    // Display the Bootstrap modal.
    const modalElement = document.getElementById(
        "plannerDetailsModal"
    );

    const modal = bootstrap.Modal.getOrCreateInstance(
        modalElement
    );

    modal.show();
}


// --------------------------------------------------
// SHOW SCHEDULE FORM
// --------------------------------------------------

function showPlannerForm() {

    document.getElementById("plannerFormPanel").classList.remove("d-none");

    document.getElementById("plannerFormPanel").scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}


// --------------------------------------------------
// HIDE AND RESET SCHEDULE FORM
// --------------------------------------------------

function resetPlannerForm() {

    editingPlanId = null;

    document.getElementById("plannerForm").reset();

    // Content cannot be changed while editing an existing plan.
    document.getElementById("plannerContent").disabled = false;

    document.getElementById("plannerFormTitle").textContent =
        "Schedule Content";

    document.getElementById("savePlannerBtn").textContent =
        "Save Schedule";

    document.getElementById("plannerFormPanel").classList.add("d-none");
}


// --------------------------------------------------
// CREATE OR UPDATE SCHEDULE
// --------------------------------------------------

async function savePlannerEntry(event) {

    event.preventDefault();

    const contentId = document.getElementById(
        "plannerContent"
    ).value;

    const scheduledAt = document.getElementById(
        "scheduledAt"
    ).value;

    const notes = document.getElementById(
        "plannerNotes"
    ).value.trim();

    const saveButton = document.getElementById("savePlannerBtn");

    if (!scheduledAt) {

        alert("Please select a publishing date and time.");

        return;
    }

    const payload = {
        scheduled_at: scheduledAt,
        notes: notes || null
    };

    try {

        saveButton.disabled = true;

        saveButton.textContent = "Saving...";

        if (editingPlanId !== null) {

            // During editing, preserve the existing schedule status.
            const existingPlan = allPlannerEntries.find(
                plan => plan.id === editingPlanId
            );

            if (!existingPlan) {
                throw new Error("Planner entry not found.");
            }

            payload.status = existingPlan.status;

            await plannerApiRequest(
                `/api/planner/${editingPlanId}`,
                {
                    method: "PUT",
                    body: JSON.stringify(payload)
                }
            );

            alert("Schedule updated successfully.");

        } else {

            if (!contentId) {
                throw new Error("Please select content.");
            }

            payload.content_id = Number(contentId);

            await plannerApiRequest(
                "/api/planner/",
                {
                    method: "POST",
                    body: JSON.stringify(payload)
                }
            );

            alert("Content scheduled successfully.");
        }

        resetPlannerForm();

        await loadPlannerEntries();

    } catch (error) {

        console.error("Error saving schedule:", error);

        alert(error.message);

    } finally {

        saveButton.disabled = false;

        saveButton.textContent =
            editingPlanId !== null
                ? "Update Schedule"
                : "Save Schedule";
    }
}


// --------------------------------------------------
// EDIT SCHEDULE
// --------------------------------------------------

function editPlannerEntry(planId) {

    const plan = allPlannerEntries.find(
        item => item.id === planId
    );

    if (!plan) {

        alert("Planner entry not found.");

        return;
    }

    editingPlanId = planId;

    document.getElementById("plannerFormTitle").textContent =
        "Edit Schedule";

    document.getElementById("plannerContent").value =
        plan.content_id;

    // Do not allow the existing content to be replaced.
    document.getElementById("plannerContent").disabled = true;

    document.getElementById("scheduledAt").value =
        toDateTimeLocal(plan.scheduled_at);

    document.getElementById("plannerNotes").value =
        plan.notes || "";

    document.getElementById("savePlannerBtn").textContent =
        "Update Schedule";

    showPlannerForm();
}


// --------------------------------------------------
// CANCEL SCHEDULE
// --------------------------------------------------

async function cancelPlannerEntry(planId) {

    const confirmed = confirm(
        "Are you sure you want to cancel this scheduled content?"
    );

    if (!confirmed) {
        return;
    }

    const plan = allPlannerEntries.find(
        item => item.id === planId
    );

    if (!plan) {
        alert("Planner entry not found.");
        return;
    }

    try {

        await plannerApiRequest(
            `/api/planner/${planId}`,
            {
                method: "PUT",
                body: JSON.stringify({
                    scheduled_at: plan.scheduled_at,
                    status: "cancelled",
                    notes: plan.notes
                })
            }
        );

        alert("Schedule cancelled successfully.");

        await loadPlannerEntries();

    } catch (error) {

        console.error("Error cancelling schedule:", error);

        alert(error.message);
    }
}


// --------------------------------------------------
// DELETE SCHEDULE
// --------------------------------------------------

async function deletePlannerEntry(planId) {

    const confirmed = confirm(
        "Are you sure you want to delete this planner entry? This cannot be undone."
    );

    if (!confirmed) {
        return;
    }

    try {

        await plannerApiRequest(
            `/api/planner/${planId}`,
            {
                method: "DELETE"
            }
        );

        alert("Planner entry deleted successfully.");

        await loadPlannerEntries();

    } catch (error) {

        console.error("Error deleting schedule:", error);

        alert(error.message);
    }
}


// --------------------------------------------------
// RESET FILTERS
// --------------------------------------------------

function resetPlannerFilters() {

    document.getElementById("plannerAccountFilter").value = "";

    document.getElementById("plannerStatusFilter").value = "";

    applyPlannerFilters();
}


// --------------------------------------------------
// INITIALIZE PLANNER PAGE
// --------------------------------------------------

document.addEventListener("DOMContentLoaded", async () => {

    // Connect form submission to the save function.
    document.getElementById("plannerForm").addEventListener(
        "submit",
        savePlannerEntry
    );

    // Open the schedule form.
    document.getElementById("showPlannerFormBtn").addEventListener(
        "click",
        showPlannerForm
    );

    // Close and reset the schedule form.
    document.getElementById("cancelPlannerFormBtn").addEventListener(
        "click",
        resetPlannerForm
    );

    // Apply filters whenever the selected value changes.
    document.getElementById("plannerAccountFilter").addEventListener(
        "change",
        applyPlannerFilters
    );

    document.getElementById("plannerStatusFilter").addEventListener(
        "change",
        applyPlannerFilters
    );

    // Reset filters.
    document.getElementById("resetPlannerFiltersBtn").addEventListener(
        "click",
        resetPlannerFilters
    );

    // Reload planner entries.
    document.getElementById("refreshPlannerBtn").addEventListener(
        "click",
        loadPlannerEntries
    );

    // Switch to list view.
    document.getElementById("plannerListViewBtn").addEventListener(
        "click",
        () => switchPlannerView("list")
    );

    // Switch to calendar view.
    document.getElementById("plannerCalendarViewBtn").addEventListener(
        "click",
        () => switchPlannerView("calendar")
    );

    // Navigate to previous month.
    document.getElementById("plannerPrevMonthBtn").addEventListener(
        "click",
        () => changePlannerMonth(-1)
    );

    // Navigate to next month.
    document.getElementById("plannerNextMonthBtn").addEventListener(
        "click",
        () => changePlannerMonth(1)
    );

    // Navigate to current month.
    document.getElementById("plannerTodayBtn").addEventListener(
        "click",
        goToPlannerToday
    );

    // Load page data.
    await Promise.all([
        loadPlannerContent(),
        loadPlannerAccounts(),
        loadPlannerEntries()
    ]);

});