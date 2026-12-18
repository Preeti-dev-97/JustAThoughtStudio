// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

const API_BASE_URL = "";


// --------------------------------------------------
// GENERATED CONTENT STATE
// --------------------------------------------------

let generatedVariations = [];
let selectedVariationIndex = null;

// Tracks whether the current generated content is already saved.
let savedToContentStudio = false;


// --------------------------------------------------
// API HELPER
// --------------------------------------------------

async function requestAIAPI(endpoint, options = {}) {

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
// STATUS MESSAGE
// --------------------------------------------------

function showAiStatus(message, type = "info") {

    const status = document.getElementById("aiStatus");

    status.className = `ai-status ${type}`;

    status.textContent = message;

    status.classList.remove("d-none");

}


function hideAiStatus() {

    document.getElementById("aiStatus").classList.add("d-none");

}


// --------------------------------------------------
// ESCAPE HTML
// --------------------------------------------------

function escapeAiHtml(value) {

    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

}


// --------------------------------------------------
// LOAD INSTAGRAM ACCOUNTS
// --------------------------------------------------

async function loadAiAccounts() {

    const select = document.getElementById("aiAccount");

    try {

        const accounts = await requestAIAPI("/api/accounts");

        select.innerHTML = '<option value="">Select account</option>';

        accounts.forEach(account => {

            const option = document.createElement("option");

            option.value = account.id;

            option.textContent = account.display_name
                ? `${account.display_name} (@${account.username})`
                : `@${account.username}`;

            select.appendChild(option);

        });

    } catch (error) {

        showAiStatus(
            "Unable to load Instagram accounts. Please check the backend.",
            "error"
        );

    }

}


// --------------------------------------------------
// LOAD BRAND PROFILES
// --------------------------------------------------

async function loadAiBrands() {

    const select = document.getElementById("aiBrand");

    try {

        const brands = await requestAIAPI("/api/brands");

        select.innerHTML = '<option value="">Select brand</option>';

        brands.forEach(brand => {

            const option = document.createElement("option");

            option.value = brand.id;

            option.textContent = brand.brand_name;

            select.appendChild(option);

        });

    } catch (error) {

        console.error("Brand loading error:", error);

    }

}


// --------------------------------------------------
// LOAD CATEGORIES WHEN BRAND CHANGES
// --------------------------------------------------

async function loadAiCategories() {

    const brandId = document.getElementById("aiBrand").value;

    const select = document.getElementById("aiCategory");

    select.innerHTML = '<option value="">Select category</option>';

    if (!brandId) {
        return;
    }

    try {

        const categories = await requestAIAPI(
            `/api/categories?brand_id=${encodeURIComponent(brandId)}`
        );

        categories.forEach(category => {

            const option = document.createElement("option");

            option.value = category.id;

            option.textContent = category.category_name;

            select.appendChild(option);

        });

    } catch (error) {

        console.error("Category loading error:", error);

        showAiStatus("Unable to load categories.", "error");

    }

}


// --------------------------------------------------
// GENERATE CONTENT
// --------------------------------------------------

async function generateAiContent(event) {

    event.preventDefault();

    hideAiStatus();

    const accountId = document.getElementById("aiAccount").value;

    const brandId = document.getElementById("aiBrand").value;

    const categoryId = document.getElementById("aiCategory").value;

    const format = document.getElementById("aiFormat").value;

    const generationType = document.getElementById("aiGenerationType").value;

    const topic = document.getElementById("aiTopic").value.trim();

    const tone = document.getElementById("aiTone").value;

    const language = document.getElementById("aiLanguage").value;

    const variationCount = Number(
        document.getElementById("aiVariationCount").value
    );

    const instructions = document
        .getElementById("aiInstructions")
        .value.trim();


    const button = document.getElementById("generateButton");


    const payload = {

        account_id: Number(accountId),

        brand_id: brandId ? Number(brandId) : null,

        category_id: categoryId ? Number(categoryId) : null,

        format,

        generation_type: generationType,

        topic,

        tone,

        language,

        variation_count: variationCount,

        instructions

    };


    button.disabled = true;

    button.innerHTML = `
        <span class="spinner-border spinner-border-sm me-2"></span>
        Generating...
    `;


    try {

        const result = await requestAIAPI("/api/ai-studio/generate", {

            method: "POST",

            body: JSON.stringify(payload)

        });


        generatedVariations = result.variations || [];
        selectedVariationIndex = null;
        savedToContentStudio = false;

        renderAiVariations();

        showAiStatus("Content generated successfully.", "success");


    } catch (error) {

        showAiStatus(error.message, "error");


    } finally {

        button.disabled = false;

        button.innerHTML = `
            <i class="bi bi-magic me-1"></i>
            Generate Content
        `;

    }

}


// --------------------------------------------------
// DISPLAY GENERATED VARIATIONS
// --------------------------------------------------

function renderAiVariations() {

    const container = document.getElementById("aiResults");


    if (!generatedVariations.length) {

        container.className = "ai-results-empty";

        container.innerHTML = `
            <div class="ai-empty-icon">
                <i class="bi bi-stars"></i>
            </div>

            <h6>No variations received</h6>

            <p>Try generating the content again.</p>
        `;

        return;

    }


    container.className = "";


    container.innerHTML = generatedVariations.map((variation, index) => {

        const isSelected = selectedVariationIndex === index;


        return `

            <div class="ai-variation-card ${isSelected ? "selected" : ""}">

                <div class="ai-variation-header">

                    <h6>Variation ${index + 1}</h6>

                    ${isSelected
                ? '<span class="badge text-bg-success">Selected</span>'
                : ''}

                </div>


                <label class="form-label">Hook</label>

                <input
                    type="text"
                    class="form-control ai-hook"
                    data-index="${index}"
                    value="${escapeAiHtml(variation.hook || "")}"
                >


                <label class="form-label mt-3">Caption / Content</label>

                <textarea
                    class="form-control ai-caption"
                    rows="5"
                    data-index="${index}"
                >${escapeAiHtml(variation.caption || "")}</textarea>


                <label class="form-label mt-3">Hashtags</label>

                <textarea
                    class="form-control ai-hashtags"
                    rows="2"
                    data-index="${index}"
                >${escapeAiHtml(variation.hashtags || "")}</textarea>


                <div class="ai-variation-actions">

                    <button
                        type="button"
                        class="btn btn-outline-custom"
                        onclick="copyAiVariation(${index})"
                    >
                        <i class="bi bi-clipboard"></i>
                        Copy
                    </button>

                    <button
                        type="button"
                        class="btn btn-primary-custom"
                        onclick="selectAiVariation(${index})"
                    >
                        <i class="bi bi-check2"></i>
                        Select
                    </button>

                </div>

            </div>

        `;

    }).join("");


    container.innerHTML += `

        <div class="ai-results-footer">

          <button
            type="button"
            id="saveAiContentButton"
            class="btn btn-primary-custom"
            onclick="saveAiContentToStudio()"
            ${(selectedVariationIndex === null || savedToContentStudio) ? "disabled" : ""}
        >
            <i class="bi ${savedToContentStudio ? "bi-check-circle" : "bi-save"}"></i>
            ${savedToContentStudio ? "Saved to Content Studio" : "Save to Content Studio"}
        </button>

        </div>

    `;

}


// --------------------------------------------------
// SELECT A VARIATION
// --------------------------------------------------

function selectAiVariation(index) {

    updateAiVariationsFromForm();

    selectedVariationIndex = index;

    renderAiVariations();

}


// --------------------------------------------------
// UPDATE VARIATIONS WITH USER EDITS
// --------------------------------------------------

function updateAiVariationsFromForm() {


    document.querySelectorAll(".ai-hook").forEach(input => {

        const index = Number(input.dataset.index);

        if (generatedVariations[index]) {

            generatedVariations[index].hook = input.value;

        }

    });


    document.querySelectorAll(".ai-caption").forEach(input => {

        const index = Number(input.dataset.index);

        if (generatedVariations[index]) {

            generatedVariations[index].caption = input.value;

        }

    });


    document.querySelectorAll(".ai-hashtags").forEach(input => {

        const index = Number(input.dataset.index);

        if (generatedVariations[index]) {

            generatedVariations[index].hashtags = input.value;

        }

    });

}


// --------------------------------------------------
// COPY VARIATION
// --------------------------------------------------

async function copyAiVariation(index) {

    updateAiVariationsFromForm();

    const variation = generatedVariations[index];


    const text = [

        variation.hook,

        variation.caption,

        variation.hashtags

    ].filter(Boolean).join("\n\n");


    try {

        await navigator.clipboard.writeText(text);

        showAiStatus("Variation copied to clipboard.", "success");


    } catch (error) {

        showAiStatus(
            "Unable to copy. Please check browser permissions.",
            "error"
        );

    }

}


// --------------------------------------------------
// SAVE SELECTED CONTENT TO CONTENT STUDIO
// --------------------------------------------------

async function saveAiContentToStudio() {

    updateAiVariationsFromForm();

    if (selectedVariationIndex === null) {
        showAiStatus("Please select a variation first.", "error");
        return;
    }

    const button = document.getElementById("saveAiContentButton");
    // Don't allow saving the same generated content twice.
    if (savedToContentStudio || !button || button.disabled) {
        return;
    }

    if (!button) {
        console.error("Save button not found.");
        return;
    }

    if (button.disabled) {
        return;
    }

    const accountId = document.getElementById("aiAccount").value;
    const brandId = document.getElementById("aiBrand").value;
    const categoryId = document.getElementById("aiCategory").value;

    const format = document.getElementById("aiFormat").value;
    const topic = document.getElementById("aiTopic").value.trim();

    const originalButtonHTML = button.innerHTML;

    button.disabled = true;
    button.innerHTML = `
        <span class="spinner-border spinner-border-sm me-2"></span>
        Saving...
    `;

    try {

        // Step 1: Create the content draft.
        const content = await requestAIAPI("/api/content/", {
            method: "POST",
            body: JSON.stringify({
                account_id: Number(accountId),
                brand_id: brandId ? Number(brandId) : null,
                category_id: categoryId ? Number(categoryId) : null,
                format,
                topic
            })
        });

        // Backend returns content_id.
        const contentId = content.content_id;

        if (!contentId) {
            throw new Error("Content ID was not returned by the server.");
        }

        // Step 2: Save all generated variations.
        let selectedVariationId = null;

        for (let index = 0; index < generatedVariations.length; index++) {

            const variation = generatedVariations[index];

            const savedVariation = await requestAIAPI(
                `/api/content/${contentId}/variations`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        variation_number: index + 1,
                        hook: variation.hook || "",
                        caption: variation.caption || "",
                        hashtags: variation.hashtags || ""
                    })
                }
            );

            if (index === selectedVariationIndex) {
                selectedVariationId = savedVariation.id;
            }
        }

        // Step 3: Save the selected variation.
        if (selectedVariationId) {

            await requestAIAPI(
                `/api/content/${contentId}/select-variation`,
                {
                    method: "PUT",
                    body: JSON.stringify({
                        variation_id: selectedVariationId
                    })
                }
            );
        }

        savedToContentStudio = true;

        showAiStatus(
            "Content and its variations have been saved to Content Studio.",
            "success"
        );

    } catch (error) {

        console.error("AI Studio save error:", error);

        showAiStatus(
            `Unable to save content: ${error.message}`,
            "error"
        );

    } finally {

        if (savedToContentStudio) {

            // Keep the button disabled after a successful save.
            button.disabled = true;

            button.innerHTML = `
            <i class="bi bi-check-circle"></i>
            Saved to Content Studio
        `;

        } else {

            // Allow retry if saving failed.
            button.disabled = false;
            button.innerHTML = originalButtonHTML;

        }
    }
}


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

    loadAiAccounts();

    loadAiBrands();


    document
        .getElementById("aiBrand")
        .addEventListener("change", loadAiCategories);


    document
        .getElementById("aiGenerationForm")
        .addEventListener("submit", generateAiContent);

});