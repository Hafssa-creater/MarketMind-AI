import { useEffect, useState } from "react";

// Squelette Customer : les produits proviennent exclusivement de l'API.
export default function CustomerPage() {
  const [query, setQuery] = useState("");
  const [requestQuery, setRequestQuery] = useState("");
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const search = requestQuery !== "";
    setStatus("loading");
    setError("");
    setItems([]);

    async function load() {
      try {
        const response = await fetch(
          search ? "/api/search" : "/api/products?page=1&page_size=20",
          {
            signal: controller.signal,
            ...(search ? {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ query: requestQuery, limit: 20 }),
            } : {}),
          }
        );
        const data = await response.json();
        if (!response.ok) {
          throw new Error(typeof data.detail === "string" ? data.detail : "Requête impossible.");
        }
        if (!Array.isArray(data.items)) throw new Error("Réponse API non conforme.");
        if (controller.signal.aborted) return;
        setItems(data.items);
        setStatus(data.items.length ? "ready" : "empty");
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(err.message);
        setStatus("error");
      }
    }
    load();
    return () => controller.abort();
  }, [requestQuery]);

  return (
    <main className="mx-auto max-w-6xl space-y-6 p-6">
      <header>
        <h1 className="text-3xl font-bold">MarketMind AI</h1>
        <p className="text-slate-600">Customer Intelligence</p>
      </header>
      <form className="flex gap-3" onSubmit={(event) => {
        event.preventDefault();
        setRequestQuery(query.trim());
      }}>
        <label htmlFor="customer-query" className="sr-only">Rechercher un produit</label>
        <input id="customer-query" className="flex-1 rounded-lg border p-3"
          value={query} onChange={(event) => setQuery(event.target.value)}
          placeholder="Rechercher un produit" maxLength={500} />
        <button className="rounded-lg bg-slate-900 px-4 text-white" type="submit">
          Rechercher
        </button>
      </form>
      <section aria-live="polite">
        {status === "loading" && <p>Chargement…</p>}
        {status === "error" && <p role="alert">Service indisponible : {error}</p>}
        {status === "empty" && <p>Aucun produit trouvé.</p>}
        {status === "ready" && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <article key={item.product_id} className="rounded-lg border p-4">
                <h2 className="font-semibold">{item.title}</h2>
                {item.predicted_label && <p>Pertinence : {item.predicted_label}</p>}
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
