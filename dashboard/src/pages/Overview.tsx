import { useEffect, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";

const STATS: [string, string][] = [["registered_users", "Registered users"], ["patients", "Active patients"], ["pharmacies", "Registered pharmacies"],
  ["active_devices", "Active devices"], ["medication_scans", "Total medication scans"], ["safety_checks", "Safety checks"],
  ["interaction_checks", "Interaction checks"], ["accessibility_sessions", "Accessibility sessions"], ["medications_in_catalog", "Medications in catalog"], ["interaction_records", "Interaction records"]];

export default function Overview() {
  const [d, setD] = useState<any>(null); const [err, setErr] = useState("");
  useEffect(() => { api("GET", "/admin/overview").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <p role="alert" className="text-crit">{err}</p>;
  if (!d) return <p>Loading…</p>;
  return (
    <section>
      <h2 className="mb-4 text-2xl font-bold">Overview</h2>
      {d.interaction_records === 0 && <p role="status" className="mb-4 rounded border-2 border-amber bg-white p-3">No interaction dataset is loaded. Patient interaction checks return "could not be verified" until a licensed or authoritative source is imported (Interaction Data page).</p>}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        {STATS.map(([k, label]) => <div key={k} className="rounded bg-white p-4 shadow"><div className="text-xs">{label}</div><div className="text-2xl font-bold" data-testid={k}>{d[k]}</div></div>)}
      </div>
      <h3 className="mb-2 mt-8 text-lg font-semibold">Usage, last 30 days</h3>
      <div className="h-72 rounded bg-white p-3" role="img" aria-label="Line chart of scans, safety checks and counter sessions per day">
        <ResponsiveContainer><LineChart data={d.usage_trend_30d}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="date" /><YAxis allowDecimals={false} /><Tooltip /><Legend />
          <Line dataKey="scans" stroke="#16A6A1" strokeWidth={2} /><Line dataKey="checks" stroke="#123047" strokeDasharray="6 3" strokeWidth={2} /><Line dataKey="sessions" stroke="#F2B544" strokeDasharray="2 3" strokeWidth={2} /></LineChart></ResponsiveContainer>
      </div>
    </section>
  );
}
