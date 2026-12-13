// The test page: capture, review, answer, save, and the capture log. No framework, no build.
//
// The review follows the rules in docs/SPEC.md: nothing is saved until "Save"; stated items
// start ticked; suggested items, new domains and new people start unticked and need a tick.

const $ = (id) => document.getElementById(id);
const TZ = Intl.DateTimeFormat().resolvedOptions().timeZone; // the user's, not the server's
const TIME_FIELDS = [
  ["due", "Due"], ["remind_at", "Remind"], ["starts_at", "Starts"],
  ["follow_up_at", "Follow up"], ["defer_until", "Not before"],
];
const NEW_TYPES = ["domain", "project", "stream", "task", "subtask"];
const UPDATE_LABEL = {
  complete: "Mark done", reschedule: "Reschedule", hand_over: "Hand over", add_note: "Add a note",
};

let tree = { nodes: [], people: [], contexts: [] };
let review = null; // the review on screen: { capture_id, proposal, flags, ticked, peopleTicked }

// --- talking to the API ---------------------------------------------------------------------

async function api(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(data && data.detail ? data.detail : response.statusText);
  return data;
}

function localNow() {
  // ISO 8601 with the browser's own UTC offset, so dates are resolved in the user's day.
  const now = new Date();
  const offset = -now.getTimezoneOffset();
  const sign = offset >= 0 ? "+" : "-";
  const pad = (n) => String(Math.floor(Math.abs(n))).padStart(2, "0");
  const local = new Date(now.getTime() + offset * 60000).toISOString().slice(0, 19);
  return `${local}${sign}${pad(offset / 60)}:${pad(offset % 60)}`;
}

async function busy(message, work) {
  $("status").textContent = message;
  document.querySelectorAll("button").forEach((b) => (b.dataset.wasDisabled = b.disabled));
  document.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    await work();
    $("status").textContent = "";
  } catch (error) {
    $("status").textContent = `Not done: ${error.message}`;
  } finally {
    document.querySelectorAll("button").forEach((b) => (b.disabled = b.dataset.wasDisabled === "true"));
  }
}

// --- capture and answers --------------------------------------------------------------------

async function propose() {
  const text = $("text").value.trim();
  if (!text) return;
  await busy("Working on it. With a language model this takes 10 to 40 seconds.", async () => {
    show(await api("POST", "/capture", { text, now: localNow(), tz: TZ }));
    refreshLog();
  });
}

async function sendAnswers() {
  const answers = {};
  document.querySelectorAll("#questions input").forEach((input) => {
    if (input.value.trim()) answers[input.dataset.key] = input.value.trim();
  });
  if (!Object.keys(answers).length) return;
  await busy("Revising with your answers.", async () => {
    show(await api("POST", `/capture/${review.capture_id}/answer`, { answers }));
  });
}

async function save() {
  const kept = review.proposal.items.filter((item) => review.ticked[item.ref]);
  const people = (review.proposal.new_people || []).filter((p) => review.peopleTicked[p.ref]);
  const updates = kept.some((item) => item.action in UPDATE_LABEL);
  const acted = ["capture", "update"].includes(review.proposal.intent);
  const proposal = {
    intent: acted ? (updates ? "update" : "capture") : review.proposal.intent,
    items: kept.map(clean),
    clarifications: [],
    new_people: people,
  };
  await busy("Saving.", async () => {
    const result = await api("POST", `/capture/${review.capture_id}/commit`, { proposal });
    await loadTree();
    const lines = kept.map((item) => `${describe(item)} → ${pathOf(result.saved[item.ref])}`);
    $("saved").hidden = false;
    $("saved").innerHTML = "";
    $("saved").append(el("h2", {}, "Saved"), list(lines.length ? lines : ["Nothing was ticked."]));
    review = null;
    $("review").hidden = true;
    $("text").value = "";
    refreshLog();
    refreshScheduled();
  });
}

function clean(item) {
  const out = {};
  for (const [key, value] of Object.entries(item)) {
    if (value !== "" && value !== null && value !== undefined) out[key] = value;
  }
  return out;
}

// --- showing a review -----------------------------------------------------------------------

function show(data) {
  const previous = review;
  review = {
    capture_id: data.capture_id,
    proposal: data.proposal,
    flags: data.flags,
    ticked: {},
    peopleTicked: {},
  };
  for (const item of data.proposal.items) {
    const confirm = data.flags.some((f) => f.ref === item.ref && f.code === "needs_confirmation");
    const kept = previous && previous.capture_id === data.capture_id ? previous.ticked[item.ref] : undefined;
    review.ticked[item.ref] = kept !== undefined ? kept : !item.is_suggested && !confirm;
  }
  $("saved").hidden = true;
  $("review").hidden = false;
  $("intent").textContent = data.proposal.intent;
  $("unsupported").hidden = data.supported;
  $("unsupported").textContent = data.supported ? "" :
    `This reads as a ${data.proposal.intent}. The prototype does not act on it yet.`;
  showQuestions(data.proposal.clarifications || [], data.answers || {});
  showPeople(data.proposal.new_people || []);
  showItems();
  $("general-flags").textContent = data.flags.filter((f) => !f.ref).map((f) => f.message).join(" ");
}

function showQuestions(questions, answered) {
  $("questions-box").hidden = !questions.length;
  $("questions").innerHTML = "";
  questions.forEach((q, index) => {
    const key = q.ref || `q${index + 1}`;
    const input = el("input", { type: "text", placeholder: "Your answer", value: answered[key] || "" });
    input.dataset.key = key;
    $("questions").append(el("label", { class: "question" }, q.question, input));
  });
}

function showPeople(people) {
  $("people-box").hidden = !people.length;
  $("people").innerHTML = "";
  for (const person of people) {
    const box = checkbox(review.peopleTicked[person.ref], (on) => (review.peopleTicked[person.ref] = on));
    const name = el("input", { type: "text", value: person.name });
    name.oninput = () => (person.name = name.value);
    $("people").append(el("div", { class: "card row" }, box, name));
  }
}

function showItems() {
  $("items").innerHTML = "";
  $("items-heading").hidden = !review.proposal.items.length;
  $("save").textContent = review.proposal.items.length ? "Save ticked items" : "Close";
  for (const item of review.proposal.items) $("items").append(itemCard(item));
}

function itemCard(item) {
  const card = el("div", { class: "card" + (item.is_suggested ? " suggested" : "") });
  const box = checkbox(review.ticked[item.ref], (on) => (review.ticked[item.ref] = on));
  const head = el("div", { class: "row" }, box, el("strong", {}, headline(item)));
  if (item.is_suggested) head.append(el("span", { class: "badge" }, "suggested"));
  card.append(head);
  if (item.source_span) card.append(el("p", { class: "quote" }, `“${item.source_span}”`));

  if (item.action === "create") {
    const type = select(NEW_TYPES.map((t) => [t, t]), item.type, (value) => setType(item, value));
    card.append(field("Type", type), field("Title", textInput(item, "title")));
    card.append(field("Under", parentSelect(item)));
    if (item.type === "project") card.append(field("Outcome", textInput(item, "outcome")));
  } else if (item.action === "link_existing") {
    card.append(el("p", {}, `Move “${pathOf(item.existing_id)}”`), field("Under", parentSelect(item)));
  } else if (item.action === "duplicate_of") {
    card.append(el("p", { class: "muted" }, `Already there: ${pathOf(item.existing_id)}. Nothing is saved.`));
  } else {
    card.append(el("p", {}, `${UPDATE_LABEL[item.action]}: ${pathOf(item.target_id)}`));
  }

  if (item.action === "hand_over") card.append(field("Waiting on", personSelect(item)));
  if (item.action === "add_note" || item.action === "create") card.append(field("Notes", textInput(item, "notes")));
  if (item.action === "create" || item.action === "reschedule" || item.action === "hand_over") {
    const allowed = TIME_FIELDS.filter(([name]) =>
      (item.action !== "hand_over" || name === "follow_up_at") &&
      (item.action !== "create" || !["domain", "stream"].includes(item.type)) &&
      (item.type !== "project" || name === "due"));
    for (const [name, label] of allowed.filter(([name]) => item[name] !== undefined)) {
      card.append(field(label, textInput(item, name, "YYYY-MM-DD or YYYY-MM-DDTHH:MM")));
    }
    const more = allowed.filter(([name]) => item[name] === undefined);
    if (more.length) {
      card.append(field("", select([["", "Add a date…"], ...more], "", (name) => {
        item[name] = "";
        showItems();
      })));
    }
  }
  if (item.repeat) card.append(el("p", { class: "muted" }, `Repeats: ${item.repeat}`));
  if (item.waiting_on || item.waiting_on_ref) {
    if (item.action === "create") card.append(el("p", { class: "muted" }, `Waiting on ${personName(item)}`));
  }
  for (const flag of review.flags.filter((f) => f.ref === item.ref)) {
    card.append(el("p", { class: "flag" }, flag.message));
  }
  return card;
}

function headline(item) {
  if (item.action === "create") return `New ${item.type}`;
  if (item.action === "link_existing") return "Move an existing item";
  if (item.action === "duplicate_of") return "Already exists";
  return UPDATE_LABEL[item.action];
}

function describe(item) {
  return item.title || `${UPDATE_LABEL[item.action] || item.action}: ${pathOf(item.target_id || item.existing_id)}`;
}

function setType(item, type) {
  item.type = type;
  if (type === "project") item.gtd_bucket = "project";
  else if (type === "domain" || type === "stream") delete item.gtd_bucket;
  else if (!item.gtd_bucket || item.gtd_bucket === "project") item.gtd_bucket = "next_action";
  if (type !== "project") delete item.outcome;
  showItems();
}

function parentSelect(item) {
  const options = [["", "(top level: a domain)"]];
  for (const node of tree.nodes) {
    if (node.status === "open" && node.type !== "subtask") options.push([node.id, node.path]);
  }
  for (const other of review.proposal.items) {
    if (other.action === "create" && other.ref !== item.ref) {
      options.push([`ref:${other.ref}`, `(new) ${other.title}`]);
    }
  }
  const current = item.parent_ref ? `ref:${item.parent_ref}` : item.parent_id || "";
  return select(options, current, (value) => {
    delete item.parent_id;
    delete item.parent_ref;
    if (value.startsWith("ref:")) item.parent_ref = value.slice(4);
    else if (value) item.parent_id = value;
  });
}

function personSelect(item) {
  const options = tree.people.map((p) => [p.id, p.name]);
  for (const p of review.proposal.new_people || []) options.push([`ref:${p.ref}`, `(new) ${p.name}`]);
  const current = item.waiting_on_ref ? `ref:${item.waiting_on_ref}` : item.waiting_on || "";
  return select(options, current, (value) => {
    delete item.waiting_on;
    delete item.waiting_on_ref;
    if (value.startsWith("ref:")) item.waiting_on_ref = value.slice(4);
    else item.waiting_on = value;
  });
}

function personName(item) {
  if (item.waiting_on) return (tree.people.find((p) => p.id === item.waiting_on) || {}).name || item.waiting_on;
  const p = (review.proposal.new_people || []).find((n) => n.ref === item.waiting_on_ref);
  return p ? `${p.name} (new)` : item.waiting_on_ref;
}

function pathOf(id) {
  const node = tree.nodes.find((n) => n.id === id);
  return node ? node.path : id;
}

// --- side panels ----------------------------------------------------------------------------

async function loadTree() {
  tree = await api("GET", "/tree");
  $("tree").innerHTML = "";
  for (const node of tree.nodes) {
    const depth = node.path.split(" > ").length - 1;
    const line = el("li", { class: `status-${node.status}` }, `${node.title}`);
    line.style.paddingLeft = `${depth}em`;
    line.title = `${node.id} · ${node.type}${node.due ? " · due " + node.due : ""}`;
    $("tree").append(line);
  }
}

async function refreshLog() {
  const captures = await api("GET", "/captures?limit=10");
  $("log").innerHTML = "";
  for (const capture of captures) {
    const summary = capture.saved ? summarize(capture.changes) : "not saved";
    const line = el("li", { class: "link" }, `${capture.raw_text.slice(0, 60)} `, el("span", { class: "muted" }, summary));
    line.onclick = () => showCapture(capture.id);
    $("log").append(line);
  }
}

function summarize(changes) {
  const count = (kind) => changes.filter((c) => c.change === kind).length;
  const parts = [["kept", count("kept")], ["edited", count("edited")], ["removed", count("removed")]];
  return parts.filter(([, n]) => n).map(([kind, n]) => `${n} ${kind}`).join(", ") || "nothing kept";
}

async function showCapture(id) {
  const capture = await api("GET", `/captures/${id}`);
  const r = capture.record;
  $("log-detail").hidden = false;
  $("log-detail").textContent = JSON.stringify(
    { changes: capture.changes, shown: r.model_output, saved: r.final_output, answers: r.answers }, null, 2);
}

async function refreshScheduled() {
  const entries = await api("GET", "/scheduled");
  $("scheduled").innerHTML = "";
  const soon = entries.filter((e) => new Date(e.at) > new Date()).slice(0, 8);
  for (const entry of soon) {
    const when = new Date(entry.at).toLocaleString();
    $("scheduled").append(el("li", {}, `${when} · ${entry.kind.replace("_", " ")} · ${entry.title}`));
  }
  if (!soon.length) $("scheduled").append(el("li", { class: "muted" }, "Nothing scheduled."));
  notifyDue(entries);
}

function notifyDue(entries) {
  // The log scheduler only records times; this page turns the ones that have come into
  // browser notifications, once each.
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  const shown = new Set(JSON.parse(localStorage.getItem("sahai-notified") || "[]"));
  for (const entry of entries) {
    const key = `${entry.node_id}|${entry.at}|${entry.kind}`;
    const age = Date.now() - new Date(entry.at).getTime();
    if (age >= 0 && age < 6 * 3600 * 1000 && !shown.has(key)) {
      new Notification(`${entry.kind.replace("_", " ")}: ${entry.title}`);
      shown.add(key);
    }
  }
  localStorage.setItem("sahai-notified", JSON.stringify([...shown]));
}

// --- the microphone -------------------------------------------------------------------------

function setUpMic() {
  // The check for on-device speech runs on the first press, not on load: in some browsers
  // (headless Chromium without a speech pack) the check itself takes the page down.
  const mic = $("mic");
  if (!Speech.supported()) {
    mic.title = "This browser cannot recognise speech on this device. Type instead.";
    $("mic-status").textContent = "Mic off: no on-device speech in this browser. Type instead.";
    return;
  }
  mic.disabled = false;
  let listening = null;
  mic.onclick = async () => {
    if (listening) return listening.stop();
    const found = await Speech.localLanguage().catch(() => ({ state: "none" }));
    if (found.state === "downloadable" || found.state === "downloading") {
      $("mic-status").textContent = `Downloading the ${found.lang} speech pack to this device…`;
      const ok = await Speech.install(found.lang).catch(() => false);
      $("mic-status").textContent = ok ? "Speech pack installed. Press Mic again." :
        "The speech pack could not be installed. Type instead.";
      return;
    }
    if (found.state !== "available") {
      mic.disabled = true;
      $("mic-status").textContent = "Mic off: this browser has no on-device speech for English. " +
        "Cloud recognition stays off so your words stay on the machine. Type instead.";
      return;
    }
    mic.textContent = "Stop";
    $("mic-status").textContent = `Listening on this device (${found.lang})`;
    listening = Speech.listen(found.lang,
      (text) => ($("text").value = ($("text").value + " " + text).trim()),
      () => { listening = null; mic.textContent = "Mic"; $("mic-status").textContent = ""; },
      (error) => ($("mic-status").textContent = `Mic error: ${error}`));
  };
}

// --- small DOM helpers ----------------------------------------------------------------------

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key === "value") node.value = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) node.append(child);
  return node;
}

function checkbox(on, onChange) {
  const box = el("input", { type: "checkbox" });
  box.checked = !!on;
  box.onchange = () => onChange(box.checked);
  return box;
}

function select(options, current, onChange) {
  const node = el("select", {});
  for (const [value, label] of options) node.append(el("option", { value }, label));
  node.value = current;
  node.onchange = () => onChange(node.value);
  return node;
}

function textInput(item, name, placeholder = "") {
  const input = el("input", { type: "text", value: item[name] || "", placeholder });
  input.oninput = () => (item[name] = input.value.trim());
  return input;
}

function field(label, control) {
  return el("label", { class: "field" }, el("span", {}, label), control);
}

function list(lines) {
  const ul = el("ul", { class: "plain" });
  for (const line of lines) ul.append(el("li", {}, line));
  return ul;
}

// --- start ----------------------------------------------------------------------------------

$("propose").onclick = propose;
$("send-answers").onclick = sendAnswers;
$("save").onclick = save;
$("discard").onclick = () => { review = null; $("review").hidden = true; };
$("text").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) propose(); });
$("notify").onclick = async () => {
  if ("Notification" in window) await Notification.requestPermission();
  $("notify").hidden = Notification.permission === "granted";
};
if ("Notification" in window && Notification.permission === "granted") $("notify").hidden = true;

loadTree().then(refreshLog).then(refreshScheduled);
setUpMic();
setInterval(refreshScheduled, 30000);
