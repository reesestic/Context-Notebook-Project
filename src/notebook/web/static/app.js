const root = document.documentElement;
document.querySelector(".theme")?.addEventListener("click", () => {
  const dark = root.dataset.theme
    ? root.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
  try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
});

// A link to a folded form opens it, however you get there
const openBox = (id) => {
  const box = id && document.getElementById(id);
  if (!box || box.tagName !== "DETAILS") return false;
  box.open = true;
  box.scrollIntoView({ block: "center" });
  box.querySelector("textarea, input:not([type=hidden]), select")?.focus({ preventScroll: true });
  return true;
};
document.addEventListener("click", (ev) => {
  const link = ev.target.closest("a[href^='#']");
  if (link && openBox(link.getAttribute("href").slice(1))) ev.preventDefault();
});
document.addEventListener("click", (ev) => {
  const box = ev.target.closest("[data-close]") && document.getElementById(ev.target.closest("[data-close]").dataset.close);
  if (box) { box.open = false; history.replaceState(null, "", location.pathname + location.search); }
});
addEventListener("hashchange", () => openBox(location.hash.slice(1)));
if (location.hash) openBox(location.hash.slice(1));

// The message at the bottom goes away by itself, unless something went wrong
const toast = document.querySelector("#toast");
if (toast) {
  const hide = () => toast.classList.add("gone");
  toast.querySelector(".x").addEventListener("click", hide);
  if (!toast.classList.contains("error")) {
    let timer = setTimeout(hide, toast.querySelector("form, a") ? 15000 : 6000); // longer when there is something to press
    for (const on of ["mouseenter", "focusin"]) toast.addEventListener(on, () => clearTimeout(timer));
    for (const off of ["mouseleave", "focusout"]) toast.addEventListener(off, () => (timer = setTimeout(hide, 2500)));
  }
}

// One help note at a time, closed by a click elsewhere or Escape
const closeHelp = (keep) => document.querySelectorAll("details.help[open]").forEach((d) => d !== keep && (d.open = false));
document.addEventListener("click", (ev) => closeHelp(ev.target.closest("details.help")));
document.addEventListener("keydown", (ev) => ev.key === "Escape" && closeHelp());

// The prompt carries the name of the project you picked, and changes with the AI you pick. Nothing else on the page does
const promptBox = document.querySelector("#prompt"), project = document.querySelector("#import-project");
if (promptBox) {
  const blank = promptBox.dataset.name;
  let text = promptBox.textContent;
  const fill = () => (promptBox.textContent = blank && project?.value
    ? text.replace(blank, () => project.selectedOptions[0].textContent) : text); // a function, so $ in a name is only a $
  project?.addEventListener("change", fill);
  document.querySelectorAll(".seg a[data-ai]").forEach((a) => a.addEventListener("click", (ev) => {
    const other = document.querySelector(`[data-prompt="${a.dataset.ai}"]`);
    if (!other) return;
    ev.preventDefault();
    document.querySelectorAll(".seg a").forEach((x) => x.removeAttribute("aria-current"));
    a.setAttribute("aria-current", "true");
    text = other.textContent;
    fill();
    const ai = document.querySelector("input[name=ai]"), file = document.querySelector("[data-file]");
    if (ai) ai.value = a.dataset.ai;
    if (file) file.textContent = a.dataset.ai === "claude" ? file.dataset.claude : file.dataset.other;
    document.querySelectorAll("[data-ai-name]").forEach((n) => (n.textContent = a.dataset.ai === "other" ? "your AI" : a.textContent));
  }));
  fill();
}

// Copy buttons
document.addEventListener("click", async (ev) => {
  const btn = ev.target.closest("[data-copy]");
  if (!btn) return;
  const first = btn.dataset.first && document.getElementById(btn.dataset.first);
  if (first && !first.value) { // the prompt needs a project's name in it
    btn.textContent = "Pick a project first";
    setTimeout(() => (btn.textContent = btn.dataset.label), 1800);
    btn.dataset.label ||= "Copy the prompt";
    first.focus();
    return;
  }
  const source = document.getElementById(btn.dataset.copy);
  const label = (btn.dataset.label ||= btn.textContent);
  try {
    await navigator.clipboard.writeText(source.textContent);
    btn.textContent = "Copied";
    if (btn.dataset.then) setTimeout(() => showStep(btn.dataset.then, "Prompt copied"), 900); // the next step is pasting its reply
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
      const box = el.querySelector("input, textarea");
      box.required = !el.hidden && el.dataset.needed === kind.value; // a decision needs its why, a deadline its date
      const mark = el.querySelector(".req");
      if (mark) mark.hidden = !box.required;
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
  const form = draft && document.querySelector(".toast.error") &&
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

// Review: one question at a time. 1 and 2 choose, L leaves it for later.
// Nothing can be decided before it is seen: after a page loads or a new question shows, every button that decides
// something on the page, and Decide later, stays faded and off for a moment, and key presses wait the same moment.
// Held keys never repeat. theme.js covers the instant before this script runs.
const asks = [...document.querySelectorAll(".ask-card")];
const typing = (el) => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));
const SETTLE = 800;
const DECIDES = ".choice, form[data-keep-scroll] button, .end form button, [data-later]";
let current = 0, ready = 0, waking = 0;
const settle = (ms = SETTLE) => {
  ready = performance.now() + ms;
  clearTimeout(waking);
  if (ms <= 0) { document.documentElement.classList.remove("settling"); return; }
  const off = [...document.querySelectorAll(DECIDES)].filter((b) => !b.disabled);
  off.forEach((b) => { b.disabled = true; b.dataset.settling = "1"; });
  waking = setTimeout(() => {
    document.documentElement.classList.remove("settling");
    document.querySelectorAll("[data-settling]").forEach((b) => { b.disabled = false; delete b.dataset.settling; });
  }, ms);
};
// The first hold only finishes the one theme.js began, so a script that arrives late never holds a page that is already awake
const firstHold = typeof window.notebookHeldUntil === "number" ? Math.min(SETTLE, window.notebookHeldUntil - performance.now()) : SETTLE;
const endTitle = () => document.querySelector(".end h2.ask:not([hidden])");
const look = (el) => { if (el) { el.tabIndex = -1; el.focus({ preventScroll: true }); } };
// Focus a button now, or once it wakes if it is held, unless the reader has put focus somewhere else by then.
// Only for a reader on the keyboard: a mouse or touch reader's next Space or Enter must not land on a button.
const regain = (el) => {
  if (!el) return;
  el.focus({ preventScroll: true });
  if (document.activeElement !== el) setTimeout(() => {
    if (!document.activeElement || document.activeElement === document.body) el.focus({ preventScroll: true });
  }, SETTLE + 20);
};
const showAsk = (i, focus, ms = SETTLE) => {
  current = i;
  const end = document.querySelector(".end[data-after]");
  asks.forEach((c, k) => c.classList.toggle("current", k === i));
  end?.classList.toggle("current", i >= asks.length);
  const title = end?.querySelector("[data-end-title]"), note = end?.querySelector("[data-later-note]"), again = end?.querySelector("[data-again]");
  if (title) title.hidden = i < asks.length;
  if (note) { note.hidden = i < asks.length; note.textContent = `${asks.length} left for later. They wait here.`; }
  if (again) again.hidden = i < asks.length;
  if (focus) { look(i < asks.length ? asks[i].querySelector(".ask") : title); scrollTo(0, 0); }
  settle(ms);
};
settle(firstHold);
addEventListener("pageshow", (ev) => { // coming back with the Back button
  if (!ev.persisted) return;
  settle();
  const was = document.activeElement; // a link left focused in the header would swallow the keys; a search box keeps what is typed
  if (asks.length && was?.closest(".top") && !typing(was)) look(current < asks.length ? asks[current].querySelector(".ask") : endTitle());
});
if (asks.length) {
  document.body.classList.add("focus");
  document.querySelectorAll("[data-later]").forEach((b) => {
    b.hidden = false;
    b.addEventListener("click", () => showAsk(current + 1, true));
  });
  document.querySelector("[data-again]")?.addEventListener("click", () => showAsk(0, true));
  showAsk(location.hash === "#drafts" ? asks.length : 0, false, firstHold); // a link to the drafts goes past the questions
}
document.addEventListener("keydown", (ev) => {
  if (ev.metaKey || ev.ctrlKey || ev.altKey || typing(ev.target) || ev.target.closest?.(".top")) return;
  const key = ev.key.toLowerCase(), card = asks[current];
  if (key === "n" && !ev.repeat && document.getElementById("add") && openBox("add")) { ev.preventDefault(); return; } // a new entry
  if (!card || !["1", "2", "l"].includes(key)) return;
  ev.preventDefault();
  if (ev.repeat || performance.now() < ready) return; // a held key, or a key pressed as the question appears, decides nothing
  if (key === "l") showAsk(current + 1, true);
  else card.querySelector(`[data-key="${key}"]`)?.click();
});

// Keep the reader's place after a decision, and the keyboard's place for a reader on the keyboard
let keyed = false;
addEventListener("keydown", () => (keyed = true), true);
addEventListener("pointerdown", () => (keyed = false), true);
try {
  const key = "scroll:" + location.pathname + location.search;
  document.querySelectorAll("form[data-keep-scroll]").forEach((f) =>
    f.addEventListener("submit", () => {
      const facts = [...document.querySelectorAll(".fact[id]")], here = facts.indexOf(f.closest(".fact"));
      const flow = f.querySelector("[name=workflow]")?.value;
      sessionStorage.setItem(key, JSON.stringify([scrollY, here >= 0 ? (facts[here + 1] || {}).id || "" : "", f.closest("details[id]")?.id || "",
        flow ? `${f.getAttribute("action")}|${flow}` : "", keyed]));
    }));
  const was = JSON.parse(sessionStorage.getItem(key) || "null");
  if (was) {
    sessionStorage.removeItem(key);
    const box = was[2] && document.getElementById(was[2]);
    if (box) box.open = true; // the list or menu you were in stays open
    const switched = was[3] && [...document.querySelectorAll("form.wf")].find((f) => `${f.getAttribute("action")}|${f.querySelector("[name=workflow]").value}` === was[3]);
    // on the keyboard: the same switch, or the next item in the list; never some other item's button
    const spot = was[4] !== true ? null : switched ? switched.querySelector(".switch") : was[1] ? document.getElementById(was[1])?.querySelector("summary, button") : null;
    if (asks.length && box && box.closest(".end")) { showAsk(asks.length, false, firstHold); scrollTo(0, was[0]); regain(spot); } // still at the end, in the list
    else if (asks.length) showAsk(0, true, firstHold); // the next question is the first one left
    else if (!box && endTitle()) look(endTitle());
    else { scrollTo(0, was[0]); regain(spot); }
  }
} catch (e) {}

// The timeline's one menu shows its choice at once
document.querySelectorAll("select[data-auto]").forEach((sel) => sel.addEventListener("change", () => sel.form.submit()));
document.querySelectorAll("[data-noscript]").forEach((el) => (el.hidden = true));

// Import: one step at a time. Back and forth keeps what was typed
function showStep(to, said) {
  const ask = document.querySelector("#ask.step"), paste = document.querySelector("#paste.step");
  if (!ask || !paste) return;
  ask.hidden = to !== "ask";
  paste.hidden = to !== "paste";
  const of = document.getElementById(`${to}-of`);
  if (of) of.textContent = of.textContent.split(" · ")[0] + (said ? ` · ${said}` : "");
  if (said !== undefined) (to === "paste" ? paste.querySelector("textarea") : ask.querySelector("select, .seg a"))?.focus();
}
if (document.querySelector("#ask.step") && document.querySelector("#paste.step")) {
  document.querySelectorAll("[data-show]").forEach((b) => {
    b.hidden = false;
    b.addEventListener("click", () => showStep(b.dataset.show, ""));
  });
  showStep("done" in document.querySelector("#ask.step").dataset ? "paste" : "ask");
}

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
    document.querySelector("#pick-note").hidden = !boxes.some((b) => b.checked && !b.closest(".pick").querySelector("[data-target]").value);
  };
  all.addEventListener("change", () => { boxes.forEach((b) => (b.checked = all.checked)); update(); });
  boxes.forEach((b) => b.addEventListener("change", update));
  picker.querySelectorAll("[data-target]").forEach((sel) =>
    sel.addEventListener("change", () => {
      const where = sel.closest(".where");
      where.querySelector("[data-name]").hidden = sel.value !== "";
      where.querySelector("[data-dest]").textContent = sel.selectedOptions[0].textContent;
      update();
    }));
  update();
}
