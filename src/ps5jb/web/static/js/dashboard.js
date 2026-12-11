"use strict";

/*
 * PS5JB Dashboard
 *
 * Handles local profile selection, diagnostics, integrity status,
 * and platform-specific firmware research.
 *
 * The dashboard does not connect to or send commands to a console.
 */

const byId = (id) => document.getElementById(id);

let activePlatform = null;
let consoleProfiles = {};


async function requestJSON(path, options = {}) {
    const response = await fetch(path, {
        cache: "no-store",
        ...options,
        headers: {
            "Accept": "application/json",
            ...(options.headers || {})
        }
    });

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error(
            "The server returned an invalid JSON response."
        );
    }

    if (!response.ok) {
        throw new Error(
            data.error ||
            data.message ||
            `Request failed: HTTP ${response.status}`
        );
    }

    return data;
}


function getJSON(path) {
    return requestJSON(path, {
        method: "GET"
    });
}


function postJSON(path, payload) {
    return requestJSON(path, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
    });
}


function setText(id, value) {
    const element = byId(id);

    if (element) {
        element.textContent = value ?? "Not available";
    }
}


function setBadge(element, label, status = "") {
    element.textContent = label;
    element.className = "status-badge";

    if (status) {
        element.classList.add(`status-${status.toLowerCase()}`);
    }
}


function showErrorRow(list, message) {
    list.replaceChildren();

    const row = document.createElement("li");
    row.className = "result-row error-message";
    row.textContent = message;

    list.appendChild(row);
}


// =============================================================
// CONSOLE PROFILE SELECTION
// =============================================================

function updatePlatformButtons() {
    document.querySelectorAll("[data-platform]").forEach((button) => {
        const selected =
            button.dataset.platform === activePlatform;

        button.classList.toggle("active", selected);
        button.setAttribute("aria-pressed", String(selected));
    });
}


function updateFirmwareControls() {
    const input = byId("firmware-version");
    const button = byId("firmware-submit");
    const badge = byId("firmware-platform-badge");

    const selected = Boolean(activePlatform);

    input.disabled = !selected;
    button.disabled = !selected;

    if (!selected) {
        input.placeholder = "Select PS4 or PS5 first";

        setBadge(
            badge,
            "Select a platform",
            "info"
        );

        return;
    }

    input.placeholder = "Example: 13.60";

    setBadge(
        badge,
        `${activePlatform} research`,
        "info"
    );
}


function renderConsoleConfiguration(data) {
    activePlatform = data.selected_platform || null;
    consoleProfiles = data.consoles || {};

    updatePlatformButtons();
    updateFirmwareControls();

    const preferences = data.preferences || {};

    setText(
        "console-theme",
        preferences.theme || "system"
    );

    setText(
        "console-confirm",
        preferences.confirm_actions === true
            ? "Enabled"
            : "Disabled"
    );

    if (!activePlatform) {
        setText("console-summary", "Not selected");

        setText(
            "console-summary-detail",
            "Choose PS4 or PS5 to view a profile"
        );

        setBadge(
            byId("console-badge"),
            "Not selected",
            "info"
        );

        setText(
            "active-platform-title",
            "Console Configuration"
        );

        setText("console-platform", "Not selected");
        setText("console-model", "Not configured");
        setText("console-model-number", "Not configured");
        setText("console-ip", "Not configured");
        setText("console-firmware", "Not configured");

        byId("console-selection-status").textContent =
            "Select PS4 or PS5 to view its saved profile.";

        return;
    }

    const profile =
        consoleProfiles[activePlatform] || {};

    const configured = Boolean(data.console_configured);

    setText(
        "console-summary",
        `${activePlatform} · ${configured ? "Configured" : "Empty"}`
    );

    setText(
        "console-summary-detail",
        configured
            ? "Showing the selected platform profile"
            : "This profile has no saved console details yet"
    );

    setBadge(
        byId("console-badge"),
        configured
            ? `${activePlatform} configured`
            : `${activePlatform} empty`,
        configured ? "pass" : "info"
    );

    setText(
        "active-platform-title",
        `${activePlatform} Configuration`
    );

    setText("console-platform", activePlatform);
    setText("console-model", profile.model || "Not configured");

    setText(
        "console-model-number",
        profile.model_number || "Not configured"
    );

    setText(
        "console-ip",
        profile.ip_address || "Not configured"
    );

    setText(
        "console-firmware",
        profile.firmware || "Not configured"
    );

    byId("console-selection-status").textContent =
        `${activePlatform} is selected. Its saved profile is shown below.`;

    byId("console-selection-status")
        .classList.remove("error-message");
}


async function loadConfiguration() {
    try {
        const data = await getJSON("/api/status");
        renderConsoleConfiguration(data);

    } catch (error) {
        activePlatform = null;
        consoleProfiles = {};

        updatePlatformButtons();
        updateFirmwareControls();

        setText("console-summary", "Unavailable");
        setText("console-summary-detail", error.message);

        setBadge(
            byId("console-badge"),
            "API error",
            "error"
        );

        for (const id of [
            "console-platform",
            "console-model",
            "console-model-number",
            "console-ip",
            "console-firmware"
        ]) {
            setText(id, "Unable to load");
        }

        byId("console-selection-status").textContent =
            error.message;

        byId("console-selection-status")
            .classList.add("error-message");
    }
}


async function selectPlatform(platform) {
    const buttons = [
        ...document.querySelectorAll("[data-platform]")
    ];

    buttons.forEach((button) => {
        button.disabled = true;
    });

    byId("console-selection-status").textContent =
        `Selecting ${platform}...`;

    byId("console-selection-status")
        .classList.remove("error-message");

    try {
        await postJSON("/api/console/select", {
            platform
        });

        await loadConfiguration();

        byId("firmware-result").replaceChildren();
        byId("firmware-result").classList.remove("visible");

    } catch (error) {
        byId("console-selection-status").textContent =
            `Could not select ${platform}: ${error.message}`;

        byId("console-selection-status")
            .classList.add("error-message");

    } finally {
        buttons.forEach((button) => {
            button.disabled = false;
        });
    }
}


// =============================================================
// SHARED RESULT ROWS
// =============================================================

function makeResultRow(name, detail, status) {
    const row = document.createElement("li");
    row.className = "result-row";

    const state = String(status || "INFO").toLowerCase();

    const stateBadge = document.createElement("span");
    stateBadge.className = "status-badge";
    stateBadge.textContent = status || "INFO";

    if ([
        "pass",
        "warn",
        "fail",
        "info",
        "match",
        "changed",
        "missing",
        "invalid"
    ].includes(state)) {
        stateBadge.classList.add(`status-${state}`);
    }

    const content = document.createElement("div");

    const title = document.createElement("div");
    title.className = "result-name";
    title.textContent = name || "Unnamed result";

    const description = document.createElement("div");
    description.className = "result-detail";
    description.textContent = detail || "";

    content.append(title, description);
    row.append(stateBadge, content);

    return row;
}


// =============================================================
// DIAGNOSTICS
// =============================================================

async function loadDiagnostics() {
    const list = byId("diagnostic-results");

    try {
        const data = await getJSON("/api/diagnostics");
        const summary = data.summary || {};

        const results = Array.isArray(data.results)
            ? data.results
            : [];

        setText("count-pass", summary.PASS ?? 0);
        setText("count-warn", summary.WARN ?? 0);
        setText("count-fail", summary.FAIL ?? 0);
        setText("count-info", summary.INFO ?? 0);

        const failed = Number(summary.FAIL || 0);
        const warnings = Number(summary.WARN || 0);

        setText(
            "health-summary",
            failed > 0
                ? "Attention"
                : warnings > 0
                    ? "Warnings"
                    : "Healthy"
        );

        setText(
            "health-summary-detail",
            `${summary.PASS || 0} of ${results.length} checks passed`
        );

        setBadge(
            byId("diagnostic-badge"),
            failed > 0
                ? "Issues found"
                : warnings > 0
                    ? "Review"
                    : "All checks passed",
            failed > 0
                ? "fail"
                : warnings > 0
                    ? "warn"
                    : "pass"
        );

        list.replaceChildren();

        if (results.length === 0) {
            showErrorRow(
                list,
                "No diagnostic results were returned."
            );

            return;
        }

        for (const result of results) {
            list.appendChild(
                makeResultRow(
                    result.name,
                    result.detail,
                    result.status
                )
            );
        }

    } catch (error) {
        setText("health-summary", "Unavailable");
        setText("health-summary-detail", error.message);

        setBadge(
            byId("diagnostic-badge"),
            "API error",
            "error"
        );

        showErrorRow(list, error.message);
    }
}


// =============================================================
// PROJECT INTEGRITY
// =============================================================

async function loadIntegrity() {
    const list = byId("integrity-results");

    try {
        const data = await getJSON("/api/integrity");

        if (!data.available) {
            setText("integrity-summary", "Not created");

            setText(
                "integrity-detail",
                data.message || "No baseline is available."
            );

            setBadge(
                byId("integrity-badge"),
                data.status || "Unavailable",
                "info"
            );

            setText("integrity-created", "Not available");
            setText("integrity-files", "0");

            for (const id of [
                "integrity-match",
                "integrity-changed",
                "integrity-missing",
                "integrity-invalid"
            ]) {
                setText(id, "–");
            }

            showErrorRow(
                list,
                data.message ||
                data.error ||
                "No integrity baseline is available."
            );

            return;
        }

        const summary = data.summary || {};

        const results = Array.isArray(data.results)
            ? data.results
            : [];

        setText("integrity-match", summary.MATCH ?? 0);
        setText("integrity-changed", summary.CHANGED ?? 0);
        setText("integrity-missing", summary.MISSING ?? 0);
        setText("integrity-invalid", summary.INVALID ?? 0);

        setText(
            "integrity-created",
            data.created_at || "Unknown"
        );

        setText(
            "integrity-files",
            data.file_count ?? results.length
        );

        if (data.healthy) {
            setText("integrity-summary", "Verified");

            setText(
                "integrity-detail",
                `${summary.MATCH || 0} of ${data.file_count} files match`
            );

            setBadge(
                byId("integrity-badge"),
                "All files match",
                "match"
            );

        } else {
            setText("integrity-summary", "Review needed");

            setText(
                "integrity-detail",
                `${summary.CHANGED || 0} changed, ` +
                `${summary.MISSING || 0} missing, ` +
                `${summary.INVALID || 0} invalid`
            );

            setBadge(
                byId("integrity-badge"),
                "Differences found",
                "changed"
            );
        }

        list.replaceChildren();

        if (results.length === 0) {
            showErrorRow(
                list,
                "The integrity manifest contains no file records."
            );

            return;
        }

        for (const result of results) {
            let detail = result.path;

            if (result.status === "CHANGED") {
                detail +=
                    ` · expected ${result.expected_size_bytes} bytes,` +
                    ` found ${result.actual_size_bytes} bytes`;
            }

            list.appendChild(
                makeResultRow(
                    result.path,
                    detail,
                    result.status
                )
            );
        }

    } catch (error) {
        setText("integrity-summary", "Unavailable");
        setText("integrity-detail", error.message);

        setBadge(
            byId("integrity-badge"),
            "API error",
            "error"
        );

        showErrorRow(list, error.message);
    }
}


// =============================================================
// FIRMWARE SOURCE DISPLAY
// =============================================================

function firmwareStatusPresentation(status) {
    const mapping = {
        listed_in_source: {
            label: "LISTED",
            style: "pass"
        },

        not_listed_in_source: {
            label: "NOT LISTED",
            style: "warn"
        },

        support_addition_recorded: {
            label: "ADDITION RECORDED",
            style: "info"
        },

        not_mentioned_in_changelog: {
            label: "NOT MENTIONED",
            style: "info"
        },

        listed_in_community_chart: {
            label: "IN COMMUNITY CHART",
            style: "info"
        },

        no_public_exploit_listed: {
            label: "NO PUBLIC ENTRY",
            style: "warn"
        },

        reported_private_demo: {
            label: "PRIVATE DEMO REPORT",
            style: "info"
        }
    };

    return mapping[status] || {
        label: String(status || "UNKNOWN").toUpperCase(),
        style: "info"
    };
}


function addSourceLink(container, url) {
    if (
        typeof url !== "string" ||
        !/^https?:\/\//i.test(url)
    ) {
        return;
    }

    const line = document.createElement("p");
    const link = document.createElement("a");

    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Open source";

    line.appendChild(link);
    container.appendChild(line);
}


function showPS4FirmwareResult(data) {
    const container = byId("firmware-result");

    container.replaceChildren();
    container.classList.add("visible");

    const heading = document.createElement("h3");

    heading.textContent =
        `PS4 source comparison · ${data.normalized}`;

    container.appendChild(heading);

    const assessments = Array.isArray(data.assessments)
        ? data.assessments
        : [];

    for (const assessment of assessments) {
        const sourceHeading = document.createElement("h3");
        sourceHeading.textContent =
            assessment.source_name || "Research source";

        const presentation = firmwareStatusPresentation(
            assessment.status
        );

        const badge = document.createElement("span");
        badge.className =
            `status-badge status-${presentation.style}`;

        badge.textContent = presentation.label;

        const explanation = document.createElement("p");
        explanation.textContent =
            assessment.explanation || "No explanation supplied.";

        const confidence = document.createElement("p");
        confidence.textContent =
            `Evidence type: ${assessment.confidence || "Not specified"}`;

        const sourceDate = document.createElement("p");
        sourceDate.textContent =
            `Source date: ${assessment.source_date || "Not specified"}`;

        const checkedDate = document.createElement("p");
        checkedDate.textContent =
            `Checked: ${assessment.source_checked_on || "Unknown"}`;

        container.append(
            sourceHeading,
            badge,
            explanation,
            confidence,
            sourceDate,
            checkedDate
        );

        addSourceLink(
            container,
            assessment.source_url
        );
    }

    const notes = Array.isArray(data.notes)
        ? data.notes
        : [];

    if (notes.length > 0) {
        const notesHeading = document.createElement("h3");
        notesHeading.textContent = "Research notes";

        container.appendChild(notesHeading);

        for (const note of notes) {
            const paragraph = document.createElement("p");
            paragraph.textContent = note;
            container.appendChild(paragraph);
        }
    }
}


function showPS5FirmwareResult(data) {
    const container = byId("firmware-result");

    container.replaceChildren();
    container.classList.add("visible");

    const listed = data.status === "listed_in_source";

    const heading = document.createElement("h3");

    heading.textContent = listed
        ? "Version appears in the documented source"
        : "Version not found in the documented source";

    const stateBadge = document.createElement("span");
    stateBadge.className =
        `status-badge ${listed ? "status-pass" : "status-warn"}`;

    stateBadge.textContent = listed ? "LISTED" : "NOT LISTED";

    const platform = document.createElement("p");
    platform.textContent = `Platform: ${data.platform || "PS5"}`;

    const version = document.createElement("p");
    version.textContent =
        `Version: ${data.normalized || data.input || "Unknown"}`;

    const source = document.createElement("p");
    source.textContent =
        `Source: ${data.source || "Not available"}`;

    const checked = document.createElement("p");
    checked.textContent =
        `Source checked: ${data.source_checked_on || "Unknown"}`;

    const explanation = document.createElement("p");
    explanation.textContent = data.explanation || "";

    container.append(
        heading,
        stateBadge,
        platform,
        version,
        source,
        checked,
        explanation
    );

    addSourceLink(container, data.source_url);
}


function showFirmwareError(message) {
    const container = byId("firmware-result");

    container.replaceChildren();
    container.classList.add("visible");

    const heading = document.createElement("h3");

    heading.textContent =
        `${activePlatform || "Platform"} firmware research`;

    const error = document.createElement("p");
    error.className = "error-message";
    error.textContent = message;

    container.append(heading, error);
}


function showFirmwareResult(data) {
    if (
        data.platform === "PS4" &&
        Array.isArray(data.assessments)
    ) {
        showPS4FirmwareResult(data);
        return;
    }

    showPS5FirmwareResult(data);
}


// =============================================================
// EVENT HANDLERS
// =============================================================

byId("firmware-form").addEventListener(
    "submit",
    async (event) => {
        event.preventDefault();

        if (!activePlatform) {
            showFirmwareError(
                "Select PS4 or PS5 before checking firmware."
            );

            return;
        }

        const version =
            byId("firmware-version").value.trim();

        const button = byId("firmware-submit");

        if (!version) {
            return;
        }

        button.disabled = true;
        button.textContent = "Checking...";

        const container = byId("firmware-result");

        container.replaceChildren();

        const message = document.createElement("p");
        message.textContent =
            `Checking the ${activePlatform} research sources...`;

        container.appendChild(message);
        container.classList.add("visible");

        try {
            const query = new URLSearchParams({
                version,
                platform: activePlatform
            });

            const data = await getJSON(
                `/api/firmware/check?${query.toString()}`
            );

            showFirmwareResult(data);

        } catch (error) {
            showFirmwareError(error.message);

        } finally {
            button.disabled = !activePlatform;
            button.textContent = "Check firmware";
        }
    }
);


byId("platform-switcher").addEventListener(
    "click",
    async (event) => {
        const button = event.target.closest("[data-platform]");

        if (!button || button.disabled) {
            return;
        }

        await selectPlatform(button.dataset.platform);
    }
);


async function refreshDashboard() {
    const button = byId("refresh-button");

    button.disabled = true;
    button.textContent = "Refreshing...";

    await Promise.all([
        loadConfiguration(),
        loadDiagnostics(),
        loadIntegrity()
    ]);

    button.disabled = false;
    button.textContent = "Refresh dashboard";
}


byId("refresh-button").addEventListener(
    "click",
    refreshDashboard
);


refreshDashboard();