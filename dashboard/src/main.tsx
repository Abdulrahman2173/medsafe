import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./index.css";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Pharmacy from "./pages/Pharmacy";
import { Audit, Devices, Interactions, Medications, Patients, Pharmacies, Reports, Safety, Settings, Users } from "./pages/Tables";
import { getTokens } from "./services/api";

function Guard({ children }: { children: JSX.Element }) { return getTokens() ? children : <Navigate to="/login" replace />; }

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode><BrowserRouter><Routes>
    <Route path="/login" element={<Login />} />
    <Route element={<Guard><Layout /></Guard>}>
      <Route path="/overview" element={<Overview />} /><Route path="/users" element={<Users />} /><Route path="/patients" element={<Patients />} />
      <Route path="/pharmacies" element={<Pharmacies />} /><Route path="/devices" element={<Devices />} /><Route path="/medications" element={<Medications />} />
      <Route path="/interactions" element={<Interactions />} /><Route path="/safety" element={<Safety />} /><Route path="/reports" element={<Reports />} />
      <Route path="/audit" element={<Audit />} /><Route path="/settings" element={<Settings />} /><Route path="/pharmacy" element={<Pharmacy />} />
    </Route>
    <Route path="*" element={<Navigate to="/login" replace />} />
  </Routes></BrowserRouter></React.StrictMode>,
);
