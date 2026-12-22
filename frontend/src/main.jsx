import React, { lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Routes, Route, Navigate, NavLink, Link } from "react-router-dom";
import { AudioLines } from "lucide-react";
import "./index.css";

const CustomerPage = lazy(() => import("./customer/CustomerPage.jsx"));
const SellerPage = lazy(() => import("./seller/SellerPage.jsx"));

function AppHeader() {
  return <header className="topbar">
    <div className="topbar-inner">
      <Link className="brand" to="/customer">
        <span className="brand-icon"><AudioLines size={22} aria-hidden="true"/></span>
        <span>MarketMind<span className="accent"> AI</span></span>
      </Link>
      <nav className="topnav" aria-label="Espaces de MarketMind">
        <NavLink to="/customer" className={({isActive}) => isActive ? "nav-current" : ""}>Espace client</NavLink>
        <NavLink to="/seller" className={({isActive}) => isActive ? "nav-current" : ""}>Espace vendeur</NavLink>
      </nav>
      <span className="live"><i/> Usage académique</span>
    </div>
  </header>;
}

createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <AppHeader/>
    <Suspense fallback={<main className="workspace"><p role="status" className="notice">Chargement de l’espace…</p></main>}>
    <Routes>
      <Route path="/" element={<Navigate to="/customer" replace/>}/>
      <Route path="/customer" element={<CustomerPage/>}/>
      <Route path="/seller" element={<SellerPage/>}/>
      <Route path="*" element={<Navigate to="/customer" replace/>}/>
    </Routes>
    </Suspense>
  </BrowserRouter>
);
