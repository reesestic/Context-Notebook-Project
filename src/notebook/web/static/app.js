const root = document.documentElement;
document.querySelector(".theme")?.addEventListener("click", () => {
  const dark = root.dataset.theme
    ? root.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
  try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
});

// Links that open a folded form further down
document.addEventListener("click", (ev) => {
  const link = ev.target.closest("[data-open], a[href='#new']");
  if (!link) return;
  const box = document.getElementById(link.dataset.open || "new");
  if (box) { box.open = true; box.querySelector("input:not([type=hidden]), select, textarea")?.focus(); }
});

// Copy buttons
document.addEventListener("click", async (ev) => {
  const btn = ev.target.closest("[data-copy]");
  if (!btn) return;
  const source = document.getElementById(btn.dataset.copy);
  try {
    await navigator.clipboard.writeText(source.textContent);
    btn.textContent = "Copied";
  } catch (e) {
    const range = document.createRange();
    range.selectNodeContents(source);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    btn.textContent = "Selected";
  }
  setTimeout(() => (btn.textContent = "Copy"), 1600);
});

// Only show the fields a kind of entry needs
const kind = document.querySelector("#entry-kind");
if (kind) {
  const show = () => {
    for (const el of document.querySelectorAll("[data-for]")) {
      el.hidden = !el.dataset.for.split(" ").includes(kind.value);
    }
  };
  kind.addEventListener("change", show);
  show();
}

// Step editor: add, remove, move
const list = document.querySelector("#steps");
if (list) {
  const renumber = () => list.querySelectorAll(".num").forEach((n, i) => (n.textContent = i + 1));
  document.querySelector("#add-step").addEventListener("click", () => {
    const row = list.lastElementChild.cloneNode(true);
    row.querySelectorAll("textarea").forEach((t) => (t.value = ""));
    list.append(row);
    renumber();
    row.querySelector("textarea").focus();
  });
  list.addEventListener("click", (ev) => {
    const row = ev.target.closest(".editstep");
    const act = ev.target.dataset.act;
    if (!act) return;
    if (act === "up" && row.previousElementSibling) row.previousElementSibling.before(row);
    if (act === "down" && row.nextElementSibling) row.nextElementSibling.after(row);
    if (act === "remove" && list.children.length > 1) row.remove();
    renumber();
  });
  renumber();
}

// Keep the reader's place after a decision on the review page
try {
  const key = "scroll:" + location.pathname + location.search;
  document.querySelectorAll("form[data-keep-scroll]").forEach((f) =>
    f.addEventListener("submit", () => sessionStorage.setItem(key, scrollY)));
  const y = sessionStorage.getItem(key);
  if (y) { sessionStorage.removeItem(key); scrollTo(0, +y); }
} catch (e) {}
