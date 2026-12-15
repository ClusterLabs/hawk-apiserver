"use strict";

async function loadCommands() {
    const container = document.getElementById("commands");
    const error = document.getElementById("commands-error");

    try {
        const response = await fetch(container.dataset.source, {
            headers: { Accept: "application/json" },
            cache: "no-store",
        });
        if (!response.ok) throw new Error(`Request failed (${response.status}).`);
        const commands = await response.json();
        if (!Array.isArray(commands) || !commands.every(command => typeof command === "string")) {
            throw new Error("Invalid command log response.");
        }
        const entries = document.createDocumentFragment();
        for (const command of commands.slice().reverse()) {
            const newline = command.indexOf("\n");
            const timestamp = /^# \d{4}-\d{2}-\d{2}T/.test(command) && newline >= 0;
            const pre = document.createElement("pre");
            const code = document.createElement("code");
            code.className = "crmsh";
            if (timestamp) code.title = command.slice(2, newline);
            code.textContent = timestamp ? command.slice(newline + 1) : command;
            pre.append(code);
            entries.append(pre);
        }
        container.replaceChildren(entries);
    } catch (cause) {
        error.textContent = `Unable to load command log. ${cause.message}`;
        error.hidden = false;
    } finally {
        container.setAttribute("aria-busy", "false");
    }
}

// Open the sidebar section containing the current page.
document.getElementById("monitoringMenu").classList.remove("in");
document.getElementById("troubleshootMenu").classList.add("in");
const link = document.querySelector(`a[href="${statusCIBBase()}/commands"]`);
link.setAttribute("aria-current", "page");
if (window.hawkBatch) window.hawkBatch.start();
loadCommands();
