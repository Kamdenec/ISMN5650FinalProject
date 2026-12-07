// Client-side behavior. JavaScript never calls Google; it only validates input and improves UX.
document.addEventListener("DOMContentLoaded", () => {
  // 1. Validate the search form before it is sent to Flask (server validates again).
  const form = document.getElementById("search-form");
  const input = document.getElementById("query");
  const errorEl = document.getElementById("search-error");

  if (form) {
    form.addEventListener("submit", (event) => {
      const value = input.value.trim();
      let message = "";
      if (value.length < 2) message = "Please enter at least 2 characters.";
      else if (value.length > 100) message = "Please keep it under 100 characters.";

      if (message) {
        event.preventDefault();
        errorEl.textContent = message;
        errorEl.hidden = false;
        input.classList.add("invalid");
        input.focus();
      } else {
        errorEl.hidden = true;
        input.classList.remove("invalid");
        form.querySelector("button").textContent = "Searching…";
      }
    });
    input.addEventListener("input", () => {
      errorEl.hidden = true;
      input.classList.remove("invalid");
    });
  }

  // 2. Confirm before destructive actions.
  document.querySelectorAll("form[data-confirm]").forEach((f) => {
    f.addEventListener("submit", (event) => {
      if (!window.confirm(f.dataset.confirm)) event.preventDefault();
    });
  });

  // 3. Show a loading state while Flask talks to Google.
  document.querySelectorAll("form[data-loading]").forEach((f) => {
    f.addEventListener("submit", () => {
      const btn = f.querySelector("button");
      btn.textContent = f.dataset.loading;
      btn.disabled = true;
      // Disabled buttons are not submitted, but the form still is.
    });
  });
});
