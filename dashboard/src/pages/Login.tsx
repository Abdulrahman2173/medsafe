import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../services/api";

export default function Login() {
  const [email, setEmail] = useState(""); const [pw, setPw] = useState(""); const [err, setErr] = useState(""); const nav = useNavigate();
  async function submit(e: FormEvent) {
    e.preventDefault();
    try { const t = await login(email, pw); nav(t.roles.includes("admin") ? "/overview" : "/pharmacy"); }
    catch (x: any) { setErr(x.message || "Sign in failed"); }
  }
  return (
    <div className="grid min-h-screen place-items-center">
      <form onSubmit={submit} className="w-96 rounded-lg bg-white p-8 shadow">
        <h1 className="mb-1 text-2xl font-bold">Sign in</h1>
        <p className="mb-4 text-sm">MedSafe Management Dashboard. Administrators and pharmacy staff only.</p>
        <label className="block text-sm" htmlFor="e">Email</label>
        <input id="e" type="email" required autoComplete="username" className="mb-3 w-full rounded border p-2" value={email} onChange={(e) => setEmail(e.target.value)} />
        <label className="block text-sm" htmlFor="p">Password</label>
        <input id="p" type="password" required autoComplete="current-password" className="mb-3 w-full rounded border p-2" value={pw} onChange={(e) => setPw(e.target.value)} />
        {err && <p role="alert" className="mb-3 text-crit">{err}</p>}
        <button className="w-full rounded bg-navy p-2 font-semibold text-white">Sign in</button>
      </form>
    </div>
  );
}
