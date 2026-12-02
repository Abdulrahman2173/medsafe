import { useEffect, useState } from "react";
import { BarChart, Bar, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DataTable } from "../components/DataTable";
import { api } from "../services/api";
import { fmtDate, levelLabel, levelMark } from "../services/format";

const H = ({ children }: { children: string }) => <h2 className="mb-4 text-2xl font-bold">{children}</h2>;

export function Users() {
  const [email, setEmail] = useState(""); const [role, setRole] = useState("");
  return <section><H>Users</H>
    <div className="mb-3 flex gap-3">
      <input aria-label="Filter by email" placeholder="Email contains…" className="rounded border p-2" value={email} onChange={(e) => setEmail(e.target.value)} />
      <select aria-label="Filter by role" className="rounded border p-2" value={role} onChange={(e) => setRole(e.target.value)}>
        <option value="">All roles</option>{["patient", "admin", "pharmacy_owner", "pharmacist", "receptionist", "device_operator"].map((r) => <option key={r}>{r}</option>)}</select></div>
    <DataTable<any> path="/admin/users" query={`${email ? `&email=${encodeURIComponent(email)}` : ""}${role ? `&role=${role}` : ""}`}
      cols={[{ header: "Name", cell: (u) => u.full_name }, { header: "Email", cell: (u) => u.email }, { header: "Roles", cell: (u) => u.roles.join(", ") }, { header: "Active", cell: (u) => (u.is_active ? "Yes" : "No") }, { header: "Created", cell: (u) => fmtDate(u.created_at) }]} /></section>;
}
export function Patients() {
  return <section><H>Patients</H><p className="mb-3 rounded border bg-white p-3 text-sm">Pseudonymous view. Names, contact details and health records are not shown here. Identifiable health data requires a documented authorisation workflow, which this release does not include.</p>
    <DataTable<any> path="/admin/patients" cols={[{ header: "Patient ref", cell: (p) => p.patient_ref }, { header: "Registered", cell: (p) => fmtDate(p.registered) }, { header: "Medications", cell: (p) => p.medications }, { header: "Allergies", cell: (p) => p.allergies }, { header: "Reports", cell: (p) => p.reports }]} /></section>;
}
export function Pharmacies() {
  return <section><H>Pharmacies and Branches</H>
    <DataTable<any> path="/admin/pharmacies" cols={[{ header: "Name", cell: (p) => p.name }, { header: "License", cell: (p) => p.license_number ?? "-" }, { header: "Active", cell: (p) => (p.is_active ? "Yes" : "No") }, { header: "Branches", cell: (p) => p.branches.map((b: any) => b.name + (b.city ? ` (${b.city})` : "")).join(", ") || "-" }]} /></section>;
}
export function Devices() {
  return <section><H>Counter Devices</H>
    <DataTable<any> path="/admin/devices" cols={[{ header: "Label", cell: (d) => d.label }, { header: "Pharmacy", cell: (d) => d.pharmacy_id.slice(0, 8) }, { header: "Status", cell: (d) => d.status }, { header: "Last seen", cell: (d) => fmtDate(d.last_seen_at) }]} /></section>;
}
export function Medications() {
  const [q, setQ] = useState("");
  return <section><H>Medication and Ingredient Database</H>
    <input aria-label="Search medications" placeholder="Search by name…" className="mb-3 rounded border p-2" value={q} onChange={(e) => setQ(e.target.value)} />
    <DataTable<any> path="/admin/medications" query={q ? `&q=${encodeURIComponent(q)}` : ""} cols={[
      { header: "Name", cell: (m) => m.name }, { header: "Strength", cell: (m) => m.strength ?? "-" }, { header: "Form", cell: (m) => m.dosage_form ?? "-" },
      { header: "Active ingredients", cell: (m) => (Array.isArray(m.active_ingredients) ? m.active_ingredients.join(", ") : "Information unavailable") },
      { header: "Inactive ingredients", cell: (m) => (Array.isArray(m.inactive_ingredients) ? m.inactive_ingredients.join(", ") || "None listed by source" : "Information unavailable") },
      { header: "Source", cell: (m) => <>{m.source ?? "-"}{m.source_is_synthetic_test_data && <b> (TEST DATA)</b>}</> }, { header: "Verified", cell: (m) => m.last_verified ?? "-" }]} /></section>;
}
export function Interactions() {
  const [src, setSrc] = useState<any[] | null>(null);
  useEffect(() => { api("GET", "/admin/interaction-sources").then(setSrc); }, []);
  return <section><H>Interaction Data Sources</H>
    {src && !src.some((s) => s.kind === "interaction" && s.interaction_records > 0) && <p role="status" className="mb-3 rounded border-2 border-amber bg-white p-3">No interaction data loaded. Import a licensed or authoritative dataset with POST /api/v1/admin/interactions/import (see docs/medical-safety/DATA_SOURCES.md).</p>}
    <table className="min-w-full rounded border bg-white text-sm"><thead className="bg-teal/10 text-left"><tr>{["Source", "Kind", "Version", "License", "Updated", "Records", "Synthetic"].map((h) => <th key={h} scope="col" className="px-3 py-2">{h}</th>)}</tr></thead>
      <tbody>{(src ?? []).map((s) => <tr key={s.id} className="border-t"><td className="px-3 py-2">{s.name}</td><td className="px-3 py-2">{s.kind}</td><td className="px-3 py-2">{s.version ?? "-"}</td><td className="px-3 py-2">{s.license ?? "-"}</td><td className="px-3 py-2">{s.last_updated ?? "-"}</td><td className="px-3 py-2">{s.interaction_records}</td><td className="px-3 py-2">{s.is_synthetic_test_data ? "TEST DATA" : "No"}</td></tr>)}</tbody></table></section>;
}
export function Safety() {
  const [o, setO] = useState<any>(null); const [lvl, setLvl] = useState("");
  useEffect(() => { api("GET", "/admin/overview").then(setO); }, []);
  const bars = o ? Object.entries(o.allergy_warning_levels as Record<string, number>).map(([k, v]) => ({ level: levelLabel[k] ?? k, count: v })) : [];
  return <section><H>Safety Analytics</H>
    <div className="mb-4 h-64 rounded bg-white p-3" role="img" aria-label="Bar chart of safety checks per alert level"><ResponsiveContainer><BarChart data={bars}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="level" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#16A6A1" /></BarChart></ResponsiveContainer></div>
    <select aria-label="Filter by level" className="mb-3 rounded border p-2" value={lvl} onChange={(e) => setLvl(e.target.value)}><option value="">All levels</option>{Object.entries(levelLabel).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
    <p className="mb-2 text-sm">Aggregate view only: no patient identifiers or medication content.</p>
    <DataTable<any> path="/admin/safety-alerts" query={lvl ? `&level=${lvl}` : ""} cols={[{ header: "When", cell: (r) => fmtDate(r.at) }, { header: "Type", cell: (r) => r.type }, { header: "Level", cell: (r) => levelMark[r.level] + (levelLabel[r.level] ?? r.level) }, { header: "Data source", cell: (r) => r.data_source_status }]} /></section>;
}
export function Reports() {
  const [o, setO] = useState<any>(null);
  useEffect(() => { api("GET", "/admin/overview").then(setO); }, []);
  const csv = () => { if (!o) return; const rows = [["metric", "value"], ...Object.entries(o).filter(([, v]) => typeof v === "number")]; const b = new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv" }); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "medsafe-operational-summary.csv"; a.click(); };
  return <section><H>Reports</H><p className="mb-3">Operational summary (aggregate counts only). Individual patient reports are generated by patients and shared with their own authorisation.</p>
    <button className="rounded bg-navy px-4 py-2 text-white" onClick={csv} disabled={!o}>Download operational summary (CSV)</button></section>;
}
export function Audit() {
  const [a, setA] = useState("");
  return <section><H>Audit and System Logs</H><input aria-label="Action prefix" placeholder="Action prefix, e.g. auth." className="mb-3 rounded border p-2" value={a} onChange={(e) => setA(e.target.value)} />
    <DataTable<any> path="/admin/audit-logs" pageSize={50} query={a ? `&action=${encodeURIComponent(a)}` : ""} cols={[{ header: "When", cell: (l) => fmtDate(l.at) }, { header: "Actor", cell: (l) => (l.actor ? String(l.actor).slice(0, 12) : "-") }, { header: "Action", cell: (l) => l.action }, { header: "Resource", cell: (l) => `${l.resource_type ?? "-"} ${l.resource_id ? String(l.resource_id).slice(0, 8) : ""}` }, { header: "IP", cell: (l) => l.ip ?? "-" }]} /></section>;
}
export function Settings() {
  const [s, setS] = useState<Record<string, unknown>>({}); const [k, setK] = useState(""); const [v, setV] = useState("{}"); const [msg, setMsg] = useState("");
  const load = () => api("GET", "/admin/settings").then(setS);
  useEffect(() => { load(); }, []);
  async function save() { try { await api("PUT", `/admin/settings/${k}`, { value: JSON.parse(v) }); setMsg("Saved"); load(); } catch (e: any) { setMsg(e.message || "Invalid JSON"); } }
  return <section><H>System Settings</H><pre className="mb-4 rounded bg-white p-3 text-sm">{JSON.stringify(s, null, 2)}</pre>
    <input aria-label="Setting key" className="mr-2 rounded border p-2" placeholder="key" value={k} onChange={(e) => setK(e.target.value)} />
    <input aria-label="Setting value (JSON object)" className="mr-2 w-72 rounded border p-2" value={v} onChange={(e) => setV(e.target.value)} />
    <button className="rounded bg-navy px-4 py-2 text-white" onClick={save}>Save</button><p role="status">{msg}</p></section>;
}
