
/* --------------------------------------------------
   API CONFIGURATION
-------------------------------------------------- */

const API_BASE_URL = "";


/* --------------------------------------------------
   HTML ELEMENT REFERENCES
-------------------------------------------------- */

const categoryForm = document.getElementById("categoryForm");

const categoriesContainer = document.getElementById("categoriesContainer");

const categorySummary = document.getElementById("categorySummary");

const formMessage = document.getElementById("formMessage");

const editCategoryForm = document.getElementById("editCategoryForm");

const categoryBrand = document.getElementById("categoryBrand");

const editCategoryBrand = document.getElementById("editCategoryBrand");

const brandFilter = document.getElementById("brandFilter");


const editModal = new bootstrap.Modal(
    document.getElementById("editCategoryModal")
);


// Store brand information so category cards can display brand names.
let brands = [];


/* --------------------------------------------------
   API HELPER
-------------------------------------------------- */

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


/* --------------------------------------------------
   ESCAPE HTML
-------------------------------------------------- */

function escapeHTML(value) {

    const element = document.createElement("div");

    element.textContent = value ?? "";

    return element.innerHTML;

}


/* --------------------------------------------------
   LOAD BRANDS
-------------------------------------------------- */

async function loadBrands() {

    brands = await requestAPI("/api/brands");


    // Populate the create-category brand dropdown.
    categoryBrand.innerHTML = `
        <option value="">Select a brand</option>

        ${brands.map(brand => `
            <option value="${brand.id}">
                ${escapeHTML(brand.brand_name)}
            </option>
        `).join("")}
    `;


    // Populate the edit-category brand dropdown.
    editCategoryBrand.innerHTML = `
        <option value="">Select a brand</option>

        ${brands.map(brand => `
            <option value="${brand.id}">
                ${escapeHTML(brand.brand_name)}
            </option>
        `).join("")}
    `;


    // Populate the listing filter.
    brandFilter.innerHTML = `
        <option value="">All brands</option>

        ${brands.map(brand => `
            <option value="${brand.id}">
                ${escapeHTML(brand.brand_name)}
            </option>
        `).join("")}
    `;


    // Disable category creation when no brands exist.
    const createButton = document.getElementById("createCategoryButton");

    createButton.disabled = brands.length === 0;

    if (brands.length === 0) {

        categoryBrand.innerHTML = `
            <option value="">Create a brand first</option>
        `;

    }

}


/* --------------------------------------------------
   LOAD CATEGORIES
-------------------------------------------------- */

async function loadCategories() {

    categoriesContainer.innerHTML = `
        <div class="col-12 text-center py-4">
            Loading categories...
        </div>
    `;

    try {

        const selectedBrand = brandFilter.value;

        let endpoint = "/api/categories";

        // Filter categories by brand when a brand is selected.
        if (selectedBrand) {

            endpoint += `?brand_id=${encodeURIComponent(selectedBrand)}`;

        }

        const categories = await requestAPI(endpoint);


        categorySummary.textContent =
            `${categories.length} categor${categories.length === 1 ? "y" : "ies"} in your workspace`;


        if (categories.length === 0) {

            categoriesContainer.innerHTML = `
                <div class="col-12 empty-state">

                    <i class="bi bi-tags"></i>

                    No categories found.

                    <div class="mt-2">
                        Create your first category using the form above.
                    </div>

                </div>
            `;

            return;

        }


        // Generate a card for each category.
        categoriesContainer.innerHTML = categories.map(category => {

            const createdDate = category.created_at
                ? new Date(category.created_at).toLocaleDateString()
                : "Date unavailable";


            // Find the brand associated with this category.
            const associatedBrand = brands.find(
                brand => brand.id === category.brand_id
            );

            const brandName = associatedBrand
                ? associatedBrand.brand_name
                : `Brand #${category.brand_id}`;


            return `

                <div class="col-12 col-md-6 col-xl-4">

                    <div class="category-card">

                        <div class="category-card-header">

                            <div class="category-card-icon">
                                <i class="bi bi-tag"></i>
                            </div>

                            <span class="category-date">
                                #${category.id}
                            </span>

                        </div>


                        <h6>${escapeHTML(category.category_name)}</h6>


                        <div class="category-brand">
                            <i class="bi bi-briefcase me-1"></i>
                            ${escapeHTML(brandName)}
                        </div>


                        <p class="category-description">
                            ${escapeHTML(
                category.description || "No description provided."
            )}
                        </p>


                        <div class="category-card-footer">

                            <span class="category-date">
                                Created: ${escapeHTML(createdDate)}
                            </span>

                            <div class="category-actions">

                                <button
                                    title="Edit category"
                                    onclick="openEditModal(${category.id})"
                                >
                                    <i class="bi bi-pencil"></i>
                                </button>

                                <button
                                    class="delete"
                                    title="Delete category"
                                    onclick="deleteCategory(${category.id})"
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

        console.error("Unable to load categories:", error);

        categorySummary.textContent = "Unable to load categories.";

        categoriesContainer.innerHTML = `
            <div class="col-12 text-center text-danger py-4">
                ${escapeHTML(error.message)}
            </div>
        `;

    }

}


/* --------------------------------------------------
   CREATE CATEGORY
-------------------------------------------------- */

categoryForm.addEventListener("submit", async function (event) {

    event.preventDefault();


    const categoryData = {

        brand_id: Number(categoryBrand.value),

        category_name:
            document.getElementById("categoryName").value.trim(),

        description:
            document.getElementById("categoryDescription").value.trim() || null

    };


    try {

        await requestAPI("/api/categories", {

            method: "POST",

            body: JSON.stringify(categoryData)

        });


        formMessage.textContent = "Category created successfully.";

        formMessage.className = "text-success small mt-3";


        categoryForm.reset();

        brandFilter.value = "";

        await loadCategories();


    } catch (error) {

        formMessage.textContent = error.message;

        formMessage.className = "text-danger small mt-3";

    }

});


/* --------------------------------------------------
   OPEN EDIT MODAL
-------------------------------------------------- */

async function openEditModal(categoryId) {

    try {

        const category = await requestAPI(
            `/api/categories/${categoryId}`
        );


        document.getElementById("editCategoryId").value =
            category.id;

        document.getElementById("editCategoryBrand").value =
            category.brand_id;

        document.getElementById("editCategoryName").value =
            category.category_name;

        document.getElementById("editCategoryDescription").value =
            category.description || "";


        document.getElementById("editFormMessage").textContent = "";


        editModal.show();


    } catch (error) {

        alert(error.message);

    }

}


/* --------------------------------------------------
   UPDATE CATEGORY
-------------------------------------------------- */

editCategoryForm.addEventListener("submit", async function (event) {

    event.preventDefault();


    const categoryId =
        document.getElementById("editCategoryId").value;


    const categoryData = {

        brand_id: Number(editCategoryBrand.value),

        category_name:
            document.getElementById("editCategoryName").value.trim(),

        description:
            document.getElementById("editCategoryDescription").value.trim() || null

    };


    try {

        await requestAPI(`/api/categories/${categoryId}`, {

            method: "PUT",

            body: JSON.stringify(categoryData)

        });


        editModal.hide();

        await loadCategories();


    } catch (error) {

        const message = document.getElementById("editFormMessage");

        message.textContent = error.message;

        message.className = "text-danger small";

    }

});


/* --------------------------------------------------
   DELETE CATEGORY
-------------------------------------------------- */

async function deleteCategory(categoryId) {

    const confirmed = confirm(
        "Are you sure you want to delete this category?"
    );

    if (!confirmed) {
        return;
    }


    try {

        await requestAPI(`/api/categories/${categoryId}`, {

            method: "DELETE"

        });


        await loadCategories();


    } catch (error) {

        alert(error.message);

    }

}


/* --------------------------------------------------
   REFRESH CATEGORIES
-------------------------------------------------- */

document.getElementById("refreshButton").addEventListener(
    "click",
    loadCategories
);


/* --------------------------------------------------
   BRAND FILTER
-------------------------------------------------- */

brandFilter.addEventListener("change", loadCategories);


/* --------------------------------------------------
   MOBILE SIDEBAR
-------------------------------------------------- */

document.getElementById("menuToggle").addEventListener(
    "click",
    function () {

        document.getElementById("sidebar").classList.toggle("show");

    }
);


/* --------------------------------------------------
   INITIALIZE PAGE
-------------------------------------------------- */

document.addEventListener("DOMContentLoaded", async function () {

    try {

        await loadBrands();

        await loadCategories();

    } catch (error) {

        console.error("Unable to initialize categories page:", error);

        categorySummary.textContent = "Unable to load categories.";

        categoriesContainer.innerHTML = `
            <div class="col-12 text-center text-danger py-4">
                ${escapeHTML(error.message)}
            </div>
        `;

    }

});
