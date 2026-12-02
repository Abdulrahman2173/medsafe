export class Api {
  constructor(base, deviceToken, accessToken) { this.base = base; this.deviceToken = deviceToken; this.accessToken = accessToken; }
  async req(method, path, body) {
    const headers = { "Content-Type": "application/json" };
    if (this.deviceToken) headers["X-Device-Token"] = this.deviceToken;
    if (this.accessToken) headers["Authorization"] = "Bearer " + this.accessToken;
    const r = await fetch(this.base + "/api/v1" + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j?.error?.message || r.statusText), { status: r.status });
    return j;
  }
  buttons() { return this.req("GET", "/counter/buttons"); }
  open(language) { return this.req("POST", "/counter/sessions", { language }); }
  consent(id, v) { return this.req("POST", `/counter/sessions/${id}/consent`, { consent_to_store: v }); }
  request(id, keys) { return this.req("POST", `/counter/sessions/${id}/requests`, { button_keys: keys }); }
  assist(id) { return this.req("POST", `/counter/sessions/${id}/staff-assistance`); }
  message(id, text, sender, source = "typed", confirmed = true) { return this.req("POST", `/counter/sessions/${id}/messages`, { text, sender, source, confirmed }); }
  get(id) { return this.req("GET", `/counter/sessions/${id}`); }
  close(id) { return this.req("POST", `/counter/sessions/${id}/close`); }
  sessions() { return this.req("GET", "/counter/sessions"); }
  templates() { return this.req("GET", "/counter/templates"); }
  login(email, password) { return this.req("POST", "/auth/login", { email, password }); }
  socket(id, auth, onEvent) {
    const url = this.base.replace(/^http/, "ws") + `/api/v1/counter/sessions/${id}/ws`;
    const ws = new WebSocket(url);
    ws.onopen = () => ws.send(JSON.stringify(auth));  // token sent as first frame, never in the URL
    ws.onmessage = (e) => onEvent(JSON.parse(e.data));
    return ws;
  }
}
