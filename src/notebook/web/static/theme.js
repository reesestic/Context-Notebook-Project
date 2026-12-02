// Runs before paint, so the page does not flash the wrong theme.
try {
  const saved = localStorage.getItem("theme");
  if (saved) document.documentElement.dataset.theme = saved;
} catch (e) {}
// Nothing on a new page can be decided before it is seen. app.js holds the deciding buttons for a moment once it runs;
// this covers the instant before it does, and ends on its own if app.js never runs.
window.notebookHeldUntil = performance.now() + 800;
document.documentElement.classList.add("settling");
setTimeout(() => document.documentElement.classList.remove("settling"), 800);
