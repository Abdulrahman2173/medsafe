import { toggle, summary, isEmergency, dir, canSendTranscript, STRINGS } from "./logic.js";
import { Api } from "./api.js";
import { ICONS } from "./icons.js";

const cfg = window.MEDSAFE_CONFIG || { apiBase: "http://localhost:8000" };
const $ = (s) => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined && v !== false) k.startsWith("on") ? e.addEventListener(k.slice(2), v) : e.setAttribute(k, v);
  kids.flat().forEach((c) => e.append(c));
  return e;
};
const st = { lang: localStorage.getItem("lang") || "ar", mode: localStorage.getItem("mode") || "setup", selected: [], buttons: [], guidance: "", session: null };
const t = (k) => STRINGS[st.lang][k];
const root = $("#app");

function render(...nodes) {
  document.documentElement.lang = st.lang;
  document.documentElement.dir = dir(st.lang);
  root.replaceChildren(...nodes);
  const h = root.querySelector("h1,h2");
  if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
}
const toggleLang = () => el("button", { class: "ghost", onclick: () => { st.lang = st.lang === "ar" ? "en" : "ar"; localStorage.setItem("lang", st.lang); route(); }, "aria-label": "Language / اللغة" }, st.lang === "ar" ? "English" : "العربية");
const err = (e) => el("p", { role: "alert", class: "err" }, e.status ? `${e.message}` : t("offline"));

function route() { ({ setup, patient: patientWelcome, staff: staffLogin, staffdash: staffDash }[st.mode] || setup)(); }

// ---------- device setup / mode ----------
function setup() {
  const tok = el("input", { id: "tok", type: "password", autocomplete: "off", "aria-label": "Device token", value: localStorage.getItem("deviceToken") || "" });
  render(el("main", {}, el("h1", {}, "MedSafe Access Counter"),
    el("p", {}, "Device token (from your pharmacy dashboard) / رمز الجهاز"), tok,
    el("div", { class: "row" },
      el("button", { class: "big", onclick: () => { localStorage.setItem("deviceToken", tok.value.trim()); localStorage.setItem("mode", "patient"); st.mode = "patient"; route(); } }, "Patient screen / شاشة المريض"),
      el("button", { class: "big alt", onclick: () => { st.mode = "staff"; localStorage.setItem("mode", "staff"); route(); } }, "Staff / الموظف")), toggleLang()));
}

// ---------- patient ----------
async function patientWelcome() {
  st.selected = []; st.session = null;
  render(el("main", {}, el("h1", {}, t("language")),
    el("div", { class: "row" }, ...["ar", "en"].map((l) => el("button", { class: "big", onclick: async () => { st.lang = l; localStorage.setItem("lang", l); await startSession(); } }, l === "ar" ? "العربية" : "English")))));
}
async function startSession() {
  const api = new Api(cfg.apiBase, localStorage.getItem("deviceToken"));
  try {
    const b = await api.buttons();
    st.buttons = b.buttons; st.guidance = b.emergency_guidance;
    st.session = await api.open(st.lang);
    st.api = api;
    consentScreen();
  } catch (e) { render(el("main", {}, el("h1", {}, "MedSafe Access"), err(e), el("button", { class: "big", onclick: patientWelcome }, t("startOver")))); }
}
function consentScreen() {
  render(el("main", {}, el("h1", {}, t("welcome")), el("p", { class: "lead" }, t("help")), el("p", {}, t("consent")),
    el("div", { class: "row" },
      el("button", { class: "big", onclick: async () => { await st.api.consent(st.session.id, false).catch(() => {}); selection(); } }, t("no")),
      el("button", { class: "big alt", onclick: async () => { await st.api.consent(st.session.id, true).catch(() => {}); selection(); } }, t("yes"))), toggleLang()));
}
function selection() {
  const grid = el("div", { class: "grid", role: "group", "aria-label": t("help") }, st.buttons.map((b) => {
    const on = st.selected.includes(b.key);
    return el("button", { class: "tile" + (on ? " on" : ""), "aria-pressed": String(on), onclick: () => { st.selected = toggle(st.selected, b.key); selection(); } },
      (() => { const i = el("span", { class: "ico", "aria-hidden": "true" }); i.innerHTML = ICONS[b.icon] || ""; return i; })(), el("span", { class: "lbl" }, b[st.lang]), on ? el("span", { class: "tick", "aria-hidden": "true" }, "✔ ") : "");
  }));
  render(el("main", {}, el("h1", {}, t("help")), el("p", { class: "note" }, t("notice")), grid,
    el("div", { class: "bar" }, el("button", { class: "big", disabled: st.selected.length ? null : "disabled", onclick: summaryScreen }, t("confirm")),
      el("button", { class: "big alt", onclick: () => { st.selected = []; selection(); } }, t("startOver")),
      el("button", { class: "big warn", onclick: async () => { await st.api.assist(st.session.id).catch(() => {}); waitScreen(true); } }, t("staff")))));
  const first = root.querySelector(".tile.on"); // keep keyboard flow
}
function summaryScreen() {
  const items = summary(st.selected, st.buttons, st.lang);
  render(el("main", {}, el("h1", {}, t("selected")), el("ul", { class: "sum" }, items.length ? items.map((i) => el("li", {}, i)) : el("li", {}, t("none"))),
    el("div", { class: "bar" },
      el("button", { class: "big", onclick: async () => { try { await st.api.request(st.session.id, st.selected); waitScreen(isEmergency(st.selected)); } catch (e) { root.append(err(e)); } } }, t("confirm")),
      el("button", { class: "big alt", onclick: selection }, t("edit")), el("button", { class: "big", onclick: () => { st.selected = []; selection(); } }, t("startOver")))));
}
async function waitScreen(emerg) {
  const box = el("div", { id: "replies", "aria-live": "polite" });
  const emergBox = emerg ? el("div", { class: "emerg", role: "alert" }, el("strong", {}, "" + t("emergency")), el("p", {}, st.guidance)) : "";
  render(el("main", {}, el("h1", {}, t("sent")), emergBox, el("h2", {}, t("reply")), box,
    el("div", { class: "bar" }, el("button", { class: "big", onclick: async () => { await st.api.close(st.session.id).catch(() => {}); patientWelcome(); } }, t("done")))));
  const seen = new Set();
  const show = (m) => { if (m.sender !== "staff" || !m.text || seen.has(m.id)) return; seen.add(m.id); const card = el("div", { class: "reply" }, el("p", {}, m.text),
      el("button", { onclick: () => speak(m.text) }, "🔊 " + t("hear"))); if (m.notice) card.append(el("small", {}, m.notice)); box.append(card); };
  try { (await st.api.get(st.session.id)).messages.forEach(show); } catch (e) { box.append(err(e)); }
  st.ws && st.ws.close(); st.replyPoll && clearInterval(st.replyPoll);
  // polling fallback: the reply still arrives if the WebSocket is blocked by a proxy
  st.replyPoll = setInterval(async () => { try { (await st.api.get(st.session.id)).messages.forEach(show); } catch {} }, 5000);
  st.ws = st.api.socket(st.session.id, { device_token: localStorage.getItem("deviceToken") }, (ev) => { if (ev.type === "message") show(ev.message); });
}
function speak(text) {
  if (!("speechSynthesis" in window)) return alert("Text-to-speech is not supported on this device / غير مدعوم على هذا الجهاز");
  const u = new SpeechSynthesisUtterance(text); u.lang = /[\u0600-\u06FF]/.test(text) ? "ar" : "en"; speechSynthesis.cancel(); speechSynthesis.speak(u);
}

// ---------- staff ----------
function staffLogin() {
  const email = el("input", { type: "email", autocomplete: "username", "aria-label": "Email" });
  const pw = el("input", { type: "password", autocomplete: "current-password", "aria-label": "Password" });
  const out = el("div");
  render(el("main", {}, el("h1", {}, "Staff sign in / دخول الموظف"), email, pw,
    el("button", { class: "big", onclick: async () => { try { const r = await new Api(cfg.apiBase).login(email.value, pw.value); st.staffApi = new Api(cfg.apiBase, null, r.access_token); st.mode = "staffdash"; staffDash(); } catch (e) { out.replaceChildren(err(e)); } } }, "OK"), out,
    el("button", { class: "ghost", onclick: () => { st.mode = "setup"; localStorage.setItem("mode", "setup"); route(); } }, "←"), toggleLang()));
}
async function staffDash() {
  const list = el("div", { id: "list" });
  render(el("main", {}, el("h1", {}, "Active requests / الطلبات"), list, toggleLang()));
  const load = async () => {
    try {
      const ss = await st.staffApi.sessions(); const tpls = await st.staffApi.templates();
      list.replaceChildren(...ss.map((s) => sessionCard(s, tpls)));
      if (!ss.length) list.replaceChildren(el("p", {}, "—"));
    } catch (e) { list.replaceChildren(err(e)); }
  };
  await load(); st.poll && clearInterval(st.poll); st.poll = setInterval(load, 4000);
}
function sessionCard(s, tpls) {
  const lastReq = s.requests.map((r) => r.button_keys.join(", ")).join(" | ");
  const txt = el("textarea", { "aria-label": "Reply", rows: "2" });
  const confirmBox = el("label", {}, el("input", { type: "checkbox" }), " I reviewed this text");
  let source = "typed";
  const sttBtn = el("button", { onclick: () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return alert("Speech-to-text is not supported in this browser");
    const r = new SR(); r.lang = s.language === "ar" ? "ar-EG" : "en-US"; r.interimResults = true;
    r.onresult = (ev) => { txt.value = [...ev.results].map((x) => x[0].transcript).join(" "); source = "speech_to_text"; confirmBox.querySelector("input").checked = false; };
    r.start();
  } }, "🎤");
  return el("section", { class: "card" + (s.staff_assistance_requested ? " urgent" : "") },
    el("h2", {}, (s.staff_assistance_requested ? "⚠ " : "") + new Date(s.started_at).toLocaleTimeString()), el("p", {}, lastReq || "—"),
    el("select", { "aria-label": "Template", onchange: (e) => { const x = tpls.find((q) => q.key === e.target.value); if (x) txt.value = x[s.language]; } },
      el("option", { value: "" }, "Template…"), tpls.map((q) => el("option", { value: q.key }, q.en))),
    txt, sttBtn, confirmBox,
    el("button", { onclick: async () => { const confirmed = confirmBox.querySelector("input").checked;
      if (source === "speech_to_text" && !canSendTranscript({ text: txt.value, confirmed })) return alert("Review and tick the box before sending");
      await st.staffApi.message(s.id, txt.value, "staff", source, source === "speech_to_text" ? confirmed : true); txt.value = ""; source = "typed"; } }, "Send"),
    el("button", { class: "alt", onclick: async () => { await st.staffApi.close(s.id); } }, "Close"));
}
route();
