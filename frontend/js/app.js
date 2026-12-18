
// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

// Our FastAPI backend runs on the same server.
const API_BASE_URL = "";


/**
 * Fetch data from a backend API.
 *
 * The function returns JavaScript data after
 * converting the JSON response.
 */
async function fetchAPI(endpoint) {

    const response = await fetch(`${API_BASE_URL}${endpoint}`);

    // Check whether the API returned a successful status.
    if (!response.ok) {
        throw new Error(`API request failed: ${response.status}`);
    }

    return await response.json();
}


// --------------------------------------------------
// LOAD DASHBOARD COUNTS
// --------------------------------------------------

async function loadDashboard() {

    // Run dashboard logic only on pages containing dashboard elements.
    if (!document.getElementById("accountCount")) {
        return;
    }

    const connectionStatus = document.getElementById(
        "connectionStatus"
    );

    try {

        // Request data from all three backend endpoints.
        const [accounts, brands, categories] = await Promise.all([
            fetchAPI("/api/accounts"),
            fetchAPI("/api/brands"),
            fetchAPI("/api/categories")
        ]);

        // Display the total number of records.
        document.getElementById("accountCount").textContent =
            accounts.length;

        document.getElementById("brandCount").textContent =
            brands.length;

        document.getElementById("categoryCount").textContent =
            categories.length;

        connectionStatus.textContent =
            "Connected successfully to FastAPI";

    } catch (error) {

        console.error("Dashboard loading error:", error);

        connectionStatus.textContent =
            "Unable to load dashboard data. Check backend connection.";

        connectionStatus.style.color = "#dc3545";

        // Show zero instead of leaving loading indicators.
        document.getElementById("accountCount").textContent = "0";
        document.getElementById("brandCount").textContent = "0";
        document.getElementById("categoryCount").textContent = "0";

    }

}


// --------------------------------------------------
// MOBILE SIDEBAR
// --------------------------------------------------

const menuToggle = document.getElementById("menuToggle");
const sidebar = document.getElementById("sidebar");

menuToggle.addEventListener("click", function () {

    // Toggle adds the class if absent and removes it if present.
    sidebar.classList.toggle("show");

});


// --------------------------------------------------
// INITIALIZE DASHBOARD
// --------------------------------------------------

// Load dashboard information when the page opens.
document.addEventListener("DOMContentLoaded", function () {

    loadDashboard();

});
