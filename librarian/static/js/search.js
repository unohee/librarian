// Librarian — search shortcut and theme toggle

document.addEventListener("DOMContentLoaded", () => {
    // Press "/" to focus the search input (unless we're already typing).
    document.addEventListener("keydown", (e) => {
        if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
            e.preventDefault();
            const input = document.getElementById("search-input");
            if (input) input.focus();
        }
    });
});

function toggleTheme() {
    const html = document.documentElement;
    const current = html.getAttribute("data-theme");
    const next = current === "dark" ? "light" : "dark";
    html.setAttribute("data-theme", next);
    localStorage.setItem("librarian-theme", next);
}

// Restore the saved theme before the page renders.
(function () {
    const saved = localStorage.getItem("librarian-theme");
    if (saved) {
        document.documentElement.setAttribute("data-theme", saved);
    }
})();
