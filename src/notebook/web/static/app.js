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
  if (!box) return;
  ev.preventDefault();
  box.open = true;
  box.scrollIntoView({ block: "center" });
  box.querySelector("select, input:not([type=hidden]), textarea")?.focus({ preventScroll: true });
});

// Copy buttons
document.addEventListener("click", async (ev) => {
  const btn = ev.target.closest("[data-copy]");
  if (!btn) return;
  const source = document.getElementById(btn.dataset.copy);
  const label = (btn.dataset.label ||= btn.textContent);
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
  setTimeout(() => (btn.textContent = label), 1600);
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
    row.querySelectorAll("textarea, input").forEach((t) => (t.value = ""));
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

// One click, one submit. And if the server says no, what was typed comes back.
document.addEventListener("submit", (ev) => {
  const form = ev.target;
  if (form.dataset.sent) { ev.preventDefault(); return; }
  form.dataset.sent = "1";
  setTimeout(() => delete form.dataset.sent, 3000); // pressing Stop must not leave the form dead
  try {
    const fields = [...new FormData(form)].filter(([, v]) => typeof v === "string" && v.length < 20000);
    sessionStorage.setItem("draft", JSON.stringify({ action: form.getAttribute("action"), fields }));
  } catch (e) {}
});
addEventListener("pageshow", () => document.querySelectorAll("form").forEach((f) => delete f.dataset.sent));
try {
  const draft = JSON.parse(sessionStorage.getItem("draft") || "null");
  sessionStorage.removeItem("draft");
  const form = draft && document.querySelector(".flash.error") &&
    [...document.forms].find((f) => f.getAttribute("action") === draft.action && f.querySelector("textarea, input:not([type=hidden])"));
  if (form) {
    const wanted = draft.fields.filter(([k]) => k === "step_do").length;
    while (list && wanted && list.children.length < wanted) document.querySelector("#add-step").click();
    while (list && wanted && list.children.length > wanted) list.lastElementChild.remove();
    const seen = {};
    for (const [name, value] of draft.fields) {
      const boxes = [...form.querySelectorAll(`[name="${CSS.escape(name)}"]`)].filter((el) => el.type !== "file");
      const box = boxes[(seen[name] = (seen[name] ?? -1) + 1)];
      if (box && (value || name.startsWith("step_"))) { // never blank a box the server filled
        box.value = value; box.dispatchEvent(new Event("change", { bubbles: true })); }
    }
    for (let el = form.parentElement; el; el = el.parentElement) if (el.tagName === "DETAILS") el.open = true;
  }
} catch (e) {}

// Keep the reader's place after a decision on the review page
try {
  const key = "scroll:" + location.pathname + location.search;
  document.querySelectorAll("form[data-keep-scroll]").forEach((f) =>
    f.addEventListener("submit", () => sessionStorage.setItem(key, scrollY)));
  const y = sessionStorage.getItem(key);
  if (y) { sessionStorage.removeItem(key); scrollTo(0, +y); }
} catch (e) {}

// Picking projects to import
const picker = document.querySelector("#picker");
if (picker) {
  const boxes = [...picker.querySelectorAll("input[name^=pick_]")];
  const all = picker.querySelector("#pick-all"), go = picker.querySelector("#pick-go");
  const update = () => {
    const n = boxes.filter((b) => b.checked).length;
    all.checked = n === boxes.length;
    all.indeterminate = n > 0 && n < boxes.length;
    go.disabled = n === 0;
    go.textContent = n ? `Import ${n} project${n === 1 ? "" : "s"}` : "Pick at least one";
    boxes.forEach((b) => b.closest(".pick").classList.toggle("off", !b.checked));
  };
  all.addEventListener("change", () => { boxes.forEach((b) => (b.checked = all.checked)); update(); });
  boxes.forEach((b) => b.addEventListener("change", update));
  picker.querySelectorAll("[data-target]").forEach((sel) =>
    sel.addEventListener("change", () => (sel.closest(".where").querySelector("[data-name]").hidden = sel.value !== "")));
  update();
}
