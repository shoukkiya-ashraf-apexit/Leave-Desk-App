// Loaded in <head> so the saved theme applies before the page is drawn.
const root = document.documentElement;
try {
  const saved = localStorage.getItem("theme");
  if (saved) root.dataset.theme = saved;
} catch { /* storage blocked: follow the system theme */ }

document.addEventListener("DOMContentLoaded", () => {
  document.querySelector("[data-theme-toggle]")?.addEventListener("click", () => {
    const current = root.dataset.theme ||
      (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    root.dataset.theme = current === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch { /* not saved */ }
  });

  document.querySelectorAll("[data-user]").forEach((button) =>
    button.addEventListener("click", () => {
      const form = document.querySelector(".login-form form");
      form.elements.username.value = button.dataset.user;
      form.elements.password.value = button.dataset.pass;
      form.requestSubmit();
    }));

  const form = document.getElementById("leave-form");
  if (form) setUpSummary(form);
});

// Live preview only. The server does the real checks in validate_request().
function setUpSummary(form) {
  const left = JSON.parse(form.dataset.left);
  const { start_date: start, end_date: end } = form.elements;
  const summary = form.querySelector(".summary");
  const note = summary.querySelector("[data-note]");
  summary.hidden = false;

  function update() {
    end.min = start.value;
    let days = 0;
    const type = form.elements.leave_type.value;
    const year = start.value.slice(0, 4);
    let text = "Pick your dates to see how many days you'll use.";
    let problem = false;
    if (start.value && end.value) {
      if (end.value < start.value) {
        text = "The last day is before the first day.";
        problem = true;
      } else if (end.value.slice(0, 4) !== year) {
        text = "Raise one request per calendar year.";
        problem = true;
      } else {
        const last = new Date(end.value);
        for (const d = new Date(start.value); d <= last; d.setUTCDate(d.getUTCDate() + 1)) {
          if (d.getUTCDay() % 6) days++;
        }
        const balance = left[year]?.[type];
        if (balance === undefined) {
          text = "Leave can only be raised for this year or next year.";
          problem = true;
        } else if (balance === null) {
          text = "Unpaid leave has no yearly limit.";
        } else if (days > balance) {
          text = `You only have ${balance} days of ${type.toLowerCase()} leave left for ${year}.`;
          problem = true;
        } else {
          text = `Leaves ${balance - days} days of ${type.toLowerCase()} leave for ${year}.`;
        }
      }
    }
    summary.querySelector("[data-days]").textContent = days;
    note.textContent = text;
    note.classList.toggle("problem", problem);
  }
  form.addEventListener("input", update);
  update();
}
