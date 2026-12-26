"""Lecture seule des exports Seller. Aucun texte brut dans le tableau de bord."""
from collections import Counter
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Literal
import pandas as pd
from fastapi import APIRouter, HTTPException
from backend.common.seller_delivery import validate_release

DATA = Path(__file__).resolve().parents[2] / "data/processed"
router = APIRouter(prefix="/api/seller", tags=["Seller"])
fallback = APIRouter(prefix="/api/products")
facts = {"Son": r"speakers?|headphones|stereo|audio", "Image": r"1080p|FHD|LED",
         "Connexion": r"Bluetooth|wireless", "Autonomie et charge":r"rechargeable|charger",
         "Ergonomie":r"mouse|backpack|type cover|headphones"}
actions = {"Son":"Tester le son à plusieurs volumes et documenter les réglages.",
           "Connexion":"Vérifier la compatibilité et publier les étapes de connexion.",
           "Ergonomie":"Faire tester la prise en main et préciser les dimensions vérifiées.",
           "Autonomie et charge":"Mesurer la durée de charge et l’autonomie en conditions décrites.",
           "Prix":"Comparer les prix à équipement équivalent avant de revoir le tarif.",
           "Installation":"Rejouer l’installation et illustrer les étapes difficiles.",
           "Performance":"Reproduire les ralentissements signalés avant de contacter le fournisseur.",
           "Utilisation":"Tester le parcours de première utilisation et compléter la notice.",
           "Image":"Contrôler le rendu avec plusieurs sources et préciser les réglages.",
           "Fiabilité":"Vérifier les incidents auprès du service après-vente."}

def suggestions(title, info):
    result = []
    for e in info["evidence"]:
        a, p = e["aspect"], e["polarity"]
        n = next((x["review_count"] for x in info[p+"_aspects"] if x["aspect"]==a),0)
        if n < 2 or not e["excerpt"].strip():
            continue
        if p == "positive":
            if a not in facts:
                continue
            match = re.search(r"\b("+facts[a]+r")\b", title, re.I)
            if not match:
                continue
            message = f'Conserver « {match[0]} » dans le titre et mettre en avant les retours sur ce thème.'
        elif a in actions:
            message = actions[a]
        else:
            continue
        result.append(dict(aspect=a, polarity=p, count=n, excerpt=e["excerpt"], message=message))
    return result

@lru_cache(maxsize=1)
def load():
    # Validation scientifique et technique au chargement initial (mis en cache).
    validate_release(DATA.parents[1])
    def read(name):
        return pd.read_parquet(DATA / (name+".parquet"))
    cat = read("catalog_A").set_index("product_id")
    pred = read("sentiment_A2_predictions")
    info = read("product_insights").set_index("product_id")
    if not pred.review_id.is_unique or not set(pred.product_id)<=set(cat.index) or set(info.index)!=set(cat.index):
        raise ValueError("Jointure invalide")
    products, details = [], {}
    pred["day"] = pd.to_datetime(pred.timestamp,utc=True).dt.strftime("%Y-%m-%d").fillna("")
    for pid, item in cat.iterrows():
        rows = pred[pred.product_id==pid]
        record = dict(product_id=pid, source="seller", method="Insights Seller",review_count=len(rows))
        for key in ("sentiment_counts","positive_aspects","negative_aspects","keywords","evidence"):
            record[key] = json.loads(info.loc[pid,key])
        if len(rows)!=info.loc[pid,"review_count"] or Counter(rows.sentiment)!=Counter(record["sentiment_counts"]):
            raise ValueError("Totaux F08 incohérents")
        details[pid] = record
        counts = [[d,s,int(n)] for (d,s),n in rows.groupby(["day","sentiment"]).size().items()]
        products.append(dict(id=pid,title=item.title,rows=counts,terms=record["keywords"],
                             suggestions=suggestions(item.title,record)))
    return sorted(products,key=lambda x:-details[x["id"]]["review_count"]),details

def snapshot():
    try:
        return load()
    except (OSError,ValueError,KeyError) as exc:
        raise HTTPException(503,"Vérifier le catalogue, les avis et la livraison Seller finale dans data/processed.") from exc

@fallback.get("/{product_id}/insights")
def insights(product_id:str):
    if product_id not in snapshot()[1]:
        raise HTTPException(404,"Produit inconnu")
    return snapshot()[1][product_id]

def select(products,product_id=None,start=None,end=None,sentiment=None):
    if start and end and start>end:
        raise HTTPException(422,"Période inversée")
    out = []
    for p in products:
        if product_id and p["id"]!=product_id:
            continue
        rows = [(d,s,n) for d,s,n in p["rows"] if (not sentiment or sentiment==s)
                and (not start or d>=str(start)) and (not end or d and d<=str(end))]
        out.append({**p,"rows":rows})
    if product_id and not out:
        raise HTTPException(404,"Produit inconnu")
    return dict(products=out,total=sum(n for p in out for d,s,n in p["rows"]),
                undated=sum(n for p in out for d,s,n in p["rows"] if not d),
                suggestion_scope="Historique complet du produit")

@router.get("/dashboard")
def dashboard(product_id:str|None=None,start:date|None=None,end:date|None=None,
              sentiment:Literal["positive","negative","neutral"]|None=None):
    return select(snapshot()[0],product_id,start,end,sentiment)

@router.get("/products/{product_id}/suggestions")
def advice(product_id:str):
    p = dashboard(product_id)["products"][0]
    return dict(product_id=product_id,suggestions=p["suggestions"])
