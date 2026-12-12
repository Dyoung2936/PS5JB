"use strict";

/*
 * PS5JB Dashboard
 *
 * Handles local profile selection, diagnostics, integrity,
 * platform-specific firmware research, and the read-only Learning Center.
 *
 * The dashboard does not connect to or send commands to a console.
 */

const byId = (id) => document.getElementById(id);

let activePlatform = null;
let consoleProfiles = {};

// Learning Center state is local to this browser. No account or server sync.
const LEARNING_LIBRARY_URL = "/static/data/learning_library.json";
const LEARNING_PROGRESS_KEY = "ps5jb.learning.completed.v1";
let learningLibrary = null;
let selectedLessonId = null;
let completedLessons = new Set();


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
        throw new Error("The server returned an invalid JSON response.");
    }

    if (!response.ok) {
        throw new Error(
            data.error || data.message || `Request failed: HTTP ${response.status}`
        );
    }

    return data;
}


function getJSON(path) {
    return requestJSON(path, { method: "GET" });
}


function postJSON(path, payload) {
    return requestJSON(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
}


function setText(id, value) {
    const element = byId(id);
    if (element) element.textContent = value ?? "Not available";
}


function setBadge(element, label, status = "") {
    if (!element) return;
    element.textContent = label;
    element.className = "status-badge";
    if (status) element.classList.add(`status-${status.toLowerCase()}`);
}


function showErrorRow(list, message) {
    if (!list) return;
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
        const selected = button.dataset.platform === activePlatform;
        button.classList.toggle("active", selected);
        button.setAttribute("aria-pressed", String(selected));
    });
}


function updateFirmwareControls() {
    const input = byId("firmware-version");
    const button = byId("firmware-submit");
    const badge = byId("firmware-platform-badge");
    if (!input || !button || !badge) return;

    const selected = Boolean(activePlatform);
    input.disabled = !selected;
    button.disabled = !selected;

    if (!selected) {
        input.placeholder = "Select PS4 or PS5 first";
        setBadge(badge, "Select a platform", "info");
        return;
    }

    input.placeholder = "Example: 13.60";
    setBadge(badge, `${activePlatform} research`, "info");
}


function renderConsoleConfiguration(data) {
    activePlatform = data.selected_platform || null;
    consoleProfiles = data.consoles || {};

    updatePlatformButtons();
    updateFirmwareControls();

    const preferences = data.preferences || {};
    setText("console-theme", preferences.theme || "system");
    setText(
        "console-confirm",
        preferences.confirm_actions === true ? "Enabled" : "Disabled"
    );

    if (!activePlatform) {
        setText("console-summary", "Not selected");
        setText("console-summary-detail", "Choose PS4 or PS5 to view a profile");
        setBadge(byId("console-badge"), "Not selected", "info");
        setText("active-platform-title", "Console Configuration");
        setText("console-platform", "Not selected");
        setText("console-model", "Not configured");
        setText("console-model-number", "Not configured");
        setText("console-ip", "Not configured");
        setText("console-firmware", "Not configured");
        byId("console-selection-status").textContent =
            "Select PS4 or PS5 to view its saved profile.";
        return;
    }

    const profile = consoleProfiles[activePlatform] || {};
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
        configured ? `${activePlatform} configured` : `${activePlatform} empty`,
        configured ? "pass" : "info"
    );
    setText("active-platform-title", `${activePlatform} Configuration`);
    setText("console-platform", activePlatform);
    setText("console-model", profile.model || "Not configured");
    setText("console-model-number", profile.model_number || "Not configured");
    setText("console-ip", profile.ip_address || "Not configured");
    setText("console-firmware", profile.firmware || "Not configured");
    byId("console-selection-status").textContent =
        `${activePlatform} is selected. Its saved profile is shown below.`;
    byId("console-selection-status").classList.remove("error-message");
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
        setBadge(byId("console-badge"), "API error", "error");

        for (const id of [
            "console-platform", "console-model", "console-model-number",
            "console-ip", "console-firmware"
        ]) {
            setText(id, "Unable to load");
        }

        byId("console-selection-status").textContent = error.message;
        byId("console-selection-status").classList.add("error-message");
    }
}


async function selectPlatform(platform) {
    const buttons = [...document.querySelectorAll("[data-platform]")];
    buttons.forEach((button) => { button.disabled = true; });

    byId("console-selection-status").textContent = `Selecting ${platform}...`;
    byId("console-selection-status").classList.remove("error-message");

    try {
        await postJSON("/api/console/select", { platform });
        await loadConfiguration();
        byId("firmware-result").replaceChildren();
        byId("firmware-result").classList.remove("visible");
    } catch (error) {
        byId("console-selection-status").textContent =
            `Could not select ${platform}: ${error.message}`;
        byId("console-selection-status").classList.add("error-message");
    } finally {
        buttons.forEach((button) => { button.disabled = false; });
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
        "pass", "warn", "fail", "info", "match", "changed", "missing", "invalid"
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
        const results = Array.isArray(data.results) ? data.results : [];

        setText("count-pass", summary.PASS ?? 0);
        setText("count-warn", summary.WARN ?? 0);
        setText("count-fail", summary.FAIL ?? 0);
        setText("count-info", summary.INFO ?? 0);

        const failed = Number(summary.FAIL || 0);
        const warnings = Number(summary.WARN || 0);
        setText(
            "health-summary",
            failed > 0 ? "Attention" : warnings > 0 ? "Warnings" : "Healthy"
        );
        setText(
            "health-summary-detail",
            `${summary.PASS || 0} of ${results.length} checks passed`
        );
        setBadge(
            byId("diagnostic-badge"),
            failed > 0 ? "Issues found" : warnings > 0 ? "Review" : "All checks passed",
            failed > 0 ? "fail" : warnings > 0 ? "warn" : "pass"
        );

        list.replaceChildren();
        if (results.length === 0) {
            showErrorRow(list, "No diagnostic results were returned.");
            return;
        }

        for (const result of results) {
            list.appendChild(makeResultRow(result.name, result.detail, result.status));
        }
    } catch (error) {
        setText("health-summary", "Unavailable");
        setText("health-summary-detail", error.message);
        setBadge(byId("diagnostic-badge"), "API error", "error");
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
            setText("integrity-detail", data.message || "No baseline is available.");
            setBadge(byId("integrity-badge"), data.status || "Unavailable", "info");
            setText("integrity-created", "Not available");
            setText("integrity-files", "0");
            for (const id of [
                "integrity-match", "integrity-changed", "integrity-missing", "integrity-invalid"
            ]) setText(id, "–");
            showErrorRow(list, data.message || data.error || "No integrity baseline is available.");
            return;
        }

        const summary = data.summary || {};
        const results = Array.isArray(data.results) ? data.results : [];
        setText("integrity-match", summary.MATCH ?? 0);
        setText("integrity-changed", summary.CHANGED ?? 0);
        setText("integrity-missing", summary.MISSING ?? 0);
        setText("integrity-invalid", summary.INVALID ?? 0);
        setText("integrity-created", data.created_at || "Unknown");
        setText("integrity-files", data.file_count ?? results.length);

        if (data.healthy) {
            setText("integrity-summary", "Verified");
            setText("integrity-detail", `${summary.MATCH || 0} of ${data.file_count} files match`);
            setBadge(byId("integrity-badge"), "All files match", "match");
        } else {
            setText("integrity-summary", "Review needed");
            setText(
                "integrity-detail",
                `${summary.CHANGED || 0} changed, ${summary.MISSING || 0} missing, ${summary.INVALID || 0} invalid`
            );
            setBadge(byId("integrity-badge"), "Differences found", "changed");
        }

        list.replaceChildren();
        if (results.length === 0) {
            showErrorRow(list, "The integrity manifest contains no file records.");
            return;
        }

        for (const result of results) {
            let detail = result.path;
            if (result.status === "CHANGED") {
                detail += ` · expected ${result.expected_size_bytes} bytes, found ${result.actual_size_bytes} bytes`;
            }
            list.appendChild(makeResultRow(result.path, detail, result.status));
        }
    } catch (error) {
        setText("integrity-summary", "Unavailable");
        setText("integrity-detail", error.message);
        setBadge(byId("integrity-badge"), "API error", "error");
        showErrorRow(list, error.message);
    }
}


// =============================================================
// FIRMWARE SOURCE DISPLAY
// =============================================================

function firmwareStatusPresentation(status) {
    const mapping = {
        listed_in_source: { label: "LISTED", style: "pass" },
        not_listed_in_source: { label: "NOT LISTED", style: "warn" },
        support_addition_recorded: { label: "ADDITION RECORDED", style: "info" },
        not_mentioned_in_changelog: { label: "NOT MENTIONED", style: "info" },
        listed_in_community_chart: { label: "IN COMMUNITY CHART", style: "info" },
        no_public_exploit_listed: { label: "NO PUBLIC ENTRY", style: "warn" },
        reported_private_demo: { label: "PRIVATE DEMO REPORT", style: "info" }
    };
    return mapping[status] || {
        label: String(status || "UNKNOWN").toUpperCase(),
        style: "info"
    };
}


function addSourceLink(container, url) {
    if (typeof url !== "string" || !/^https?:\/\//i.test(url)) return;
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
    heading.textContent = `PS4 source comparison · ${data.normalized}`;
    container.appendChild(heading);

    const assessments = Array.isArray(data.assessments) ? data.assessments : [];
    for (const assessment of assessments) {
        const sourceHeading = document.createElement("h3");
        sourceHeading.textContent = assessment.source_name || "Research source";
        const presentation = firmwareStatusPresentation(assessment.status);
        const badge = document.createElement("span");
        badge.className = `status-badge status-${presentation.style}`;
        badge.textContent = presentation.label;
        const explanation = document.createElement("p");
        explanation.textContent = assessment.explanation || "No explanation supplied.";
        const confidence = document.createElement("p");
        confidence.textContent = `Evidence type: ${assessment.confidence || "Not specified"}`;
        const sourceDate = document.createElement("p");
        sourceDate.textContent = `Source date: ${assessment.source_date || "Not specified"}`;
        const checkedDate = document.createElement("p");
        checkedDate.textContent = `Checked: ${assessment.source_checked_on || "Unknown"}`;
        container.append(sourceHeading, badge, explanation, confidence, sourceDate, checkedDate);
        addSourceLink(container, assessment.source_url);
    }

    const notes = Array.isArray(data.notes) ? data.notes : [];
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
    stateBadge.className = `status-badge ${listed ? "status-pass" : "status-warn"}`;
    stateBadge.textContent = listed ? "LISTED" : "NOT LISTED";
    const platform = document.createElement("p");
    platform.textContent = `Platform: ${data.platform || "PS5"}`;
    const version = document.createElement("p");
    version.textContent = `Version: ${data.normalized || data.input || "Unknown"}`;
    const source = document.createElement("p");
    source.textContent = `Source: ${data.source || "Not available"}`;
    const checked = document.createElement("p");
    checked.textContent = `Source checked: ${data.source_checked_on || "Unknown"}`;
    const explanation = document.createElement("p");
    explanation.textContent = data.explanation || "";
    container.append(heading, stateBadge, platform, version, source, checked, explanation);
    addSourceLink(container, data.source_url);
}


function showFirmwareError(message) {
    const container = byId("firmware-result");
    container.replaceChildren();
    container.classList.add("visible");
    const heading = document.createElement("h3");
    heading.textContent = `${activePlatform || "Platform"} firmware research`;
    const error = document.createElement("p");
    error.className = "error-message";
    error.textContent = message;
    container.append(heading, error);
}


function showFirmwareResult(data) {
    if (data.platform === "PS4" && Array.isArray(data.assessments)) {
        showPS4FirmwareResult(data);
        return;
    }
    showPS5FirmwareResult(data);
}


// =============================================================
// LEARNING CENTER
// =============================================================

function loadCompletedLessons() {
    try {
        const raw = window.localStorage.getItem(LEARNING_PROGRESS_KEY);
        const parsed = raw ? JSON.parse(raw) : [];
        completedLessons = new Set(
            Array.isArray(parsed) ? parsed.filter((value) => typeof value === "string") : []
        );
    } catch {
        completedLessons = new Set();
        setText(
            "learning-progress-note",
            "Browser storage is unavailable. Progress will last only until this page is closed."
        );
    }
}


function saveCompletedLessons() {
    try {
        window.localStorage.setItem(
            LEARNING_PROGRESS_KEY,
            JSON.stringify([...completedLessons])
        );
        setText("learning-progress-note", "Completion is stored in this browser on this device.");
    } catch {
        setText(
            "learning-progress-note",
            "Browser storage is unavailable. Progress will last only until this page is closed."
        );
    }
}


function trustLabel(trustLevel) {
    const labels = {
        official_platform_support: "Official platform support",
        independent_secondary_tutorial: "Independent secondary tutorial",
        technical_conference_talk: "Technical conference talk",
        community_maintained_reference: "Community-maintained reference"
    };
    return labels[trustLevel] || String(trustLevel || "Source type not specified").replaceAll("_", " ");
}


function resourceKindLabel(kind) {
    const labels = {
        video: "Video",
        official_article: "Official article",
        community_reference: "Community reference"
    };
    return labels[kind] || String(kind || "Resource").replaceAll("_", " ");
}


function resourcePlatformMatches(resource, filter) {
    if (filter === "all") return true;
    return Array.isArray(resource.platforms) && resource.platforms.includes(filter);
}


function resourcesForLesson(lesson) {
    const resources = Array.isArray(learningLibrary?.resources)
        ? learningLibrary.resources
        : [];
    const platformFilter = byId("learning-platform-filter")?.value || "all";
    return resources.filter((resource) =>
        Array.isArray(resource.learning_tracks) &&
        resource.learning_tracks.includes(lesson.id) &&
        resourcePlatformMatches(resource, platformFilter)
    );
}


function lessonMatchesFilters(lesson) {
    const levelFilter = byId("learning-level-filter")?.value || "all";
    const search = (byId("learning-search")?.value || "").trim().toLowerCase();

    if (levelFilter !== "all" && lesson.level !== levelFilter) return false;
    if (!search) return true;

    const searchableParts = [
        lesson.title,
        lesson.level,
        lesson.checkpoint,
        ...(Array.isArray(lesson.objectives) ? lesson.objectives : [])
    ];
    return searchableParts.join(" ").toLowerCase().includes(search);
}


function updateLearningProgress() {
    const lessons = Array.isArray(learningLibrary?.learning_track)
        ? learningLibrary.learning_track
        : [];
    const total = lessons.length;
    const complete = lessons.filter((lesson) => completedLessons.has(lesson.id)).length;
    const percent = total ? Math.round((complete / total) * 100) : 0;
    setText("learning-progress-label", `${complete} of ${total} lessons complete`);
    const track = byId("learning-progress-track");
    if (track) {
        track.setAttribute("aria-valuemax", String(total));
        track.setAttribute("aria-valuenow", String(complete));
    }
    const fill = byId("learning-progress-fill");
    if (fill) fill.style.width = `${percent}%`;
}


function createLessonButton(lesson) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "learning-lesson-button";
    button.dataset.lessonId = lesson.id;
    button.setAttribute("aria-pressed", String(lesson.id === selectedLessonId));

    const top = document.createElement("span");
    top.className = "learning-lesson-topline";
    const order = document.createElement("span");
    order.className = "learning-lesson-number";
    order.textContent = `Lesson ${lesson.order}`;
    top.appendChild(order);

    if (completedLessons.has(lesson.id)) {
        const completed = document.createElement("span");
        completed.className = "learning-lesson-complete";
        completed.textContent = "✓ Complete";
        top.appendChild(completed);
    }

    const title = document.createElement("span");
    title.className = "learning-lesson-title";
    title.textContent = lesson.title;
    const level = document.createElement("span");
    level.className = "learning-lesson-level";
    level.textContent = lesson.level || "Level not specified";
    button.append(top, title, level);
    return button;
}


function createResourceCard(resource) {
    const card = document.createElement("article");
    card.className = "learning-resource-card";

    const meta = document.createElement("div");
    meta.className = "learning-resource-meta";
    for (const label of [
        resourceKindLabel(resource.kind),
        trustLabel(resource.trust_level),
        ...(Array.isArray(resource.platforms) ? resource.platforms : [])
    ]) {
        const chip = document.createElement("span");
        chip.className = "learning-chip";
        chip.textContent = label;
        meta.appendChild(chip);
    }

    const title = document.createElement("h5");
    title.className = "learning-resource-title";
    title.textContent = resource.title || "Untitled resource";

    const publisher = document.createElement("p");
    publisher.className = "learning-resource-publisher";
    const published = resource.published ? ` · Published ${resource.published}` : "";
    publisher.textContent = `${resource.publisher || "Publisher not specified"}${published}`;

    card.append(meta, title, publisher);

    if (resource.why_it_is_included) {
        const why = document.createElement("p");
        why.className = "learning-resource-description";
        why.textContent = resource.why_it_is_included;
        card.appendChild(why);
    }

    if (resource.caution) {
        const caution = document.createElement("p");
        caution.className = "learning-resource-caution";
        caution.textContent = `Important: ${resource.caution}`;
        card.appendChild(caution);
    }

    if (typeof resource.url === "string" && /^https?:\/\//i.test(resource.url)) {
        const link = document.createElement("a");
        link.className = "learning-resource-link";
        link.href = resource.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = resource.kind === "video" ? "Watch video ↗" : "Open reference ↗";
        card.appendChild(link);
    }

    return card;
}


function renderLearningDetail(lesson) {
    const detail = byId("learning-detail");
    detail.replaceChildren();

    if (!lesson) {
        const empty = document.createElement("p");
        empty.className = "learning-empty";
        empty.textContent = "No lesson matches these filters. Clear the search or choose another difficulty.";
        detail.appendChild(empty);
        return;
    }

    const meta = document.createElement("div");
    meta.className = "learning-detail-meta";
    for (const label of [`Lesson ${lesson.order}`, lesson.level || "Level not specified"]) {
        const chip = document.createElement("span");
        chip.className = "learning-chip";
        chip.textContent = label;
        meta.appendChild(chip);
    }

    const title = document.createElement("h3");
    title.className = "learning-detail-title";
    title.textContent = lesson.title;
    detail.append(meta, title);

    const objectivesSection = document.createElement("section");
    objectivesSection.className = "learning-detail-section";
    const objectivesHeading = document.createElement("h4");
    objectivesHeading.textContent = "What you'll learn";
    const objectives = document.createElement("ul");
    objectives.className = "learning-objectives";

    for (const objective of Array.isArray(lesson.objectives) ? lesson.objectives : []) {
        const item = document.createElement("li");
        item.textContent = objective;
        objectives.appendChild(item);
    }
    objectivesSection.append(objectivesHeading, objectives);
    detail.appendChild(objectivesSection);

    if (lesson.checkpoint) {
        const checkpointSection = document.createElement("section");
        checkpointSection.className = "learning-detail-section";
        const checkpointHeading = document.createElement("h4");
        checkpointHeading.textContent = "Knowledge checkpoint";
        const checkpoint = document.createElement("div");
        checkpoint.className = "learning-checkpoint";
        checkpoint.textContent = lesson.checkpoint;
        checkpointSection.append(checkpointHeading, checkpoint);
        detail.appendChild(checkpointSection);
    }

    const resources = resourcesForLesson(lesson);
    const resourceSection = document.createElement("section");
    resourceSection.className = "learning-detail-section";
    const resourceHeading = document.createElement("h4");
    resourceHeading.textContent = `Learning resources (${resources.length})`;
    resourceSection.appendChild(resourceHeading);

    if (resources.length) {
        const resourceList = document.createElement("div");
        resourceList.className = "learning-resource-list";
        for (const resource of resources) resourceList.appendChild(createResourceCard(resource));
        resourceSection.appendChild(resourceList);
    } else {
        const noResources = document.createElement("p");
        noResources.className = "learning-empty";
        const platform = byId("learning-platform-filter")?.value || "all";
        noResources.textContent = platform === "all"
            ? "No reviewed resources are currently attached to this lesson."
            : `No resources in this library are tagged specifically for ${platform}. The lesson itself remains available.`;
        resourceSection.appendChild(noResources);
    }
    detail.appendChild(resourceSection);

    const completionRow = document.createElement("div");
    completionRow.className = "learning-completion-row";
    const completionNote = document.createElement("span");
    completionNote.className = "learning-progress-note";
    completionNote.textContent = completedLessons.has(lesson.id)
        ? "You marked this lesson complete. You can reopen it at any time."
        : "Mark complete after you can explain the checkpoint in your own words.";

    const completeButton = document.createElement("button");
    completeButton.type = "button";
    completeButton.className = "learning-complete-button";
    completeButton.textContent = completedLessons.has(lesson.id)
        ? "Mark as not complete"
        : "Mark lesson complete";
    completeButton.addEventListener("click", () => {
        if (completedLessons.has(lesson.id)) completedLessons.delete(lesson.id);
        else completedLessons.add(lesson.id);
        saveCompletedLessons();
        updateLearningProgress();
        renderLearningList();
        renderLearningDetail(lesson);
    });

    completionRow.append(completionNote, completeButton);
    detail.appendChild(completionRow);
}


function renderLearningList() {
    const list = byId("learning-lesson-list");
    const tracks = Array.isArray(learningLibrary?.learning_track)
        ? learningLibrary.learning_track
        : [];
    const lessons = tracks
        .slice()
        .sort((a, b) => Number(a.order || 0) - Number(b.order || 0))
        .filter(lessonMatchesFilters);

    list.replaceChildren();
    setText("learning-result-count", `${lessons.length} ${lessons.length === 1 ? "lesson" : "lessons"}`);

    if (!lessons.length) {
        const empty = document.createElement("p");
        empty.className = "learning-empty";
        empty.textContent = "No lessons match your search and difficulty filters.";
        list.appendChild(empty);
        selectedLessonId = null;
        renderLearningDetail(null);
        return;
    }

    if (!lessons.some((lesson) => lesson.id === selectedLessonId)) {
        selectedLessonId = lessons[0].id;
    }

    for (const lesson of lessons) {
        const button = createLessonButton(lesson);
        button.addEventListener("click", () => {
            selectedLessonId = lesson.id;
            renderLearningList();
            renderLearningDetail(lesson);
        });
        list.appendChild(button);
    }

    const selected = lessons.find((lesson) => lesson.id === selectedLessonId) || lessons[0];
    renderLearningDetail(selected);
}


async function loadLearningLibrary() {
    const status = byId("learning-library-status");
    const list = byId("learning-lesson-list");

    try {
        const response = await fetch(LEARNING_LIBRARY_URL, { cache: "no-store" });
        if (!response.ok) throw new Error(`Learning library request failed: HTTP ${response.status}`);
        const data = await response.json();

        if (!data || !Array.isArray(data.learning_track) || !Array.isArray(data.resources)) {
            throw new Error("The learning library has an unexpected format.");
        }

        learningLibrary = data;
        setText("learning-description", data.description || "A guided PlayStation learning curriculum.");
        setBadge(status, `${data.learning_track.length} lessons`, "pass");
        setText("learning-policy-note", "Read-only education: this library excludes exploit execution, payload delivery or sequencing, firmware downgrade or bypass, update-blocking network changes, and piracy instructions.");
        loadCompletedLessons();
        updateLearningProgress();
        renderLearningList();
    } catch (error) {
        setBadge(status, "Library unavailable", "error");
        setText("learning-description", error.message);
        list.replaceChildren();
        const message = document.createElement("p");
        message.className = "learning-empty";
        message.textContent = `${error.message} Check that static/data/learning_library.json is installed.`;
        list.appendChild(message);
        byId("learning-detail").replaceChildren();
    }
}


function initializeLearningControls() {
    byId("learning-search").addEventListener("input", renderLearningList);
    byId("learning-level-filter").addEventListener("change", renderLearningList);
    byId("learning-platform-filter").addEventListener("change", () => {
        const selected = learningLibrary?.learning_track?.find(
            (lesson) => lesson.id === selectedLessonId
        );
        if (selected) renderLearningDetail(selected);
        else renderLearningList();
    });
}


// =============================================================
// EVENT HANDLERS
// =============================================================

byId("firmware-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    if (!activePlatform) {
        showFirmwareError("Select PS4 or PS5 before checking firmware.");
        return;
    }

    const version = byId("firmware-version").value.trim();
    const button = byId("firmware-submit");
    if (!version) return;

    button.disabled = true;
    button.textContent = "Checking...";
    const container = byId("firmware-result");
    container.replaceChildren();
    const message = document.createElement("p");
    message.textContent = `Checking the ${activePlatform} research sources...`;
    container.appendChild(message);
    container.classList.add("visible");

    try {
        const query = new URLSearchParams({ version, platform: activePlatform });
        const data = await getJSON(`/api/firmware/check?${query.toString()}`);
        showFirmwareResult(data);
    } catch (error) {
        showFirmwareError(error.message);
    } finally {
        button.disabled = !activePlatform;
        button.textContent = "Check firmware";
    }
});


byId("platform-switcher").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-platform]");
    if (!button || button.disabled) return;
    await selectPlatform(button.dataset.platform);
});


async function refreshDashboard() {
    const button = byId("refresh-button");
    button.disabled = true;
    button.textContent = "Refreshing...";

    await Promise.all([
        loadConfiguration(),
        loadDiagnostics(),
        loadIntegrity(),
        loadLearningLibrary()
    ]);

    button.disabled = false;
    button.textContent = "Refresh dashboard";
}


byId("refresh-button").addEventListener("click", refreshDashboard);
initializeLearningControls();
refreshDashboard();