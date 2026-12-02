import { useEffect, useState } from "react";
import { api } from "../services/api";
import { fmtDate } from "../services/format";

export default function Pharmacy() {
  const [ph, setPh] = useState<any[]>([]); const [sel, setSel] = useState(""); const [devs, setDevs] = useState<any[]>([]); const [an, setAn] = useState<any>(null);
  const [label, setLabel] = useState(""); const [token, setToken] = useState(""); const [err, setErr] = useState("");
  useEffect(() => { api("GET", "/pharmacies").then((p) => { setPh(p); if (p[0]) setSel(p[0].id); }).catch((e) => setErr(e.message)); }, []);
  const load = (id: string) => { api("GET", `/pharmacies/${id}/devices`).then(setDevs).catch((e) => setErr(e.message)); api("GET", `/pharmacies/${id}/analytics`).then(setAn).catch(() => setAn(null)); };
  useEffect(() => { if (sel) load(sel); }, [sel]);
  async function add() { try { const r = await api("POST", `/pharmacies/${sel}/devices`, { label }); setToken(r.device_token); setLabel(""); load(sel); } catch (e: any) { setErr(e.message); } }
  return <section><h2 className="mb-4 text-2xl font-bold">My Pharmacy</h2>{err && <p role="alert" className="text-crit">{err}</p>}
    <select aria-label="Pharmacy" className="mb-4 rounded border p-2" value={sel} onChange={(e) => setSel(e.target.value)}>{ph.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
    {an && <p className="mb-4 rounded bg-white p-3">Sessions: {an.total_sessions} (active {an.active_sessions}). Staff assistance requests: {an.staff_assistance_requests}. {an.note}</p>}
    <h3 className="mb-2 font-semibold">Counter devices</h3>
    <table className="mb-4 min-w-full rounded border bg-white text-sm"><thead className="bg-teal/10 text-left"><tr><th className="px-3 py-2">Label</th><th>Status</th><th>Last seen</th></tr></thead>
      <tbody>{devs.map((d) => <tr key={d.id} className="border-t"><td className="px-3 py-2">{d.label}</td><td>{d.status}</td><td>{fmtDate(d.last_seen_at)}</td></tr>)}</tbody></table>
    <input aria-label="New device label" className="mr-2 rounded border p-2" placeholder="Device label" value={label} onChange={(e) => setLabel(e.target.value)} />
    <button className="rounded bg-navy px-4 py-2 text-white disabled:opacity-40" disabled={!label || !sel} onClick={add}>Register device</button>
    {token && <p role="status" className="mt-3 rounded border-2 border-amber bg-white p-3">Device token (shown once, copy it now): <code>{token}</code></p>}</section>;
}
