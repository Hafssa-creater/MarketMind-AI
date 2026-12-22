import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";

const labels = { E: "Exact", S: "Substitute", C: "Complement", I: "Irrelevant" };
const methods = ["Hybrid", "BM25", "SBERT", "TF-IDF"];
const fmt = (n) => n == null ? "Non renseigné" : Number(n).toLocaleString("fr-FR");
const price = (p) => p.price == null ? "Non renseigné" : fmt(p.price) + " " + (p.currency || "");
function details(p) {
  try { return JSON.parse(p.details || "{}") || {}; } catch { return {}; }
}
async function api(path, payload, signal) {
  const response = await fetch("/api" + path, {
    signal, ...(payload === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
    })
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Requête invalide.");
  return data;
}
function useFavorites() {
  const [ids, setIds] = useState(() => {
    try { const value = JSON.parse(localStorage.getItem("marketmind-favorites-v2") || "[]");
      return Array.isArray(value) ? value.filter(x => typeof x === "string") : [];
    } catch { return []; }
  });
  useEffect(() => { try { localStorage.setItem("marketmind-favorites-v2", JSON.stringify(ids)); } catch {} }, [ids]);
  return [ids, id => setIds(old => old.includes(id) ? old.filter(x => x !== id) : [...old, id])];
}
function ProductCard({ p, favorites, toggle, selected, select, inspect }) {
  return <article className="product-card">
    <div className="product-visual">
      <span className="tag">{details(p).brand || "Electronics"}</span>
      <button className={"heart " + (favorites.includes(p.product_id) ? "active" : "")}
        aria-label={favorites.includes(p.product_id) ? "Retirer des favoris" : "Ajouter aux favoris"}
        aria-pressed={favorites.includes(p.product_id)} onClick={() => toggle(p.product_id)}>
        {favorites.includes(p.product_id) ? "♥" : "♡"}
      </button>
      <svg width="72" height="72" viewBox="0 0 72 72" fill="none" aria-hidden="true">
        <rect x="15" y="20" width="42" height="32" rx="6" stroke="currentColor" strokeWidth="2"/>
        <path d="M24 20v-5h24v5M15 34h42M32 34v5h8v-5" stroke="currentColor" strokeWidth="2"/>
      </svg>
      <span className="muted text-xs">Image non disponible</span>
    </div>
    <div className="product-body">
      <p className="eyebrow">{p.category || "Electronics"}</p>
      <h3>{p.title}</h3>
      <div className="rating"><span>★</span> {p.average_rating == null ? "—" : Number(p.average_rating).toFixed(1)} <small>({fmt(p.rating_number)} avis)</small></div>
      {p.predicted_label && <div className="prediction"><span className="tag">ESCI : {labels[p.predicted_label] || p.predicted_label}</span><small>Prédiction non vérifiée</small></div>}
      {p.retrieval_score != null && <small className="muted">Score de classement : {Number(p.retrieval_score).toFixed(4)}</small>}
      {p.similarity != null && <small>Similarité cosinus : {Number(p.similarity).toFixed(3)}</small>}
      <p className="muted text-xs">Prix : {price(p)}</p>
      <div className="card-actions">
        <button className="btn primary" onClick={() => inspect(p)}>Détails & avis</button>
        <label className="compare-check"><input type="checkbox" checked={selected.includes(p.product_id)}
          disabled={selected.length >= 3 && !selected.includes(p.product_id)} onChange={() => select(p.product_id)} /> Comparer</label>
      </div>
    </div>
  </article>;
}
function Terms({ title, items }) {
  return <section><h4>{title}</h4><div className="terms">{Array.isArray(items) && items.length
    ? items.map((item,i) => <span key={i} className="tag">{typeof item === "string" ? item : (item.term || item.aspect || "Terme") + (item.review_count != null ? " · " + item.review_count : "")}</span>)
    : <small className="muted">Aucun terme disponible.</small>}</div></section>;
}

export default function CustomerPage() {
  const [catalog,setCatalog] = useState([]);
  const [page,setPage] = useState(1);
  const [results,setResults] = useState([]);
  const [query,setQuery] = useState("");
  const [submitted,setSubmitted] = useState("");
  const [method,setMethod] = useState("Hybrid");
  const [category,setCategory] = useState("");
  const [tab,setTab] = useState("catalog");
  const [favorites,toggleFavorite] = useFavorites();
  const [selected,setSelected] = useState([]);
  const [recommendations,setRecommendations] = useState([]);
  const [comparison,setComparison] = useState(null);
  const [detail,setDetail] = useState(null);
  const [insights,setInsights] = useState(null);
  const [complements,setComplements] = useState(null);
  const [busy,setBusy] = useState(true);
  const [detailBusy,setDetailBusy] = useState(false);
  const [error,setError] = useState("");
  const [detailError,setDetailError] = useState("");
  const [message,setMessage] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    // Charger toutes les pages pour que favoris et filtres restent cohérents.
    async function loadCatalog() {
      const first = await api("/products?page=1&page_size=100",undefined,controller.signal);
      const items = [...first.items];
      for (let n=2; n<=Math.ceil(first.total/100); n++) {
        const next = await api("/products?page="+n+"&page_size=100",undefined,controller.signal);
        items.push(...next.items);
      }
      return items;
    }
    loadCatalog()
      .then(items => { if (!controller.signal.aborted) { setCatalog(items); setResults(items); } })
      .catch(e => { if (!controller.signal.aborted) setError(e.message); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, []);

  // Charger les recommandations uniquement à la demande de cet écran.
  useEffect(() => {
    if (tab !== "recommendations") return;
    const controller = new AbortController();
    setRecommendations([]); setBusy(true); setError(""); setMessage("");
    api("/recommendations",{favorite_ids:favorites,limit:6},controller.signal)
      .then(data => { setRecommendations(data.items); setMessage(data.message || ""); })
      .catch(e => { if (!controller.signal.aborted) setError(e.message); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [tab,favorites]);

  useEffect(() => {
    if (!detail) return;
    const controller = new AbortController();
    setDetailBusy(true); setDetailError(""); setInsights(null); setComplements(null);
    const id = encodeURIComponent(detail.product_id);
    Promise.all([api("/products/"+id+"/insights",undefined,controller.signal),
      api("/products/"+id+"/complements",undefined,controller.signal)])
      .then(([a,b]) => { if (!controller.signal.aborted) { setInsights(a); setComplements(b); } })
      .catch(e => { if (!controller.signal.aborted) setDetailError(e.message); })
      .finally(() => { if (!controller.signal.aborted) setDetailBusy(false); });
    return () => controller.abort();
  },[detail]);

  async function search(event) {
    event.preventDefault();
    if (busy) return;
    setTab("catalog"); setCategory(""); setPage(1); setError(""); setMessage("");
    const value = query.trim();
    if (!value) { setSubmitted(""); setResults(catalog); return; }
    setBusy(true);
    try {
      const data = await api("/search",{query:value,method,limit:20});
      setResults(data.items); setSubmitted(value); setMessage(data.warning || "");
    } catch(e) { setError(e.message); }
    finally { setBusy(false); }
  }
  function select(id) {
    setSelected(old => old.includes(id) ? old.filter(x=>x!==id) : old.length<3 ? [...old,id] : old);
    setComparison(null);
  }
  async function compare() {
    if (selected.length<2 || busy) return;
    setBusy(true); setError("");
    try { setComparison(await api("/compare",{product_ids:selected})); }
    catch(e) { setError(e.message); } finally { setBusy(false); }
  }
  const visible = (tab==="favorites" ? catalog.filter(p=>favorites.includes(p.product_id))
    : tab==="recommendations" ? recommendations : results).filter(p=>tab!=="catalog" || !category || p.category===category);
  const categories = [...new Set(catalog.map(p=>p.category).filter(Boolean))].sort();
  const pageSize = 9;
  const pageCount = Math.max(1, Math.ceil(visible.length/pageSize));
  const currentPage = Math.min(page,pageCount);
  const pageItems = visible.slice((currentPage-1)*pageSize,currentPage*pageSize);
  const noRelevant = tab==="catalog" && submitted && visible.length>0 && visible.every(p=>p.predicted_label==="I");
  return <div className="app-shell">
    <main className="workspace">
      <section className="hero"><div><p className="eyebrow">ESPACE CLIENT</p><h1>Trouvez le produit qui vous convient.</h1><p>Explorez le catalogue, recherchez par intention et comparez les produits à partir des avis disponibles.</p></div>
        <div className="hero-stat"><span>Corpus réel</span><strong>{catalog.length}</strong><span>produits historiques</span><small>Datafiniti · Usage non commercial</small></div>
      </section>
      <form className="search-panel" onSubmit={search}>
        <label className="search-field"><span>⌕</span><input aria-label="Recherche de produits" value={query} maxLength={500} onChange={e=>setQuery(e.target.value)} placeholder="Ex. wireless headphones, Bluetooth speaker…" /></label>
        <select aria-label="Méthode de recherche" value={method} onChange={e=>setMethod(e.target.value)}>{methods.map(m=><option key={m}>{m}</option>)}</select>
        <button className="btn primary" disabled={busy}>Rechercher</button>
      </form>
      <div className="toolbar">
        <div className="tabs">{[["catalog","Catalogue"],["favorites","Favoris ("+favorites.length+")"],["recommendations","Pour vous"]].map(([key,label])=>
          <button key={key} disabled={busy} className={tab===key?"selected":""} onClick={()=>{setTab(key);setPage(1);setMessage("");setError("");}}>{label}</button>)}</div>
        {tab==="catalog" && <select aria-label="Catégorie" value={category} onChange={e=>{setCategory(e.target.value);setPage(1);}}><option value="">Toutes les catégories</option>{categories.map(c=><option key={c}>{c}</option>)}</select>}
      </div>
      <section className="section-title"><div><p className="eyebrow">{tab==="recommendations"?"PROFIL SÉMANTIQUE SBERT":"EXPLORER"}</p><h2>{tab==="favorites"?"Vos favoris":tab==="recommendations"?"Recommandations personnalisées":submitted?"Résultats : "+submitted:"Tous les produits"}</h2></div><span className="muted">{visible.length} produits</span></section>
      {error && <p role="alert" className="notice error">{error}</p>}
      {message && <p className="notice">{message}</p>}
      {busy && <p role="status" className="notice">Chargement des données et modèles…</p>}
      {!busy && !error && visible.length===0 && <p className="notice">Aucun produit à afficher.</p>}
      {noRelevant && <p className="notice">Aucun résultat jugé pertinent par le modèle. Essayez une autre recherche.</p>}
      <div className="products-grid">{pageItems.map(p=><ProductCard key={p.product_id} p={p} favorites={favorites} toggle={toggleFavorite} selected={selected} select={select} inspect={setDetail}/>)}</div>
      {pageCount>1 && <nav className="pagination" aria-label="Pagination du catalogue">
        <button className="btn secondary" disabled={currentPage===1} onClick={()=>setPage(currentPage-1)}>Précédent</button>
        <span>Page {currentPage} / {pageCount}</span>
        <button className="btn secondary" disabled={currentPage===pageCount} onClick={()=>setPage(currentPage+1)}>Suivant</button>
      </nav>}
      <footer>MarketMind AI · ENSA Béni Mellal · NLP & Text Mining<br/>Données historiques : Datafiniti, <a href="https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics" target="_blank" rel="noreferrer">source</a> · <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noreferrer">CC BY-NC-SA 4.0</a> · données nettoyées et adaptées.</footer>
    </main>
    {selected.length>0 && <aside className="compare-dock"><strong>{selected.length}/3 produits sélectionnés</strong><button className="btn primary" disabled={selected.length<2 || busy} onClick={compare}>Comparer</button><button className="btn secondary" onClick={()=>{setSelected([]);setComparison(null);}}>Effacer</button></aside>}
    {comparison && <div className="overlay"><section className="dialog" role="dialog" aria-modal="true" aria-label="Comparateur"><button className="close" onClick={()=>setComparison(null)} aria-label="Fermer">×</button><p className="eyebrow">F07 / Comparateur</p><h2>Comparaison des produits</h2>
      <div className="table-scroll"><table><thead><tr><th>Critère</th>{comparison.items.map(p=><th key={p.product_id}>{p.title}</th>)}</tr></thead><tbody>
        {[["Marque",p=>details(p).brand],["Catégorie",p=>p.category],["Prix",price],["Note moyenne",p=>p.average_rating?.toFixed(2)],["Nombre d’avis",p=>fmt(p.rating_number)],["Fabricant",p=>details(p).manufacturer],["Couleur",p=>details(p).colors],["Poids",p=>details(p).weight]].map(([name,get])=><tr key={name}><th>{name}</th>{comparison.items.map(p=><td key={p.product_id}>{get(p)||"Non renseigné"}</td>)}</tr>)}
      </tbody></table></div><p className="muted">{comparison.price_note}</p></section></div>}
    {detail && <div className="overlay"><section className="dialog" role="dialog" aria-modal="true" aria-label="Détails produit"><button className="close" aria-label="Fermer" onClick={()=>setDetail(null)}>×</button><p className="eyebrow">Fiche produit / F08</p><h2>{detail.title}</h2>
      <div className="detail-meta"><span>Note : {detail.average_rating?.toFixed(2) || "—"}/5</span><span>{fmt(detail.rating_number)} avis</span><span>Prix : {price(detail)}</span></div>
      <dl className="specs">{Object.entries(details(detail)).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{String(v)}</dd></div>)}</dl>
      {detailBusy && <p role="status">Analyse des avis…</p>}{detailError && <p role="alert" className="notice error">{detailError}</p>}
      {insights && <section className="insight-panel"><p className="eyebrow">Analyse de {fmt(insights.review_count)} avis</p><h3>{insights.source==="seller"?"Insights Seller":"Synthèse descriptive des avis"}</h3><p className="muted text-sm">{insights.method}</p>
        <div style={{width:"100%",height:200}}><ResponsiveContainer><BarChart data={Object.entries(insights.sentiment_counts || {}).map(([name,count])=>({name,count}))}><XAxis dataKey="name"/><YAxis allowDecimals={false}/><Tooltip/><Bar dataKey="count" fill="#167b79" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div>
        <Terms title={insights.source==="seller"?"Aspects positifs":"Termes fréquents des avis 4–5 étoiles"} items={insights.positive_aspects}/><Terms title={insights.source==="seller"?"Aspects négatifs":"Termes fréquents des avis 1–2 étoiles"} items={insights.negative_aspects}/><Terms title="Mots-clés" items={insights.keywords}/>
        {Array.isArray(insights.evidence) && insights.evidence.length>0 && <section className="review-evidence">
          <h4>Extraits d'avis vérifiés par Seller</h4>
          {insights.evidence.map((e,i)=><blockquote key={e.review_id+"-"+i} lang="en"><strong>{e.aspect} · {e.polarity==="positive"?"positif":"négatif"}</strong><p>{e.excerpt}</p></blockquote>)}
        </section>}
        {insights.warning && <p className="notice">{insights.warning}</p>}
      </section>}
      {complements && <section className="insight-panel"><h3>Produits complémentaires</h3>
        {complements.message && <p className="muted">{complements.message}</p>}
        {complements.available && Array.isArray(complements.items) && complements.items.length>0 && <ul>{complements.items.map(item=><li key={item.product_id}>{item.title || item.product_id}</li>)}</ul>}
      </section>}
    </section></div>}
  </div>;
}
