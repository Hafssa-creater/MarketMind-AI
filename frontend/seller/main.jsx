import React, {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'

function Seller() {
  const [status,setStatus]=useState('Vérification du serveur…')
  useEffect(()=>{
    fetch('/api/health').then(r=>r.json()).then(r=>{
      setStatus(r.status==='ok'?'API connectée':'API indisponible')
    }).catch(()=>setStatus('API indisponible'))
  },[])
  return <main>
    <header><strong>MarketMind <em>AI</em></strong><small role="status">{status}</small></header>
    <section><span>ESPACE VENDEUR</span><h1>Analyse des avis</h1>
      <article><h2>En attente du premier catalogue</h2>
      <p>Les sentiments, thèmes et extraits apparaîtront après la validation des données et du modèle.</p></article>
    </section>
  </main>
}
createRoot(document.getElementById('root')).render(<Seller/>)
