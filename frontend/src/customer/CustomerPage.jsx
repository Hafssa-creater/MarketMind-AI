import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Search, Heart, Headphones, Speaker, Mouse, Monitor, Keyboard, Radio, Tablet, Smartphone, Camera, Gamepad2, Cable, Package } from "lucide-react";

const labels = { E: "Exact", S: "Substitute", C: "Complement", I: "Irrelevant" };
const methods = [["Hybrid", "Hybride (BM25 + SBERT)"], ["BM25", "BM25 — mots clés"], ["SBERT", "SBERT — sémantique"], ["TF-IDF", "TF-IDF"]];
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
// Les photos documentées sont séparées du corpus scientifique gelé.
function documentedPhoto(p, photos, photoLinks) {
  const entry = photos?.[p.product_id];
  const candidates = referencedPhotos(p, photoLinks);
  if (entry && typeof entry.src === "string" &&
      typeof entry.source === "string" && entry.source.trim() &&
      typeof entry.license === "string" && entry.license.trim() &&
      (/^\/product-images\/[\w.-]+\.(?:webp|png|jpe?g|avif)$/i.test(entry.src) ||
       (/^https:\/\//i.test(entry.src) && candidates.includes(entry.src)))) {
    return entry;
  }
  return null;
}
function referencedPhotos(p, photoLinks) {
  const entry = photoLinks?.[p.product_id];
  if (!entry || entry.title !== p.title || !Array.isArray(entry.urls)) return [];
  return entry.urls.filter(value => {
    try {
      const parsed = new URL(value);
      return ["https:", "http:"].includes(parsed.protocol) && !parsed.username && !parsed.password;
    } catch { return false; }
  });
}
function categoryIcon(title) {
  const text = (title || "").toLowerCase();
  if (/headphone|earbud|headset|earphone/.test(text)) return Headphones;
  if (/speaker|subwoofer|soundbar|sound system|stereo/.test(text)) return Speaker;
  if (/mouse|trackball/.test(text)) return Mouse;
  if (/keyboard|type cover/.test(text)) return Keyboard;
  if (/tablet|ipad|surface/.test(text)) return Tablet;
  if (/smartphone|mobile phone|iphone|galaxy phone/.test(text)) return Smartphone;
  if (/radio|walkie|two-way/.test(text)) return Radio;
  if (/camera|camcorder/.test(text)) return Camera;
  if (/gaming controller|gamepad|joystick/.test(text)) return Gamepad2;
  if (/cable|charger|adapter/.test(text)) return Cable;
  if (/monitor|television|\btv\b|display/.test(text)) return Monitor;
  return Package;
}
// Aperçu externe limité au poste de démonstration. Les sources autorisées
// dans product-images.json restent prioritaires, y compris hors du localhost.
const photoHosts = new Set([
  "pisces.bbystatic.com", "images-na.ssl-images-amazon.com",
  "ecx.images-amazon.com", "i5.walmartimages.com", "static.bhphoto.com",
  "i.ebayimg.com", "images.frys.com", "ll-us-i5.wal.co", "webobjects2.cdw.com"
]);
const maxExternalAttempts = 12;
function isLocalPreview() {
  return typeof window !== "undefined" &&
    ["localhost", "127.0.0.1", "[::1]", "::1"].includes(window.location.hostname);
}
function externalPhotoCandidates(p, photoLinks, limit = maxExternalAttempts) {
  if (!isLocalPreview()) return [];
  const groups = new Map();
  const seen = new Set();
  for (const reference of referencedPhotos(p, photoLinks)) {
    const url = new URL(reference);
    if (!photoHosts.has(url.hostname.toLowerCase()) || url.port) continue;
    // Même référence, chemin inchangé : une image ne transite qu'en HTTPS.
    url.protocol = "https:";
    const src = url.href;
    if (seen.has(src)) continue;
    seen.add(src);
    const host = url.hostname.toLowerCase();
    if (!groups.has(host)) groups.set(host, []);
    groups.get(host).push({src, source: "Référence Datafiniti — " + host, host, preview:true});
  }
  // Essayer plusieurs hébergeurs avant de tenter d'autres photos du même CDN.
  const result = [];
  const lists = [...groups.values()];
  for (let index=0; result.length<limit; index++) {
    let added = false;
    for (const list of lists) {
      if (list[index]) {
        result.push(list[index]); added = true;
        if (result.length>=limit) break;
      }
    }
    if (!added) break;
  }
  return result;
}
// Les anomalies observées dans le catalogue nécessitent un choix visuel.
function photoConcern(p) {
  const title = (p.title || "").trim().toLowerCase();
  if (title === "alpine") return "Titre trop générique : la marque et le modèle exact sont à vérifier.";
  if (title === "bowers & wilkins p7 wired over ear headphones") return "Une référence source montre seulement un câble : vérifier le casque complet.";
  if (title === "flipside 300 backpack (black)") return "Une référence source affiche une image d’attente : vérifier le sac exact.";
  return "";
}
const reviewStorage = "marketmind-photo-review-v1";
function readPhotoReviews() {
  try {
    const value = JSON.parse(localStorage.getItem(reviewStorage) || "{}");
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  } catch { return {}; }
}
// Un choix ne vaut que pour l'identifiant, le titre et l'URL du produit courant.
function localPhotoReview(p, photoLinks, reviews) {
  if (!isLocalPreview()) return null;
  const entry = reviews?.[p.product_id];
  if (!entry || entry.title !== p.title) return null;
  if (entry.status === "hidden") return {status:"hidden"};
  const photo = externalPhotoCandidates(p, photoLinks, Infinity).find(item => item.src === entry.src);
  return entry.status === "selected" ? (photo ? {status:"selected", photo} : {status:"unavailable"}) : null;
}
function ProductPhoto({p, photos, photoLinks, reviews}) {
  const documented = documentedPhoto(p, photos, photoLinks);
  const links = referencedPhotos(p, photoLinks);
  const review = localPhotoReview(p, photoLinks, reviews);
  const concern = photoConcern(p);
  // Une photo refusée ou ambiguë ne revient pas automatiquement.
  const external = review?.status === "selected" ? [{...review.photo, reviewed:true}]
    : review?.status === "hidden" || review?.status === "unavailable" || concern ? [] : externalPhotoCandidates(p, photoLinks);
  const candidates = [...(documented ? [documented] : []), ...external];
  const [failedSources, setFailedSources] = useState([]);
  const photo = candidates.find(item => !failedSources.includes(item.src));
  const Icon = categoryIcon(p.title);
  function reject(src) {
    setFailedSources(previous=>previous.includes(src)?previous:[...previous,src]);
  }
  if (photo) {
    return <figure className="product-photo-frame">
      <img key={photo.src} className="product-photo" src={photo.src} alt={photo.preview && !photo.reviewed ? "Référence visuelle non vérifiée : " + p.title : p.title}
        loading="lazy" decoding="async" referrerPolicy="no-referrer"
        title={photo.source + (photo.license ? " · " + photo.license : " · aperçu externe local")}
        onError={()=>reject(photo.src)}
        onLoad={event=>{if(photo.preview && (event.currentTarget.naturalWidth<32 || event.currentTarget.naturalHeight<32))reject(photo.src);}}/>
      {photo.preview
        ? <figcaption className="photo-credit" title="Référence Datafiniti ; les droits de la photo ne sont pas vérifiés.">Source : {photo.host} · {photo.reviewed?"Choix visuel local":"À vérifier"}</figcaption>
        : <figcaption className="photo-credit" title={photo.source+" · "+photo.license}>{photo.source}</figcaption>}
    </figure>;
  }
  return <div className="photo-fallback">
    <Icon size={56} strokeWidth={1.4} aria-hidden="true"/>
    {review?.status === "hidden" ? <span>Photo écartée</span>
    : ["selected","unavailable"].includes(review?.status) ? <span>Photo sélectionnée indisponible</span>
    : concern && links.length ? <span title={concern}>Photo à vérifier</span>
    : links.length ? <>
      <span>Photo source indisponible</span>
      <a className="photo-source" href={links[0]} target="_blank" rel="noopener noreferrer">Lien d'origine</a>
    </> : <span>Photo non disponible</span>}
  </div>;
}
function PhotoReview({p, photoLinks, reviews, onSave, onClose}) {
  const candidates = externalPhotoCandidates(p, photoLinks, Infinity);
  const selected = localPhotoReview(p, photoLinks, reviews);
  const [index,setIndex] = useState(() => Math.max(0,candidates.findIndex(x=>x.src===selected?.photo?.src)));
  const [loadResult,setLoadResult] = useState(null);
  const photo = candidates[index];
  const loaded = !!photo && loadResult?.src===photo.src && loadResult.ok;
  const failed = !!photo && loadResult?.src===photo.src && !loadResult.ok;
  function move(next) { setLoadResult(null); setIndex(next); }
  return <section className="photo-review" aria-label="Vérification locale de la photo">
    <h3>Vérifier la photo du produit</h3>
    <p className="muted">Choisis une image du modèle exact, pas un accessoire ou un emballage seul. Cette vérification visuelle ne confirme pas les droits de réutilisation.</p>
    {photoConcern(p) && <p className="notice">{photoConcern(p)}</p>}
    {photo ? <>
      <div className="photo-review-image">
        {!failed ? <img key={photo.src} src={photo.src} alt={"Référence candidate pour "+p.title} referrerPolicy="no-referrer"
          onLoad={e=>setLoadResult({src:photo.src,ok:e.currentTarget.naturalWidth>=32&&e.currentTarget.naturalHeight>=32})}
          onError={()=>setLoadResult({src:photo.src,ok:false})}/> : <span className="muted">Référence indisponible. Essaie la suivante.</span>}
      </div>
      <p className="muted photo-review-count" role="status">{index+1}/{candidates.length} · {photo.host}{!loaded&&!failed?" · Chargement…":""}</p>
      <div className="photo-review-actions">
        <button className="btn secondary" type="button" disabled={index===0} onClick={()=>move(index-1)}>Précédente</button>
        <button className="btn secondary" type="button" disabled={index+1>=candidates.length} onClick={()=>move(index+1)}>Suivante</button>
        <button className="btn primary" type="button" disabled={!loaded} onClick={()=>onSave({status:"selected",src:photo.src})}>Retenir cette photo</button>
      </div>
    </> : <p className="notice">Aucune référence d'image disponible.</p>}
    <div className="photo-review-actions">
      <button className="btn secondary" type="button" onClick={()=>onSave({status:"hidden"})}>Masquer la photo</button>
      <button className="btn secondary" type="button" onClick={onClose}>Annuler</button>
    </div>
  </section>;
}
function ProductCard({ p, photos, photoLinks, reviews, favorites, toggle, selected, select, inspect }) {
  return <article className={"product-card"+(selected.includes(p.product_id)?" product-selected":"")}>
    <div className="product-visual">
      <span className="tag" title={photoConcern(p) || "Marque issue des métadonnées Datafiniti"}>{p.title.trim().toLowerCase()==="alpine" ? "Marque à vérifier" : details(p).brand || "Electronics"}</span>
      <button className={"heart " + (favorites.includes(p.product_id) ? "active" : "")}
        aria-label={favorites.includes(p.product_id) ? "Retirer des favoris" : "Ajouter aux favoris"}
        aria-pressed={favorites.includes(p.product_id)} onClick={() => toggle(p.product_id)}>
        <Heart size={20} aria-hidden="true" fill={favorites.includes(p.product_id)?"currentColor":"none"}/>
      </button>
      <ProductPhoto key={p.product_id+":"+JSON.stringify(reviews[p.product_id]||null)} p={p} photos={photos} photoLinks={photoLinks} reviews={reviews}/>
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
  const [photos,setPhotos] = useState({});
  const [photoLinks,setPhotoLinks] = useState({});
  const [photoReviews,setPhotoReviews] = useState(readPhotoReviews);
  const [photoReviewOpen,setPhotoReviewOpen] = useState(false);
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
    fetch("/product-images.json",{signal:controller.signal})
      .then(r=>r.ok?r.json():{})
      .then(data=>{if(!controller.signal.aborted && data && typeof data==="object" && !Array.isArray(data))setPhotos(data);})
      .catch(()=>{}); // L'absence du manifeste visuel ne bloque jamais le catalogue.
    fetch("/product-image-links.json",{signal:controller.signal})
      .then(r=>r.ok?r.json():{})
      .then(data=>{if(!controller.signal.aborted && data && typeof data==="object" && !Array.isArray(data))setPhotoLinks(data);})
      .catch(()=>{});
    return ()=>controller.abort();
  }, []);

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
      .then(data => { if (!controller.signal.aborted) { setRecommendations(data.items); setMessage(data.message || ""); } })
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

  // Les choix visuels sont enregistrés sur ce navigateur uniquement.
  function savePhotoReview(choice) {
    if (!detail || !isLocalPreview()) return;
    const updated = {...photoReviews,[detail.product_id]:{title:detail.title,...choice}};
    setPhotoReviews(updated);
    try { localStorage.setItem(reviewStorage,JSON.stringify(updated)); }
    catch { setMessage("Choix appliqué pour cette session ; stockage local indisponible."); }
    setPhotoReviewOpen(false);
  }
  function inspectProduct(p) { setPhotoReviewOpen(false); setDetail(p); }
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
      <section className="hero"><div><h1>Trouvez le produit qui vous convient.</h1><p>Recherchez, comparez et découvrez les avis clients.</p></div>
        <div className="hero-stat"><strong>{catalog.length}</strong><span>produits historiques<small>Datafiniti</small></span></div>
      </section>
      <form className="search-panel" onSubmit={search}>
        <label className="search-field"><Search size={24} aria-hidden="true"/><input aria-label="Recherche de produits" value={query} maxLength={500} onChange={e=>setQuery(e.target.value)} placeholder="Ex. wireless headphones, Bluetooth speaker…" /></label>
        <select aria-label="Méthode de recherche" value={method} onChange={e=>setMethod(e.target.value)}>{methods.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>
        <button className="btn primary" disabled={busy}>Rechercher</button>
      </form>
      <div className="toolbar">
        <div className="tabs">{[["catalog","Catalogue"],["favorites","Favoris ("+favorites.length+")"],["recommendations","Pour vous"]].map(([key,label])=>
          <button key={key} disabled={busy} className={tab===key?"selected":""} onClick={()=>{setTab(key);setPage(1);setMessage("");setError("");}}>{label}</button>)}</div>
        {tab==="catalog" && <select aria-label="Catégorie" value={category} onChange={e=>{setCategory(e.target.value);setPage(1);}}><option value="">Toutes les catégories</option>{categories.map(c=><option key={c}>{c}</option>)}</select>}
      </div>
      {selected.length>0 && <aside className="compare-dock" aria-label="Comparaison de produits">
        <strong>{selected.length}/3 produits sélectionnés</strong>
        <div><button className="btn primary" disabled={selected.length<2 || busy} onClick={compare}>Comparer</button>
        <button className="btn secondary" onClick={()=>{setSelected([]);setComparison(null);}}>Effacer</button></div>
      </aside>}
      <section className="section-title"><div><h2>{tab==="favorites"?"Vos favoris":tab==="recommendations"?"Recommandations personnalisées":submitted?"Résultats : "+submitted:"Tous les produits"}</h2></div><span className="muted">{visible.length} produits</span></section>
      {error && <p role="alert" className="notice error">{error}</p>}
      {message && <p className="notice">{message}</p>}
      {busy && <p role="status" className="notice">Chargement des données et modèles…</p>}
      {!busy && !error && visible.length===0 && <p className="notice">Aucun produit à afficher.</p>}
      {noRelevant && <p className="notice">Aucun résultat jugé pertinent par le modèle. Essayez une autre recherche.</p>}
      <div className="products-grid">{pageItems.map(p=><ProductCard key={p.product_id} p={p} photos={photos} photoLinks={photoLinks} reviews={photoReviews} favorites={favorites} toggle={toggleFavorite} selected={selected} select={select} inspect={inspectProduct}/>)}</div>
      {pageCount>1 && <nav className="pagination" aria-label="Pagination du catalogue">
        <button className="btn secondary" disabled={currentPage===1} onClick={()=>setPage(currentPage-1)}>Précédent</button>
        <span>Page {currentPage} / {pageCount}</span>
        <button className="btn secondary" disabled={currentPage===pageCount} onClick={()=>setPage(currentPage+1)}>Suivant</button>
      </nav>}
      <footer>MarketMind AI · ENSA Béni Mellal · NLP & Text Mining<br/>Données historiques : Datafiniti, <a href="https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics" target="_blank" rel="noreferrer">source</a> · <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noreferrer">CC BY-NC-SA 4.0</a> · données nettoyées et adaptées.</footer>
    </main>

    {comparison && <div className="overlay"><section className="dialog" role="dialog" aria-modal="true" aria-label="Comparateur"><button className="close" onClick={()=>setComparison(null)} aria-label="Fermer">×</button><p className="eyebrow">F07 / Comparateur</p><h2>Comparaison des produits</h2>
      <div className="table-scroll"><table><thead><tr><th>Critère</th>{comparison.items.map(p=><th key={p.product_id}>{p.title}</th>)}</tr></thead><tbody>
        {[["Marque",p=>details(p).brand],["Catégorie",p=>p.category],["Prix",price],["Note moyenne",p=>p.average_rating?.toFixed(2)],["Nombre d’avis",p=>fmt(p.rating_number)],["Fabricant",p=>details(p).manufacturer],["Couleur",p=>details(p).colors],["Poids",p=>details(p).weight]].map(([name,get])=><tr key={name}><th>{name}</th>{comparison.items.map(p=><td key={p.product_id}>{get(p)||"Non renseigné"}</td>)}</tr>)}
      </tbody></table></div><p className="muted">{comparison.price_note}</p></section></div>}
    {detail && <div className="overlay"><section className="dialog" role="dialog" aria-modal="true" aria-label="Détails produit"><button className="close" aria-label="Fermer" onClick={()=>setDetail(null)}>×</button><p className="eyebrow">Fiche produit / F08</p><h2>{detail.title}</h2>
      {photoReviewOpen
        ? <PhotoReview key={detail.product_id} p={detail} photoLinks={photoLinks} reviews={photoReviews} onSave={savePhotoReview} onClose={()=>setPhotoReviewOpen(false)}/>
        : <>
          <div className="detail-photo"><ProductPhoto key={detail.product_id+":"+JSON.stringify(photoReviews[detail.product_id]||null)} p={detail} photos={photos} photoLinks={photoLinks} reviews={photoReviews}/></div>
          {isLocalPreview() && !documentedPhoto(detail,photos,photoLinks) && referencedPhotos(detail,photoLinks).length>0 &&
            <div className="photo-review-entry"><button className="btn secondary" type="button" onClick={()=>setPhotoReviewOpen(true)}>Vérifier / choisir la photo</button>
              {photoConcern(detail) && <small className="muted">{photoConcern(detail)}</small>}</div>}
        </>}
      <div className="detail-meta"><span>Note : {detail.average_rating?.toFixed(2) || "—"}/5</span><span>{fmt(detail.rating_number)} avis</span><span>Prix : {price(detail)}</span></div>
      <dl className="specs">{Object.entries(details(detail)).map(([k,v])=><div key={k}><dt>{k==="brand" && detail.title.trim().toLowerCase()==="alpine" ? "Marque source (à vérifier)" : k}</dt><dd>{String(v)}</dd></div>)}</dl>
      {detailBusy && <p role="status">Analyse des avis…</p>}{detailError && <p role="alert" className="notice error">{detailError}</p>}
      {insights && <section className="insight-panel"><p className="eyebrow">Analyse de {fmt(insights.review_count)} avis</p><h3>{insights.source==="seller"?"Insights Seller":"Synthèse descriptive des avis"}</h3><p className="muted text-sm">{insights.source==="seller"?"Distribution des sentiments prédits, et indices d’aspects extraits des avis.":insights.method}</p>
        <div style={{width:"100%",height:200}}><ResponsiveContainer><BarChart data={Object.entries(insights.sentiment_counts || {}).map(([name,count])=>({name,count}))}><XAxis dataKey="name"/><YAxis allowDecimals={false}/><Tooltip/><Bar dataKey="count" fill="#167b79" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div>
        <Terms title={insights.source==="seller"?"Aspects positifs":"Termes fréquents des avis 4–5 étoiles"} items={insights.positive_aspects}/><Terms title={insights.source==="seller"?"Aspects négatifs":"Termes fréquents des avis 1–2 étoiles"} items={insights.negative_aspects}/><Terms title="Mots-clés" items={insights.keywords}/>
        {Array.isArray(insights.evidence) && insights.evidence.length>0 && <section className="review-evidence">
          <h4>Extraits d’avis associés aux aspects Seller</h4>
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
