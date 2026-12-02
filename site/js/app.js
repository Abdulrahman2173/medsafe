(function(){try{if(localStorage.getItem("ms_theme")=="dark")document.documentElement.setAttribute("data-theme","dark")}catch(e){}})();
// MedSafe Access web: shared API client, language (AR/EN, RTL), nav, helpers. No external dependencies.
(function () {
  const API = "/api/v1";
  const S = (k, v) => v === undefined ? localStorage.getItem(k) : (v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v));
  // Session isolation: staff desk and patient pages keep separate tokens, so signing in or out in one never affects the other.
  const AREA = () => (location.pathname.indexOf("/owner.html") === 0 ? "owner" : location.pathname.indexOf("/staff.html") === 0 ? "staff" : "patient");
  // Tokens live in sessionStorage: one login per browser tab, kept on refresh, never shared with other tabs or windows (language stays in localStorage).
  // Fallback: a tab opened later (new tab, link opened elsewhere) starts from the last login of the same area instead of being logged out. Tabs that already have their own login keep it.
  const TS = (k, v) => { try {
    if (v === undefined) { const x = sessionStorage.getItem(k); if (x !== null) return x; const y = localStorage.getItem("ms_last_" + k); if (y !== null) { sessionStorage.setItem(k, y); return y; } return null; }
    if (v === null) { sessionStorage.removeItem(k); localStorage.removeItem("ms_last_" + k); return null; }
    sessionStorage.setItem(k, v); localStorage.setItem("ms_last_" + k, v); return v;
  } catch (e) { return null; } };
  const A = (k, v, area) => TS((area || AREA()) + "_" + k, v);
  let lang = S("lang") || "ar";
  function applyLang() { document.documentElement.lang = lang; document.documentElement.dir = lang === "ar" ? "rtl" : "ltr"; }
  applyLang();
  const T = (en, ar) => (lang === "ar" ? ar : en);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (s, r = document) => r.querySelector(s);

  function toast(msg, bad) {
    let t = $("#toast"); if (!t) { t = document.createElement("div"); t.id = "toast"; t.className = "toast"; t.setAttribute("role", "status"); document.body.appendChild(t); }
    t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.style.display = "block";
    clearTimeout(t._h); t._h = setTimeout(() => (t.style.display = "none"), 5000);
  }

  async function raw(method, path, body, opts = {}) {
    const h = {}; const tok = A("access");
    if (tok) h.Authorization = "Bearer " + tok;
    let b = body;
    if (body && !(body instanceof FormData)) { h["Content-Type"] = "application/json"; b = JSON.stringify(body); }
    let r = await fetch(API + path, { method, headers: h, body: b });
    if (r.status === 401 && A("refresh") && !path.startsWith("/auth/") && !opts.retried) {
      const rr = await fetch(API + "/auth/refresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: A("refresh") }) });
      if (rr.ok) { const j = await rr.json(); A("access", j.access_token); A("refresh", j.refresh_token); return raw(method, path, body, { retried: true }); }
      signOutLocal();
    }
    return r;
  }
  async function api(method, path, body) {
    const r = await raw(method, path, body);
    const type = r.headers.get("content-type") || "";
    const data = r.status === 204 ? null : type.includes("json") ? await r.json() : await r.blob();
    if (!r.ok) {
      const m = data && data.error && data.error.message; const e = new Error(m || (data && data.detail) || T("Request failed", "فشل الطلب") + " (" + r.status + ")");
      e.status = r.status; e.details = data && data.error && data.error.details; throw e;
    }
    return data;
  }
  function signOutLocal() { A("access", null); A("refresh", null); A("name", null); A("roles", null); }
  const roles = () => (A("roles") || "").split(",").filter(Boolean);
  const STAFF = ["pharmacist", "pharmacy_owner", "receptionist", "device_operator"];
  const isOwner = () => AREA() === "owner" && roles().includes("pharmacy_owner");
  const isStaff = () => roles().some((r) => STAFF.includes(r));
  const homeFor = () => (isOwner() ? "/owner.html" : isStaff() ? "/staff.html" : "/dashboard.html");
  const signedIn = () => !!A("access");
  function requireAuth() { if (!signedIn()) { location.href = "/login.html?next=" + encodeURIComponent(location.pathname); return false; } return true; }
  async function login(email, password) {
    const j = await api("POST", "/auth/login", { email, password });
    const area = (j.roles || []).includes("pharmacy_owner") ? "owner" : (j.roles || []).some((r) => ["pharmacist", "receptionist", "device_operator"].includes(r)) ? "staff" : "patient"; A("access", j.access_token, area); A("refresh", j.refresh_token, area); A("roles", (j.roles || []).join(","), area);
    return j.roles || [];
  }
  async function logout() { try { await api("POST", "/auth/logout", { refresh_token: A("refresh") }); } catch (e) {} signOutLocal(); location.href = "/"; }

  const ICONS = {
    check: '<path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
    scan: '<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><circle cx="12" cy="12" r="3.5"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    pill: '<rect x="3" y="9" width="18" height="7" rx="3.5" transform="rotate(-35 12 12)"/><path d="M9 8l6 8"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/>',
    doc: '<path d="M7 3h8l4 4v14H7z"/><path d="M15 3v4h4M10 12h6M10 16h6"/>',
    hand: '<path d="M8 13V6a1.5 1.5 0 0 1 3 0v5M11 11V4.5a1.5 1.5 0 0 1 3 0V11M14 11V6a1.5 1.5 0 0 1 3 0v8c0 4-2 7-6 7-3 0-5-2-6-5l-1-4a1.5 1.5 0 0 1 3-.5z"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/>',
    db: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    cross: '<path d="M10 3h4v7h7v4h-7v7h-4v-7H3v-4h7z"/>',
  };
  const icon = (n) => `<span class="ico"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg></span>`;

  // [href, en, ar, audience] audience: patient | staff | public
  const NAV = [
    ["/dashboard.html", "Home", "الرئيسية", "patient"], ["/check.html", "Drug check and allergies", "فحص الدوا وحساسيتي", "patient"],
    ["/profile.html", "My data", "بياناتي", "patient"], ["/medications.html", "Medicines and reminders", "أدويتي والتنبيهات", "patient"],
    ["/reports.html", "Reports", "التقارير", "patient"],
    ["/staff.html", "Pharmacist desk", "مكتب الصيدلي", "staff"], ["/owner.html", "Owner page", "صفحة المالك", "owner"],
    ["/", "Home", "الرئيسية", "pub0"], ["/counter.html", "Counter", "الكاونتر", "public"], ["/account.html", "Account", "حسابي", "user"],
  ];
  const CONDS = [["none", "No chronic condition", "ما عنديش مرض مزمن"], ["kidney", "Kidney condition", "مرض الكلى"], ["liver", "Liver condition", "مرض الكبد"], ["heart", "Heart condition", "مرض القلب"],
    ["high_bp", "High blood pressure", "ضغط الدم المرتفع"], ["diabetes", "Diabetes", "السكري"], ["asthma", "Asthma", "الربو"],
    ["ulcer", "Stomach ulcer", "قرحة المعدة"], ["pregnancy", "Pregnancy", "الحمل"]];
  function header() {
    if (window.top !== window) document.documentElement.classList.add("kiosk");
    const here = location.pathname;
    const items = NAV.filter((n) => n[3] === "public" || (n[3] === "pub0" && !signedIn()) || (n[3] === "user" && signedIn()) || (signedIn() && n[3] === (isOwner() ? "owner" : isStaff() ? "staff" : "patient"))).map((n) => `<a href="${n[0]}" class="${here === n[0] ? "on" : ""}">${lang === "ar" ? n[2] : n[1]}</a>`).join("");
    const authTxt = signedIn() ? T("Sign out", "خروج") : T("Sign in", "دخول");
    const authAttr = signedIn() ? 'href="#" data-lo="1"' : 'href="/login.html"';
    const h = document.createElement("header"); h.className = "nav";
    h.innerHTML = `<div class="pill"><a class="brand" href="${signedIn() ? homeFor() : "/"}"><img class="logo" src="/img/logo.svg?v=4" alt="" width="36" height="36"><span class="bn">MedSafe Access</span></a>
      <nav class="links" id="nv" aria-label="main">${items}<a class="inmenu" ${authAttr}>${authTxt}</a></nav>
      <div class="end"><button type="button" id="thm" aria-label="theme"></button><a href="#" id="lg" class="mini" aria-label="language">${lang === "ar" ? "EN" : "عربي"}</a><a class="cta" ${authAttr}>${authTxt}</a><button type="button" class="burger" id="bg" aria-label="${T("Menu", "القائمة")}" aria-expanded="false"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button></div></div>`;
    document.body.prepend(h);
    (function(){var b=$("#thm"),H=document.documentElement;var SUN='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',MOON='<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';function up(){var d=H.getAttribute("data-theme")=="dark";b.innerHTML=d?SUN:MOON;b.setAttribute("aria-pressed",d?"true":"false")}up();b.onclick=function(){var d=H.getAttribute("data-theme")=="dark";if(d){H.removeAttribute("data-theme");localStorage.setItem("ms_theme","light")}else{H.setAttribute("data-theme","dark");localStorage.setItem("ms_theme","dark")}up()}})();
    $("#lg").onclick = (e) => { e.preventDefault(); S("lang", lang === "ar" ? "en" : "ar"); location.reload(); };
    h.querySelectorAll("[data-lo]").forEach((x) => (x.onclick = (e) => { e.preventDefault(); logout(); }));
    const bg = $("#bg"); bg.onclick = () => { const o = h.classList.toggle("open"); bg.setAttribute("aria-expanded", o); };
    document.addEventListener("click", (e) => { if (!h.contains(e.target)) { h.classList.remove("open"); bg.setAttribute("aria-expanded", false); } });
  }
  function footer() {
    const f = document.createElement("footer");
    f.innerHTML = `<div class="wrap"><div class="cols">
      <div><h4>MedSafe Access</h4><p>${T("Information to help patients use their medicines with care.", "معلومات تساعد المرضى يستخدموا أدويتهم بحذر.")}</p><p class="credit"><a href="/credits.html">${T("Photo credits", "مصادر الصور")}</a></p></div>
      <div><h4>${T("Pages", "الصفحات")}</h4><a href="/check.html">${T("Check a medicine", "افحص دواء")}</a><br><a href="/counter.html">${T("Pharmacy counter", "كاونتر الصيدلية")}</a></div>
    </div></div>`;
    document.body.appendChild(f);
  }
  // Levels come from the backend safety engine: critical > high > review_required > no_known_match.
  const LEVEL = {
    critical: ["Warning: this matches an allergy you saved", "تحذير: ده بيتطابق مع حساسية سجلتها"], high: ["Warning: this matches an allergy you saved", "تحذير: ده بيتطابق مع حساسية سجلتها"],
    review_required: ["Please ask a pharmacist first", "اسأل الصيدلي الأول"], no_known_match: ["We found no match in our data. This does not mean the medicine is safe.", "ملقيناش تطابق في بياناتنا. ده مش معناه إن الدواء آمن."],
  };
  // Warning wording per result block, so an interaction or condition hit never talks about allergies.
  const LEVEL_KIND = {
    interaction: { critical: ["Warning: this may interact with a medicine you take", "تحذير: ده ممكن يتداخل مع دواء بتاخده"], high: ["Warning: this may interact with a medicine you take", "تحذير: ده ممكن يتداخل مع دواء بتاخده"] },
    condition: { critical: ["Warning: this may not suit a health condition you saved", "تحذير: ده ممكن ما يناسبش حالة صحية مسجلتها"], high: ["Warning: this may not suit a health condition you saved", "تحذير: ده ممكن ما يناسبش حالة صحية مسجلتها"] },
  };
  const levelText = (l, kind) => { const x = (kind && LEVEL_KIND[kind] && LEVEL_KIND[kind][l]) || LEVEL[l]; return x ? (lang === "ar" ? x[1] : x[0]) : T("Could not be verified", "لم يتم التحقق"); };
  const levelClass = (l) => "l-" + (LEVEL[l] ? l : "unknown");
  const KIND_AR = {
    ingredient_match: (a) => "المادة (" + a.matched_ingredient + ") هي نفسها اللي عندك منها حساسية.",
    medication_name_match: () => "الدواء ده ليه نفس اسم دواء عندك منه حساسية.",
    possible_cross_reactivity: () => "ممكن يسبب حساسية لأنه من نفس عيلة دواء عندك منه حساسية. اسأل الصيدلي أو الدكتور.",
    missing_ingredient_info: () => "مش عندنا معلومات المادة الفعالة للدواء ده، فمقدرناش نفحصه كله.",
    allergen_ingredients_unrecorded: () => "حساسيتك مسجلة بالاسم بس من غير المادة الفعالة، فمقدرناش نقارنها بمكونات الدواء ده. اسأل الصيدلي.",
  };
  const alertText = (a) => (lang === "ar" && KIND_AR[a.kind] ? KIND_AR[a.kind](a) : a.message);

  // Motion: scroll reveals, nav shadow on scroll, tilt-free press feedback. Disabled for prefers-reduced-motion.
  function fx() {
    const nav = document.querySelector(".nav .pill");
    const onS = () => nav && nav.classList.toggle("scrolled", scrollY > 8);
    addEventListener("scroll", onS, { passive: true }); onS();
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    const seen = new WeakSet();
    const scan = () => document.querySelectorAll("main .card, main .panel, main .quick, main .notice, main h2.title, main .sub, main .hcopy, main .himg, main .tile").forEach((el, i) => {
      if (seen.has(el)) return; seen.add(el); el.classList.add("rv"); el.style.transitionDelay = (i % 4) * 70 + "ms"; io.observe(el);
    });
    scan(); new MutationObserver(scan).observe(document.body, { childList: true, subtree: true });
    setTimeout(() => document.querySelectorAll(".rv").forEach((e) => e.classList.add("in")), 1800);
    document.addEventListener("pointerdown", (e) => { const b = e.target.closest(".btn,.cta,.tile,.quick a"); if (b) { b.classList.add("press"); setTimeout(() => b.classList.remove("press"), 160); } });
  }
  // "No chronic condition" is mutually exclusive with the listed conditions.
  document.addEventListener("change", (e) => {
    const t = e.target; if (!t || t.name !== "cd") return;
    const all = [...document.querySelectorAll("[name=cd]")];
    if (t.checked && t.value === "none") all.forEach((x) => { if (x.value !== "none") x.checked = false; });
    else if (t.checked) all.forEach((x) => { if (x.value === "none") x.checked = false; });
  });
  function init(opts = {}) {
    document.addEventListener("DOMContentLoaded", () => {
      if (opts.auth && !requireAuth()) return;
      header(); footer();
      document.querySelectorAll("[data-icon]").forEach((e) => (e.innerHTML = icon(e.dataset.icon)));
      if (opts.run) opts.run();
      fx();
    });
  }
  window.MS = { isOwner, staffSignedIn: () => !!TS("staff_access"), CONDS, roles, isStaff, homeFor, api, raw, T, esc, $, toast, login, logout, signedIn, init, icon, levelText, levelClass, alertText, S, get lang() { return lang; } };
})();
