import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import Login from "../src/pages/Login";
import { DataTable } from "../src/components/DataTable";
import { pagesFor, levelLabel, levelMark } from "../src/services/format";

afterEach(() => vi.restoreAllMocks());

test("login form has labelled fields", () => {
  render(<MemoryRouter><Login /></MemoryRouter>);
  expect(screen.getByLabelText("Email")).toBeInTheDocument();
  expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
});

test("alert levels are never colour only", () => {
  for (const k of Object.keys(levelLabel)) expect(levelMark[k]).toBeTruthy();
});

test("pagination math", () => { expect(pagesFor(0, 20)).toBe(1); expect(pagesFor(41, 20)).toBe(3); });

test("DataTable renders rows and pagination from the API", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ items: [{ n: "Row A" }, { n: "Row B" }], total: 45 }) }));
  sessionStorage.setItem("medsafe_dash_tokens", JSON.stringify({ access_token: "x", refresh_token: "y", roles: ["admin"] }));
  render(<DataTable<any> path="/admin/users" cols={[{ header: "Name", cell: (r) => r.n }]} />);
  await waitFor(() => expect(screen.getByText("Row A")).toBeInTheDocument());
  expect(screen.getByText(/Page 1 of 3/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
});

test("DataTable shows API errors", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 403, statusText: "Forbidden", json: async () => ({ error: { message: "Insufficient permissions" } }) }));
  render(<DataTable<any> path="/admin/users" cols={[{ header: "Name", cell: (r) => r.n }]} />);
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Insufficient permissions"));
});
