"""Préparer puis évaluer des jugements indépendants sur le catalogue A entier.
Ne crée aucune requête ni annotation. Les corpus smoke sont exclus.
"""
import argparse
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.common.catalog import catalog_frame
from backend.common.seller_delivery import digest, json_file, require, verify_file

QRELS = ROOT / "data/raw/a1/qrels.csv"


def inputs():
    manifest = json_file(ROOT / "data/manifest.json")
    spec = manifest.get("A1")
    require(spec and spec.get("path") == "data/processed/queries_A1.parquet" and
            spec.get("source","").startswith("Requêtes de volontaires"),
            "A1 authentique absent : collecter des requêtes réelles puis utiliser prepare_a1.py --category Electronics.")
    path = ROOT / spec["path"]
    verify_file(path,spec["sha256"])
    queries = pd.read_parquet(path)
    require(len(queries)==spec["rows"] and len(queries)>0 and queries.query_id.is_unique and
            queries[["query_id","query"]].notna().all().all(), "Corpus A1 invalide.")
    b1spec=manifest["B1"]
    verify_file(ROOT/b1spec["path"],b1spec["sha256"])
    norm=lambda s:s.str.lower().str.split().str.join(" ")
    known=set(norm(pd.read_parquet(ROOT/b1spec["path"],columns=["query"])["query"]))
    normalized=norm(queries["query"])
    require(normalized.ne("").all() and normalized.is_unique and not set(normalized)&known,
            "Requêtes vides, dupliquées ou communes avec B1.")
    catalog,cat_digest=catalog_frame()
    grid=queries[["query_id","query"]].merge(catalog[["product_id","title"]],how="cross")
    return grid, queries, catalog, cat_digest, spec["sha256"]


def check_judgments(reference, judgments):
    keys=["query_id","product_id"]
    require(set(keys+["query","title","label"])<=set(judgments.columns), "Colonnes qrels manquantes.")
    require(not judgments.duplicated(keys).any() and judgments.label.isin(["E","S","C","I"]).all(),
            "Jugements incomplets/invalides ou doublons.")
    combined=reference.merge(judgments,on=keys,how="outer",validate="one_to_one",
                             suffixes=("_ref","_given"),indicator=True)
    require(combined["_merge"].eq("both").all(), "Toutes les paires A1 × A doivent être jugées.")
    require(combined.query_ref.eq(combined.query_given).all() and
            combined.title_ref.eq(combined.title_given).all(),
            "Requêtes ou titres modifiés depuis la préparation.")
    return judgments


def evaluate(grid,queries,catalog,cat_digest,a1_digest,annotation_ref):
    require(bool(annotation_ref.strip()),"Référence réelle de l'annotation indépendante requise.")
    judgments=check_judgments(grid,pd.read_csv(QRELS,dtype=str,keep_default_na=False))
    # Imports des modèles seulement quand les jugements sont complets.
    from backend.customer.router import load_models
    from backend.customer.search import METHODS,ranks
    sys.path.insert(0, str(ROOT / "scripts"))
    from evaluate_customer_search import ranking_metrics
    index,_,_,loaded_digest=load_models()
    require(cat_digest==loaded_digest,"Index catalogue différent.")
    records={m:[] for m in METHODS}; skipped=0
    for row in queries.itertuples(index=False):
        by_id=judgments[judgments.query_id==row.query_id].set_index("product_id").label
        labels=[by_id.loc[pid] for pid in index.ids]
        if not any(l in ("E","S") for l in labels):
            skipped+=1
            continue
        scores=index.scores(row.query)
        for method in METHODS:
            order=ranks(scores[method],index.ids); result={}
            for k in (5,10):
                for metric,val in ranking_metrics(labels,order,k).items():
                    result[f"{metric}@{k}"]=val
            records[method].append(result)
    require(skipped<len(queries),"Aucune requête avec produit pertinent E/S : métriques non définies.")
    result={"scope":"A1 authentique, catalogue A complet, jugements indépendants déclarés",
            "annotation_ref":annotation_ref,"a1_sha256":a1_digest,"catalog_sha256":cat_digest,
            "qrels_sha256":digest(QRELS),"queries":len(queries),"products":len(catalog),
            "judgments":len(judgments),"skipped_no_relevant":skipped,
            "selected_before_A1":"Hybrid (sélection validation B1)",
            "methods":{m:pd.DataFrame(rows).mean().to_dict() for m,rows in records.items()}}
    out=ROOT/"data/processed/a1_evaluation.json"
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(pd.DataFrame(result["methods"]).T.round(4))
    print("Évaluation enregistrée :",out)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--evaluate",action="store_true")
    parser.add_argument("--annotation-ref",default="")
    args=parser.parse_args()
    try:
        grid,queries,catalog,cat_digest,a1_digest=inputs()
        if args.prepare:
            require(not QRELS.exists(),f"{QRELS} existe déjà ; ne pas écraser les jugements.")
            QRELS.parent.mkdir(parents=True,exist_ok=True)
            grid.assign(label="").to_csv(QRELS,index=False,encoding="utf-8-sig")
            print(len(grid),"paires à juger par une personne indépendante :",QRELS)
            print("Étiquettes E exact, S substitut, C complément, I non pertinent.")
            print("Ne pas utiliser les prédictions du modèle pour remplir les labels.")
        else:
            evaluate(grid,queries,catalog,cat_digest,a1_digest,args.annotation_ref)
    except (ValueError,OSError,KeyError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__=="__main__":
    main()
