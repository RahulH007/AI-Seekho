"use strict";

const get = (id) => document.getElementById(id);
const inputs = {
    question: get("question"),
    steps: get("steps"),
    entry: get("entry"),
    practice: get("practice-answer"),
};
const samples = {
    balance: { question: "3x + 5 = 20", steps: ["3x = 25"] },
    signs: { question: "−2(x − 3) = 10", steps: ["−2x − 6 = 10"] },
};
let activeRequest = null;
let photoUrl = null;
let lesson = null;

function showNotice(id, message = "", success = false) {
    const element = get(id);
    element.textContent = message;
    element.hidden = !message;
    element.classList.toggle("success", success);
}

function showPhase(phase) {
    get("start-screen").hidden = phase !== "start";
    get("session-screen").hidden = phase === "start";
    get("review-form").hidden = phase !== "review";
    get("coach-panel").hidden = phase !== "coach";
    document.querySelectorAll("[data-phase]").forEach((item) => {
        if (item.dataset.phase === phase) item.setAttribute("aria-current", "step");
        else item.removeAttribute("aria-current");
    });
    if (phase === "start") {
        get("choose-photo").focus();
        return;
    }
    get("session-title").textContent = phase === "review" ? "Review your work" : "Work it out";
    get("session-intro").textContent = phase === "review"
        ? "Make sure the equations match what you wrote."
        : "Work one line at a time from your last valid equation.";
    get("session-title").focus();
}

function setNotebook(source, label) {
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    photoUrl = source instanceof File ? URL.createObjectURL(source) : null;
    const image = get("notebook-photo");
    if (source) image.src = photoUrl || source;
    else image.removeAttribute("src");
    get("notebook").hidden = !source;
    get("notebook-source").textContent = label;
}

function beginReview(source = null, label = "", transcript = { question: "", steps: [] }) {
    activeRequest?.abort();
    activeRequest = null;
    lesson = null;
    setNotebook(source, label);
    inputs.question.value = transcript.question;
    inputs.steps.value = transcript.steps.join("\n");
    inputs.question.disabled = false;
    inputs.steps.disabled = false;
    get("inspect-button").disabled = false;
    showNotice("review-note");
    showPhase("review");
}

async function request(path, body, buttons, onResult, noticeId) {
    const controller = new AbortController();
    activeRequest?.abort();
    activeRequest = controller;
    buttons.forEach((button) => { button.disabled = true; });
    try {
        const photo = body instanceof File;
        const response = await fetch(path, {
            method: "POST",
            headers: { "Content-Type": photo ? body.type : "application/json" },
            body: photo ? body : JSON.stringify(body),
            signal: controller.signal,
        });
        if (activeRequest !== controller) return;
        const result = await response.json();
        if (activeRequest !== controller) return;
        if (!response.ok) {
            showNotice(noticeId, result.error || "Something went wrong. Please try again.");
            return;
        }
        onResult(result);
    } catch (error) {
        if (error.name !== "AbortError" && activeRequest === controller) {
            showNotice(noticeId, "Could not reach the tutor. Check that the app is running and try again.");
        }
    } finally {
        if (activeRequest === controller) {
            buttons.forEach((button) => { button.disabled = false; });
            activeRequest = null;
        }
    }
}

async function upload(file) {
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 6 * 1024 * 1024) {
        showNotice("upload-status", "Choose a JPG, PNG or WebP image up to 6 MB.");
        return;
    }
    beginReview(file, "Uploaded photo");
    showNotice("review-note", "Reading your notebook…", true);
    await request("/api/photo", file, [get("inspect-button"), inputs.question, inputs.steps], (transcript) => {
        inputs.question.value = transcript.question;
        inputs.steps.value = transcript.steps.join("\n");
        showNotice("review-note", transcript.notes.join(" ") || (transcript.question ? "" : "Try a clearer photo or type the equations shown."));
    }, "review-note");
}

function appendEquation(list, text, label, style = "") {
    const line = document.createElement("li");
    const equation = document.createElement("code");
    const tag = document.createElement("span");
    line.className = style;
    equation.textContent = text;
    tag.textContent = label;
    tag.className = "line-tag";
    line.append(equation, tag);
    list.append(line);
}

function renderLesson() {
    const list = get("equations");
    const repairing = lesson.status === "repair";
    const solved = lesson.status === "solved";
    const practicing = Boolean(lesson.hint.practice);
    list.replaceChildren();
    appendEquation(list, lesson.question, "Question");
    lesson.steps.forEach((step, index) => {
        const revised = index === lesson.revisedIndex;
        const label = revised ? "Repaired step" : `Line ${index + 1}`;
        appendEquation(list, step, label, revised ? "repaired" : "");
    });
    if (repairing) appendEquation(list, lesson.flagged, `Line ${lesson.steps.length + 1} · Check this`, "flagged");
    get("coach-title").textContent = solved ? "You solved it" : practicing ? "Try a smaller example" : repairing ? "Let’s fix this line" : "Keep going";
    get("hint-text").textContent = lesson.hint.text;
    get("step-form").hidden = solved || practicing;
    get("practice-form").hidden = !practicing;
    get("more-hint").hidden = lesson.level >= 3;
    get("entry-label").textContent = repairing ? "Rewrite the highlighted line" : "Write your next line";
    get("practice-question").textContent = lesson.hint.practice || "";
}

get("review-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const question = inputs.question.value.trim();
    const steps = inputs.steps.value.split("\n").map((step) => step.trim()).filter(Boolean);
    showNotice("review-note");
    request("/api/inspect", { question, steps }, [get("inspect-button")], (result) => {
        if (result.status === "clarify") {
            const label = result.index === -1 ? "Original equation" : `Working line ${result.index + 1}`;
            showNotice("review-note", `${label}. ${result.message}`);
            (result.index === -1 ? inputs.question : inputs.steps).focus();
            return;
        }
        const repairing = result.status === "repair";
        lesson = {
            question,
            steps: repairing ? steps.slice(0, result.index) : steps,
            flagged: repairing ? steps[result.index] : "",
            status: result.status,
            hint: result.hint,
            level: 0,
            revisedIndex: -1,
        };
        inputs.entry.value = "";
        inputs.practice.value = "";
        showNotice("coach-status");
        renderLesson();
        showPhase("coach");
    }, "review-note");
});

function tutorAction(action, entry = "") {
    const previous = lesson.steps.at(-1) || lesson.question;
    const wasPracticing = Boolean(lesson.hint.practice);
    showNotice("coach-status");
    request("/api/coach", { previous, flagged: lesson.flagged, level: lesson.level, action, entry },
        [get("step-check"), get("more-hint"), get("practice-check"), get("skip-practice")], (result) => {
            if (result.outcome === "clarify") {
                showNotice("coach-status", result.message);
                inputs.entry.focus();
                return;
            }
            if (result.outcome === "accepted") {
                const repaired = lesson.status === "repair";
                if (repaired) lesson.revisedIndex = lesson.steps.length;
                lesson.steps.push(entry);
                Object.assign(lesson, { flagged: "", status: result.status, hint: result.hint, level: 0 });
                inputs.steps.value = lesson.steps.join("\n");
                inputs.entry.value = "";
                if (result.status !== "solved") {
                    showNotice("coach-status", repaired ? "Line repaired. The equation has the same solution again." : "That step works.", true);
                }
            } else {
                lesson.hint = result.hint;
                lesson.level = result.level;
                if (result.outcome === "practice-correct") {
                    showNotice("coach-status", "That’s right. Apply the same idea to your own problem.", true);
                } else if (action === "step") {
                    showNotice("coach-status", "This line changes the equation’s solution. Take another look.");
                }
            }
            renderLesson();
            if (lesson.hint.practice) {
                if (!wasPracticing) inputs.practice.value = "";
                inputs.practice.focus();
            } else if (lesson.status !== "solved") {
                inputs.entry.focus();
            } else {
                get("coach-title").setAttribute("tabindex", "-1");
                get("coach-title").focus();
            }
        }, "coach-status");
}

get("step-form").addEventListener("submit", (event) => {
    event.preventDefault();
    tutorAction("step", inputs.entry.value.trim());
});
get("practice-form").addEventListener("submit", (event) => {
    event.preventDefault();
    tutorAction("practice", inputs.practice.value.trim());
});
get("more-hint").addEventListener("click", () => tutorAction("hint"));
get("skip-practice").addEventListener("click", () => tutorAction("hint"));
get("edit").addEventListener("click", () => {
    activeRequest?.abort();
    activeRequest = null;
    ["step-check", "more-hint", "practice-check", "skip-practice"].forEach((id) => { get(id).disabled = false; });
    showNotice("review-note");
    showPhase("review");
});
get("reset").addEventListener("click", () => {
    activeRequest?.abort();
    activeRequest = null;
    setNotebook(null, "");
    lesson = null;
    ["step-check", "more-hint", "practice-check", "skip-practice"].forEach((id) => { get(id).disabled = false; });
    showNotice("upload-status");
    showPhase("start");
});

get("manual-entry").addEventListener("click", () => beginReview());
get("choose-photo").addEventListener("click", () => get("photo-input").click());
get("photo-input").addEventListener("change", (event) => {
    const [file] = event.target.files;
    event.target.value = "";
    upload(file);
});
document.querySelectorAll("[data-sample]").forEach((button) => {
    button.addEventListener("click", () => {
        const name = button.dataset.sample;
        beginReview(`/static/${name}.jpg`, "Illustrated sample", samples[name]);
    });
});
const dropZone = get("drop-zone");
dropZone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
});
dropZone.addEventListener("dragleave", (event) => {
    if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove("dragging");
});
dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
    upload(event.dataTransfer.files[0]);
});
