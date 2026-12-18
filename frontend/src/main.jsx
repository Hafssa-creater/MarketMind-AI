import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Routes, Route, Navigate, Link } from "react-router-dom";
import CustomerPage from "./customer/CustomerPage.jsx";
import "./index.css";

function SellerPending() {
  return <main className="mx-auto max-w-2xl p-10">
    <p className="eyebrow">MarketMind AI</p>
    <h1 className="text-3xl font-bold my-4">Seller Intelligence</h1>
    <p>Le module vendeur sera raccordé lors de l’intégration commune.</p>
    <Link className="btn primary mt-6 inline-flex" to="/customer">Retour au catalogue</Link>
  </main>;
}

createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<Navigate to="/customer" replace />} />
      <Route path="/customer" element={<CustomerPage />} />
      <Route path="/seller" element={<SellerPending />} />
      <Route path="*" element={<Navigate to="/customer" replace />} />
    </Routes>
  </BrowserRouter>
);
