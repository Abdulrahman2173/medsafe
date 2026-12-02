import { ReactNode, useEffect, useState } from "react";
import { api } from "../services/api";
import { pagesFor } from "../services/format";

export type Col<T> = { header: string; cell: (r: T) => ReactNode };
export function DataTable<T>({ path, cols, pageSize = 20, query = "" }: { path: string; cols: Col<T>[]; pageSize?: number; query?: string }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ items: T[]; total: number } | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { setPage(1); }, [query, path]);
  useEffect(() => {
    let off = false;
    const sep = path.includes("?") ? "&" : "?";
    api("GET", `${path}${sep}page=${page}&page_size=${pageSize}${query}`).then((d) => !off && (setData(d), setErr(""))).catch((e) => !off && setErr(e.message));
    return () => { off = true; };
  }, [path, page, pageSize, query]);
  if (err) return <p role="alert" className="text-crit">{err}</p>;
  if (!data) return <p>Loading…</p>;
  const pages = pagesFor(data.total, pageSize);
  return (
    <div>
      <div className="overflow-x-auto rounded border bg-white">
        <table className="min-w-full text-sm">
          <thead className="bg-teal/10 text-left"><tr>{cols.map((c) => <th key={c.header} scope="col" className="px-3 py-2">{c.header}</th>)}</tr></thead>
          <tbody>{data.items.map((r, i) => <tr key={i} className="border-t">{cols.map((c) => <td key={c.header} className="px-3 py-2 align-top">{c.cell(r)}</td>)}</tr>)}
            {!data.items.length && <tr><td className="px-3 py-4" colSpan={cols.length}>No records.</td></tr>}</tbody>
        </table>
      </div>
      <nav className="mt-3 flex items-center gap-3" aria-label="Pagination">
        <button className="rounded border px-3 py-1 disabled:opacity-40" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page} of {pages} ({data.total} total)</span>
        <button className="rounded border px-3 py-1 disabled:opacity-40" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
      </nav>
    </div>
  );
}
