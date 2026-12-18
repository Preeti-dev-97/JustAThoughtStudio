
// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

const API_BASE_URL = "";


// --------------------------------------------------
// HTML ELEMENT REFERENCES
// --------------------------------------------------

const accountForm = document.getElementById("accountForm");
const accountsTableBody = document.getElementById("accountsTableBody");
const accountSummary = document.getElementById("accountSummary");
const formMessage = document.getElementById("formMessage");

const editAccountForm = document.getElementById("editAccountForm");
const editModalElement = document.getElementById("editAccountModal");

const editModal = new bootstrap.Modal(editModalElement);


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

    // Convert the response into JSON when possible.
    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.detail || `Request failed with status ${response.status}`
        );
    }

    return data;
}


// --------------------------------------------------
// LOAD ACCOUNTS
// --------------------------------------------------

async function loadAccounts() {

    accountsTableBody.innerHTML = `
        <tr>
            <td colspan="4" class="text-center py-4">
                Loading accounts...
            </td>
        </tr>
    `;

    try {

        const accounts = await requestAPI("/api/accounts");

        accountSummary.textContent =
            `${accounts.length} account(s) saved in your workspace`;

        if (accounts.length === 0) {

            accountsTableBody.innerHTML = `
                <tr>
                    <td colspan="4" class="empty-state">
                        <i class="bi bi-instagram"></i>
                        No accounts added yet.
                        Add your first account above.
                    </td>
                </tr>
            `;

            return;
        }

        // Create one table row for each account.
        accountsTableBody.innerHTML = accounts.map(account => {

            const isActive = Boolean(account.is_active);

            const displayName =
                account.display_name || account.username;

            const statusClass = isActive
                ? "status-active"
                : "status-inactive";

            const statusText = isActive
                ? "Active"
                : "Inactive";

            return `
                <tr>

                    <td>
                        <div class="d-flex align-items-center">

                            <div class="account-avatar">
                                <i class="bi bi-instagram"></i>
                            </div>

                            <div>
                                <div class="account-name">
                                    ${escapeHTML(displayName)}
                                </div>

                                <div class="account-username">
                                    @${escapeHTML(account.username)}
                                </div>
                            </div>

                        </div>
                    </td>

                    <td>
                        ${escapeHTML(account.account_type)}
                    </td>

                    <td>
                        <span class="status-badge ${statusClass}">
                            ${statusText}
                        </span>
                    </td>

                    <td class="text-end">

                        <button
                            class="action-button"
                            title="Edit account"
                            onclick="openEditModal(${account.id})"
                        >
                            <i class="bi bi-pencil"></i>
                        </button>

                        <button
                            class="action-button"
                            title="Edit content preferences"
                            onclick="openPreferencesModal(${account.id})"
                        >
                            <i class="bi bi-sliders"></i>
                        </button>

                        <button
                            class="action-button delete"
                            title="Delete account"
                            onclick="deleteAccount(${account.id})"
                        >
                            <i class="bi bi-trash"></i>
                        </button>

                    </td>

                </tr>
            `;

        }).join("");

    } catch (error) {

        console.error("Unable to load accounts:", error);

        accountSummary.textContent = "Unable to load accounts.";

        accountsTableBody.innerHTML = `
            <tr>
                <td colspan="4" class="text-center text-danger py-4">
                    ${escapeHTML(error.message)}
                </td>
            </tr>
        `;

    }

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
// CREATE ACCOUNT
// --------------------------------------------------

accountForm.addEventListener("submit", async function (event) {

    // Prevent the browser's default form submission.
    event.preventDefault();

    const accountData = {
        username: document.getElementById("username").value.trim(),
        display_name:
            document.getElementById("displayName").value.trim() || null,
        account_type:
            document.getElementById("accountType").value
    };

    try {

        await requestAPI("/api/accounts", {
            method: "POST",
            body: JSON.stringify(accountData)
        });

        formMessage.textContent = "Account added successfully.";
        formMessage.className = "text-success small mt-3";

        accountForm.reset();

        await loadAccounts();

    } catch (error) {

        formMessage.textContent = error.message;
        formMessage.className = "text-danger small mt-3";

    }

});


// --------------------------------------------------
// OPEN EDIT MODAL
// --------------------------------------------------

async function openEditModal(accountId) {

    try {

        const account = await requestAPI(`/api/accounts/${accountId}`);

        document.getElementById("editAccountId").value = account.id;

        document.getElementById("editUsername").value =
            account.username;

        document.getElementById("editDisplayName").value =
            account.display_name || "";

        document.getElementById("editAccountType").value =
            account.account_type;

        document.getElementById("editAccountStatus").value =
            String(Boolean(account.is_active));

        document.getElementById("editFormMessage").textContent = "";

        editModal.show();

    } catch (error) {

        alert(error.message);

    }

}


// --------------------------------------------------
// UPDATE ACCOUNT
// --------------------------------------------------

editAccountForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const accountId =
        document.getElementById("editAccountId").value;

    const accountData = {

        username:
            document.getElementById("editUsername").value.trim(),

        display_name:
            document.getElementById("editDisplayName").value.trim() || null,

        account_type:
            document.getElementById("editAccountType").value,

        is_active:
            document.getElementById("editAccountStatus").value === "true"

    };

    try {

        await requestAPI(`/api/accounts/${accountId}`, {
            method: "PUT",
            body: JSON.stringify(accountData)
        });

        editModal.hide();

        await loadAccounts();

    } catch (error) {

        const message = document.getElementById("editFormMessage");

        message.textContent = error.message;
        message.className = "text-danger small";

    }

});


// --------------------------------------------------
// DELETE ACCOUNT
// --------------------------------------------------

async function deleteAccount(accountId) {

    const confirmed = confirm(
        "Are you sure you want to delete this account?"
    );

    if (!confirmed) {
        return;
    }

    try {

        await requestAPI(`/api/accounts/${accountId}`, {
            method: "DELETE"
        });

        await loadAccounts();

    } catch (error) {

        alert(error.message);

    }

}


// --------------------------------------------------
// REFRESH ACCOUNTS
// --------------------------------------------------

document.getElementById("refreshButton").addEventListener(
    "click",
    loadAccounts
);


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

    loadAccounts();

});

// --------------------------------------------------
// ACCOUNT CONTENT PREFERENCES
// --------------------------------------------------

const preferencesModalElement = document.getElementById(
    "preferencesModal"
);

const preferencesModal = new bootstrap.Modal(
    preferencesModalElement
);

const preferencesForm = document.getElementById(
    "preferencesForm"
);


// Convert comma-separated text into an array.
function convertTextToArray(value) {

    return value
        .split(",")
        .map(item => item.trim())
        .filter(Boolean);

}


// Convert an array into comma-separated text.
function convertArrayToText(value) {

    return Array.isArray(value)
        ? value.join(", ")
        : "";

}


// OPEN PREFERENCES MODAL

async function openPreferencesModal(accountId) {

    try {

        const account = await requestAPI(
            `/api/accounts/${accountId}`
        );

        const preferences = await requestAPI(
            `/api/accounts/${accountId}/preferences`
        );

        document.getElementById(
            "preferencesAccountId"
        ).value = accountId;

        document.getElementById(
            "preferencesAccountName"
        ).textContent = `@${account.username}`;

        document.getElementById("prefNiche").value =
            preferences.niche || "";

        document.getElementById("prefAudience").value =
            preferences.target_audience || "";

        document.getElementById("prefStyle").value =
            preferences.content_style || "";

        document.getElementById("prefLanguage").value =
            preferences.preferred_language || "English";

        document.getElementById("prefTone").value =
            preferences.preferred_tone || "natural";

        document.getElementById("prefCategories").value =
            convertArrayToText(preferences.content_categories);

        document.getElementById("prefHashtags").value =
            preferences.hashtag_preferences || "";

        document.getElementById("prefKeywords").value =
            convertArrayToText(preferences.keywords);

        document.getElementById("prefInstructions").value =
            preferences.content_instructions || "";

        // Restore saved content formats.
        document.querySelectorAll(
            'input[name="prefFormats"]'
        ).forEach(checkbox => {

            checkbox.checked =
                preferences.preferred_formats.includes(
                    checkbox.value
                );

        });

        document.getElementById(
            "preferencesMessage"
        ).textContent = "";

        preferencesModal.show();

    } catch (error) {

        alert(error.message);

    }

}


// SAVE PREFERENCES

preferencesForm.addEventListener(
    "submit",
    async function (event) {

        event.preventDefault();

        const accountId = document.getElementById(
            "preferencesAccountId"
        ).value;

        const saveButton = document.getElementById(
            "savePreferencesButton"
        );

        const message = document.getElementById(
            "preferencesMessage"
        );

        const preferredFormats = Array.from(
            document.querySelectorAll(
                'input[name="prefFormats"]:checked'
            )
        ).map(checkbox => checkbox.value);

        if (preferredFormats.length === 0) {

            message.textContent =
                "Select at least one preferred content format.";

            message.className = "text-danger small";

            return;

        }

        const preferences = {

            niche: document.getElementById(
                "prefNiche"
            ).value.trim() || null,

            target_audience: document.getElementById(
                "prefAudience"
            ).value.trim() || null,

            content_style: document.getElementById(
                "prefStyle"
            ).value.trim() || null,

            preferred_language: document.getElementById(
                "prefLanguage"
            ).value.trim() || "English",

            preferred_tone: document.getElementById(
                "prefTone"
            ).value,

            content_categories: convertTextToArray(
                document.getElementById(
                    "prefCategories"
                ).value
            ),

            preferred_formats: preferredFormats,

            hashtag_preferences: document.getElementById(
                "prefHashtags"
            ).value.trim() || null,

            keywords: convertTextToArray(
                document.getElementById(
                    "prefKeywords"
                ).value
            ),

            content_instructions: document.getElementById(
                "prefInstructions"
            ).value.trim() || null

        };

        saveButton.disabled = true;
        saveButton.textContent = "Saving...";

        try {

            await requestAPI(
                `/api/accounts/${accountId}/preferences`,
                {
                    method: "PUT",
                    body: JSON.stringify(preferences)
                }
            );

            message.textContent =
                "Content preferences saved successfully.";

            message.className = "text-success small";

            setTimeout(() => {
                preferencesModal.hide();
            }, 700);

        } catch (error) {

            message.textContent = error.message;
            message.className = "text-danger small";

        } finally {

            saveButton.disabled = false;
            saveButton.textContent = "Save Preferences";

        }

    }
);