"""Préparation locale des avis. Aucune donnée client ne doit être ajoutée à Git."""
import argparse, gzip, hashlib, html, json, re, unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import simplemma
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, accuracy_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

SEED = 42
LABELS = ['negative','neutral','positive']
ROOT = Path(__file__).resolve().parents[1]
STOP = ENGLISH_STOP_WORDS - {'no','nor','not','never','nothing','neither','without'}

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def checksum(path):
    with open(path,'rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def clean(s):
    s = unicodedata.normalize('NFKC',html.unescape(str(s or ''))).replace('’',"'")
    s = re.sub(r"<[^>]*>|https?://\S+|www\.\S+|\S+@\S+|@\w+|\+?\d[\d ().-]{7,}\d", " ", s)
    return " ".join(s.replace('#','').split())

def lexical(s, lemma=True):
    s = s.lower().replace("can't","can not").replace("won't","will not").replace("n't"," not")
    words = re.findall(r"[a-z0-9]+",s)
    if lemma:
        words = [simplemma.lemmatize(w,lang='en') for w in words if w not in STOP]
    return ' '.join(words)

def rows(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path,'rt',encoding='utf8') as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)

def collect(meta, reviews, n_products, n_a, n_b, detect):
    """Lecture progressive. Sélection par ordre du fichier, à documenter comme limite."""
    products, audit = {}, Counter()
    for m in meta:
        p = m.get('parent_asin')
        if p:
            products[str(p)] = dict(product_id=str(p),title=clean(m.get('title')) or None,
                description=clean(' '.join(m.get('description') or [])) or None,
                features=[clean(x) for x in m.get('features') or []] or None,
                category=m.get('main_category'),price=pd.to_numeric(m.get('price'),errors='coerce'))
        if len(products)>=max(50000,10*n_products):
            break
    seen, a_ids, b_ids, a, b = set(),set(),set(),[],[]
    for r in reviews:
        audit['read']+=1
        p=str(r.get('parent_asin') or '')
        raw=r.get('text') or ''
        s=clean(raw)
        key=digest(lexical(s,False))
        if not p or not lexical(s,False):
            audit['empty']+=1
            continue
        if key in seen:
            audit['duplicate']+=1
            continue
        if p not in products:
            audit['no_metadata']+=1
        if p in a_ids or (p in products and len(a_ids)<n_products and p not in b_ids):
            target=a
            if len(a)>=n_a or (p in a_ids and n_a-len(a)<=n_products-len(a_ids)):
                continue
        else:
            target=b
            if len(b)>=n_b or r.get('rating') not in (1,2,3,4,5):
                continue
        if detect(s)!='en':
            audit['language']+=1
            continue
        seen.add(key)
        (a_ids if target is a else b_ids).add(p)
        row=dict(product_id=p, review_id=digest(p+'|'+key),text=s,
                 timestamp=r.get('timestamp'),raw_words=len(raw.split()),raw_chars=len(raw))
        if target is b:
            row['label']=LABELS[0 if r['rating']<3 else 1 if r['rating']==3 else 2]
        target.append(row)
        if len(a)>=n_a and len(b)>=n_b:
            break
    if not a or not b:
        raise ValueError("Corpus insuffisant. Vérifier la jointure et les filtres.")
    catalog=pd.DataFrame([products[p] for p in sorted(a_ids)])
    return catalog,pd.DataFrame(a),pd.DataFrame(b),dict(audit)

def prepare(catalog,a,b,out):
    for frame in (a,b):
        frame['lexical']=frame.text.map(lexical)
        frame['key']=frame.text.map(lambda s:digest(lexical(s,False)))
    if not set(a.product_id)<=set(catalog.product_id) or not catalog.product_id.is_unique:
        raise ValueError('Jointure catalogue invalide')
    if set(a.product_id)&set(b.product_id) or pd.concat([a,b]).key.duplicated().any():
        raise ValueError('Fuite de produit ou de texte')
    for i in range(100):
        splitter=GroupShuffleSplit(n_splits=1,test_size=.30,random_state=SEED+i)
        train,rest=next(splitter.split(b,groups=b.product_id))
        half=GroupShuffleSplit(n_splits=1,test_size=.5,random_state=SEED+i)
        val,test=next(half.split(rest,groups=b.iloc[rest].product_id))
        b['split']='train'
        b.loc[b.index[rest[val]],'split']='validation'
        b.loc[b.index[rest[test]],'split']='test'
        if all(set(g.label)==set(LABELS) for _,g in b.groupby('split')):
            break
    else:
        raise ValueError('Les trois classes sont nécessaires dans chaque partition.')
    out.mkdir(exist_ok=True,parents=True)
    for name,frame in [('catalog_A',catalog),('reviews_A',a),('sentiment_B2',b)]:
        frame.to_parquet(out/(name+'.parquet'),index=False)
    train=b[b.split=='train']
    sample=pd.concat([g.sample(min(50,len(g)),random_state=SEED) for _,g in train.groupby('label')])
    blind=sample[['review_id','text']].sample(frac=1,random_state=SEED)
    blind['manual']=''
    blind['mixed']=''
    blind.to_json(out/'blind.json',orient='records',force_ascii=False,indent=2)
    counts=pd.crosstab(b.split,b.label)
    counts.to_csv(out/'classes.csv')
    return counts

def report(a,b,out):
    stats=[]
    for name,df in [('A2',a),('B2',b)]:
        for col in ('text','lexical'):
            words=[s.lower().split() for s in df[col]]
            bigrams=Counter(' '.join(pair) for w in words for pair in zip(w,w[1:]))
            stats.append(dict(corpus=name,version=col,rows=len(df),empty=int(df[col].eq('').sum()),
                duplicates=int(df[col].duplicated().sum()),raw_mean_words=float(df.raw_words.mean()),
                mean_words=float(np.mean(list(map(len,words)))),vocab=len({t for w in words for t in w}),
                bigrams=bigrams.most_common(10)))
    (out/'eda.json').write_text(json.dumps(stats,indent=2),encoding='utf8')

def audit_labels(out):
    data=pd.read_json(out/'blind.json',dtype={'review_id':str})
    b=pd.read_parquet(out/'sentiment_B2.parquet')
    train=b[b.split=='train']
    if not data.manual.isin(LABELS).all() or not data.review_id.is_unique or data.empty:
        raise ValueError('Compléter la lecture à l’aveugle avant de mesurer l’accord.')
    expected=pd.concat([g.sample(min(50,len(g)),random_state=SEED) for _,g in train.groupby('label')])
    if set(data.review_id)!=set(expected.review_id):
        raise ValueError('Échantillon modifié')
    joined=data.merge(train,on=['review_id','text'],validate='one_to_one')
    if len(joined)!=len(data):
        raise ValueError('Textes modifiés')
    return joined.manual.eq(joined.label).groupby(joined.label).mean()

def baselines(b,out):
    if b.groupby('product_id').split.nunique().max()!=1 or b.key.duplicated().any():
        raise ValueError('Partitions non indépendantes')
    train=b[b.split=='train']
    val=b[b.split=='validation']
    results=[]
    for name,vec,clf in [
        ('bow_nb',CountVectorizer(),MultinomialNB()),
        ('tfidf_lr',TfidfVectorizer(),LogisticRegression(max_iter=1000,random_state=SEED)),
        ('tfidf_svm',TfidfVectorizer(),LinearSVC(random_state=SEED))]:
        pipe=make_pipeline(vec,clf)
        pipe.fit(train.lexical,train.label)
        pred=pipe.predict(val.lexical)
        results.append(dict(model=name,split='validation',accuracy=accuracy_score(val.label,pred),
            macro_f1=f1_score(val.label,pred,labels=LABELS,average='macro',zero_division=0)))
        joblib.dump(pipe,out/(name+'.joblib'))
    pd.DataFrame(results).to_csv(out/'metrics.csv',index=False)
    return results

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('step',choices=['prepare','train'])
    parser.add_argument('--rights-ref',help='Référence documentée de la permission applicable')
    parser.add_argument('--full',action='store_true')
    parser.add_argument('--catalog-sha',help='Empreinte vérifiée sur le deuxième PC')
    args=parser.parse_args()
    raw=ROOT/'data/raw'
    out=ROOT/'data/processed/seller'
    manifest=ROOT/'data/manifest.json'
    if args.step=='train':
        record=json.loads(manifest.read_text())
        for filename,sha in record['exports'].items():
            if checksum(out/filename)!=sha:
                raise ValueError('Export modifié depuis sa préparation')
        if args.catalog_sha!=record['exports']['catalog_A.parquet']:
            parser.error('Confirmer la même empreinte catalogue sur les deux PC')
        print(audit_labels(out))
        print(baselines(pd.read_parquet(out/'sentiment_B2.parquet'),out))
        return
    if not args.rights_ref or not args.rights_ref.strip():
        parser.error('Documenter les droits avant utilisation')
    if out.exists() or manifest.exists():
        parser.error('Préserver les exports précédents avant de relancer')
    import langid
    paths=[raw/name for name in ('meta_Electronics.jsonl.gz','Electronics.jsonl.gz')]
    targets=(3000,10000,30000) if args.full else (200,1000,2000)
    catalog,a,b,audit=collect(*(rows(p) for p in paths),*targets,lambda s:langid.classify(s)[0])
    print(prepare(catalog,a,b,out))
    report(a,b,out)
    record=dict(source='https://amazon-reviews-2023.github.io/',version='Amazon Reviews 2023',
        date=datetime.now(timezone.utc).isoformat(),rights=args.rights_ref,seed=SEED,
        selection='Electronics, langid=en, ordre source, métadonnées limitées à 50000 produits',
        targets=targets,counts=[len(catalog),len(a),len(b)],audit=audit,
        files={p.name:checksum(p) for p in paths},exports={p.name:checksum(p) for p in out.glob('*.parquet')})
    manifest.write_text(json.dumps(record,indent=2),encoding='utf8')
    print(record)

if __name__=='__main__':
    main()
