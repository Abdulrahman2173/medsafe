import { NavLink, Outlet } from "react-router-dom";
import { getTokens, logout } from "../services/api";

const ADMIN = [["overview", "Overview"], ["users", "Users"], ["patients", "Patients"], ["pharmacies", "Pharmacies"], ["devices", "Counter Devices"],
  ["medications", "Medication Database"], ["interactions", "Interaction Data"], ["safety", "Safety Analytics"], ["reports", "Reports"],
  ["audit", "Audit Logs"], ["settings", "System Settings"]];

export default function Layout() {
  const roles = getTokens()?.roles ?? [];
  const items = roles.includes("admin") ? ADMIN : [["pharmacy", "My Pharmacy"]];
  return (
    <div className="flex min-h-screen">
      <aside className="w-60 bg-navy p-4 text-white" aria-label="Main navigation">
        <h1 className="mb-6 text-lg font-bold">MedSafe Access<br /><span className="text-sm font-normal text-teal">Management Dashboard</span></h1>
        <nav className="flex flex-col gap-1">
          {items.map(([to, label]) => <NavLink key={to} to={`/${to}`} className={({ isActive }) => `rounded px-3 py-2 ${isActive ? "bg-teal font-semibold text-navy underline" : "hover:bg-white/10"}`}>{label}</NavLink>)}
        </nav>
        <button className="mt-8 rounded border border-white px-3 py-2" onClick={async () => { await logout(); location.href = "/login"; }}>Sign out</button>
      </aside>
      <main className="flex-1 p-6"><Outlet /></main>
    </div>
  );
}
