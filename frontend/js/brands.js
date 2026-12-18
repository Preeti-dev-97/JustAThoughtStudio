
// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

const API_BASE_URL = "";


// --------------------------------------------------
// HTML ELEMENT REFERENCES
// --------------------------------------------------

const brandForm = document.getElementById("brandForm");

const brandsContainer = document.getElementById("brandsContainer");

const brandSummary = document.getElementById("brandSummary");

const formMessage = document.getElementById("formMessage");

const editBrandForm = document.getElementById("editBrandForm");

const editModal = new bootstrap.Modal(
    document.getElementById("editBrandModal")
);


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

        throw new Error(
            data?.detail || `Request failed with status ${response.status}`
        );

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

    brandsContainer.innerHTML = `
        <div class="col-12 text-center py-4">
            Loading brands...
        </div>
    `;

    try {

        const brands = await requestAPI("/api/brands");

        brandSummary.textContent =
            `${brands.length} brand profile(s) in your workspace`;


        if (brands.length === 0) {

            brandsContainer.innerHTML = `
                <div class="col-12 empty-state">
                    <i class="bi bi-briefcase"></i>

                    No brand profiles created yet.

                    <div class="mt-2">
                        Create your first brand using the form above.
                    </div>
                </div>
            `;

            return;

        }


        // Generate a card for each brand.
        brandsContainer.innerHTML = brands.map(brand => {

            const createdDate = brand.created_at
                ? new Date(brand.created_at).toLocaleDateString()
                : "Date unavailable";

            return `

                <div class="col-12 col-md-6 col-xl-4">

                    <div class="brand-card">

                        <div class="brand-card-header">

                            <div class="brand-card-icon">
                                <i class="bi bi-briefcase"></i>
                            </div>

                            <span class="brand-date">
                                #${brand.id}
                            </span>

                        </div>


                        <h6>${escapeHTML(brand.brand_name)}</h6>


                        <div class="brand-niche">
                            ${escapeHTML(brand.niche || "General")}
                        </div>


                        <p class="brand-description">
                            ${escapeHTML(
                brand.description || "No description provided."
            )}
                        </p>


                        <div class="brand-card-footer">

                            <span class="brand-date">
                                Created: ${escapeHTML(createdDate)}
                            </span>

                            <div class="brand-actions">

                                <button
                                    title="Edit brand"
                                    onclick="openEditModal(${brand.id})"
                                >
                                    <i class="bi bi-pencil"></i>
                                </button>

                                <button
                                    class="delete"
                                    title="Delete brand"
                                    onclick="deleteBrand(${brand.id})"
                                >
                                    <i class="bi bi-trash"></i>
                                </button>

                            </div>

                        </div>

                    </div>

                </div>

            `;

        }).join("");


    } catch (error) {

        console.error("Unable to load brands:", error);

        brandSummary.textContent = "Unable to load brands.";

        brandsContainer.innerHTML = `
            <div class="col-12 text-center text-danger py-4">
                ${escapeHTML(error.message)}
            </div>
        `;

    }

}


// --------------------------------------------------
// CREATE BRAND
// --------------------------------------------------

brandForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const brandData = {

        brand_name:
            document.getElementById("brandName").value.trim(),

        niche:
            document.getElementById("brandNiche").value.trim() || null,

        description:
            document.getElementById("brandDescription").value.trim() || null

    };


    try {

        await requestAPI("/api/brands", {

            method: "POST",

            body: JSON.stringify(brandData)

        });

        formMessage.textContent = "Brand created successfully.";

        formMessage.className = "text-success small mt-3";

        brandForm.reset();

        await loadBrands();


    } catch (error) {

        formMessage.textContent = error.message;

        formMessage.className = "text-danger small mt-3";

    }

});


// --------------------------------------------------
// OPEN EDIT MODAL
// --------------------------------------------------

async function openEditModal(brandId) {

    try {

        const brand = await requestAPI(`/api/brands/${brandId}`);

        document.getElementById("editBrandId").value = brand.id;

        document.getElementById("editBrandName").value =
            brand.brand_name;

        document.getElementById("editBrandNiche").value =
            brand.niche || "";

        document.getElementById("editBrandDescription").value =
            brand.description || "";

        document.getElementById("editFormMessage").textContent = "";

        editModal.show();


    } catch (error) {

        alert(error.message);

    }

}


// --------------------------------------------------
// UPDATE BRAND
// --------------------------------------------------

editBrandForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const brandId =
        document.getElementById("editBrandId").value;


    const brandData = {

        brand_name:
            document.getElementById("editBrandName").value.trim(),

        niche:
            document.getElementById("editBrandNiche").value.trim() || null,

        description:
            document.getElementById("editBrandDescription").value.trim() || null

    };


    try {

        await requestAPI(`/api/brands/${brandId}`, {

            method: "PUT",

            body: JSON.stringify(brandData)

        });

        editModal.hide();

        await loadBrands();


    } catch (error) {

        const message = document.getElementById("editFormMessage");

        message.textContent = error.message;

        message.className = "text-danger small";

    }

});


// --------------------------------------------------
// DELETE BRAND
// --------------------------------------------------

async function deleteBrand(brandId) {

    const confirmed = confirm(
        "Deleting this brand will also delete its categories. Continue?"
    );

    if (!confirmed) {
        return;
    }


    try {

        await requestAPI(`/api/brands/${brandId}`, {

            method: "DELETE"

        });

        await loadBrands();


    } catch (error) {

        alert(error.message);

    }

}


// --------------------------------------------------
// REFRESH BRANDS
// --------------------------------------------------

document.getElementById("refreshButton").addEventListener(
    "click",
    loadBrands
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

    loadBrands();

});
