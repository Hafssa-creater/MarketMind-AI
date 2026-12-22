import React,{useEffect,useState} from 'react'
import {BarChart,Bar,ResponsiveContainer,CartesianGrid,XAxis,YAxis,Tooltip} from 'recharts'
import {MessageSquareText,Smile,Meh,Frown,RotateCcw,ChevronRight,Lightbulb,Download} from 'lucide-react'
import './seller.css'

const labels={positive:'Positifs',neutral:'Neutres',negative:'Négatifs'}
const palette=['#087f70','#e6aa43','#df695c']
const fmt=n=>n.toLocaleString('fr-FR')
const sum=rows=>rows.reduce((a,r)=>a+r[2],0)
function Dashboard({data}){
 const [id,pick]=useState(''),[sent,filter]=useState(''),[start,from]=useState(''),[end,to]=useState('')
 const product=data.products.find(p=>p.id===id)
 const list=product?[product]:data.products
 const rowsOf=p=>p.rows.filter(([d,s])=>(!start||d>=start)&&(!end||d&&d<=end)&&(!sent||s===sent))
 const rows=list.flatMap(rowsOf),total=sum(rows),years={}
 for(const [date,s,n] of rows){
   if(!date)continue
   const year=date.slice(0,4)
   years[year]??={year,positive:0,neutral:0,negative:0}
   years[year][s]+=n
 }
 const counts=Object.keys(labels).map(k=>sum(rows.filter(r=>r[1]===k)))
 function reset(){pick('');filter('');from('');to('')}
 function csv(){
  const url=URL.createObjectURL(new Blob(['product_id,date,sentiment,count\n'+list.flatMap(p=>rowsOf(p).map(r=>[p.id,...r].join(','))).join('\n')],{type:'text/csv'}))
  const a=document.createElement('a');a.href=url;a.download='MarketMind.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)
 }
 return <main className="seller-page"><div className="heading"><div><small>ANALYSE DES AVIS</small><h1>{product?'Détail produit':'Vue d’ensemble'}</h1></div><button disabled={!total} onClick={csv}><Download size={16}/>Exporter en CSV</button></div>
 <section className="filters"><label>Produit<select value={id} onChange={e=>pick(e.target.value)}><option value="">Tous les produits ({data.products.length})</option>{data.products.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
 <label>Sentiment<select value={sent} onChange={e=>filter(e.target.value)}><option value="">Tous les avis</option>{Object.entries(labels).map(([k,l])=><option value={k} key={k}>{l}</option>)}</select></label>
 <label>Du<input type="date" value={start} onChange={e=>from(e.target.value)}/></label><label>Au<input type="date" value={end} onChange={e=>to(e.target.value)}/></label><button title="Réinitialiser" aria-label="Réinitialiser" onClick={reset}><RotateCcw size={18}/></button></section>
 <div className="cards">{[MessageSquareText,Smile,Meh,Frown].map((Icon,i)=><article key={i} style={{'--tone':palette[i-1]||'#fff'}}><div><Icon size={20}/>{['Avis analysés',...Object.values(labels)][i]}</div><strong>{fmt([total,...counts][i])}</strong>{i>0&&total>0&&<span>{(100*counts[i-1]/total).toFixed(1).replace('.',',')} %</span>}</article>)}</div>
 {!total?<section role="status">{start&&end&&start>end?'La date de début dépasse la date de fin.':'Aucun avis pour ces filtres.'} <button onClick={reset}>Réinitialiser</button></section>:<>
 <div className="grid"><section><h2>Volume annuel</h2><p>Avis datés par sentiment prédit</p>
 <ResponsiveContainer width="100%" height={225}><BarChart data={Object.values(years)} margin={{right:8,top:12}}><CartesianGrid vertical={false} strokeDasharray="4 4"/><XAxis dataKey="year" tickLine={false} axisLine={false}/><YAxis width={43} allowDecimals={false} axisLine={false} tickLine={false}/><Tooltip cursor={{fill:'#eff4f5'}}/>{Object.entries(labels).map(([k,l],i)=><Bar key={k} dataKey={k} name={l} fill={palette[i]} stackId="1" maxBarSize={50} isAnimationActive={false}/>)}</BarChart></ResponsiveContainer>
 <p>{data.undated} avis sans date dans le corpus, exclus du graphique et des périodes bornées.</p></section>
 <section><h2>Répartition des avis</h2><p>Part de chaque sentiment dans la sélection</p>
 <div className="strip">{counts.map((n,i)=><i key={i} style={{width:n/total*100+'%',background:palette[i]}}/>)}</div>
 {counts.map((n,i)=><div className="line" key={i}><i style={{background:palette[i]}}/>{Object.values(labels)[i]}<b>{fmt(n)}</b><span>{(100*n/total).toFixed(1).replace('.',',')} %</span></div>)}<p>Le modèle reconnaît difficilement les avis neutres. Vérifiez les extraits avant d’agir.</p></section></div>
 {!product?<section><h2>Produits par volume d’avis</h2><p>Sélectionnez un produit pour consulter les extraits et les actions proposées.</p>
 {list.map(p=>[p,sum(rowsOf(p))]).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]).map(([p,n])=><button key={p.id} className="item" onClick={()=>{pick(p.id);window.scrollTo(0,0)}}>{p.title}<b>{fmt(n)}</b><ChevronRight size={16}/></button>)}</section>:
 <section><small>HISTORIQUE COMPLET · {sum(product.rows)} AVIS</small><h2>{product.title}</h2>
 <p>Les mots-clés et les recommandations portent sur toute la fiche, indépendamment des filtres de date et de sentiment.</p>
 <div className="terms">{product.terms.map(t=><span key={t.term}>{t.term} · {t.review_count}</span>)}</div>
 <div className="proof">{product.suggestions.map(x=><article key={x.aspect+x.polarity}><small>{x.polarity==='positive'?'ANNONCE':'POINT À VÉRIFIER'}</small><h3>{x.aspect} · {x.count} avis {x.polarity==='positive'?'favorables':'critiques'} sur ce thème</h3><blockquote lang="en">“{x.excerpt}”</blockquote><div><Lightbulb size={18}/>{x.message}</div></article>)}</div>
 {!product.suggestions.length&&<p>Preuves insuffisantes pour proposer une action.</p>}</section>}</>}
 <footer>Datafiniti · CC BY-NC-SA 4.0 · Données historiques 2011–avril 2018, dernière année partielle. Les sentiments sont estimés par BERT. Les thèmes sont détectés par règles.</footer></main>
}

export default function SellerPage(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[attempt,retry]=useState(0)
 useEffect(()=>{
  const controller=new AbortController()
  setError(''); setData(null)
  fetch('/api/seller/dashboard',{signal:controller.signal}).then(async r=>{
   const body=await r.json()
   if(!r.ok)throw new Error(typeof body.detail==='string'?body.detail:'Service Seller indisponible.')
   return body
  }).then(body=>{if(!controller.signal.aborted)setData(body)})
    .catch(e=>{if(!controller.signal.aborted)setError(e.message || 'Service Seller indisponible.')})
  return ()=>controller.abort()
 },[attempt])
 if(error)return <main className="seller-page"><section className="seller-state" role="alert">
  <h1>Analyse des avis indisponible</h1><p>{error}</p>
  <p>Vérifiez FastAPI et les fichiers Parquet Seller dans data/processed.</p>
  <button onClick={()=>retry(n=>n+1)}>Réessayer</button>
 </section></main>
 if(!data)return <main className="seller-page"><section className="seller-state" role="status">Chargement des analyses Seller…</section></main>
 return <Dashboard data={data}/>
}
