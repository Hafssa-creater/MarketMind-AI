# %% Importer les fichiers privés sans modifier les partitions de Hafssa
# Les empreintes sont celles du manifeste Customer a6237a7. Une différence interrompt le calcul avant toute expérience. Le CSV brut est facultatif pour le calcul, mais nécessaire à la documentation de la collecte.
from pathlib import Path
import os, sys, json, hashlib, random, re, html, unicodedata, time, csv
import numpy as np
import pandas as pd
import sklearn, joblib
from IPython.display import display
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.metrics import f1_score, accuracy_score, classification_report, confusion_matrix
import matplotlib.pyplot as plt

INPUT = Path(os.environ['MM_INPUT'])
OUT = Path('out')
OUT.mkdir(exist_ok=True,parents=True)
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
classes = ['negative','neutral','positive']
expected = {"catalog_A.parquet":"78e75cbdade7aae1445845ad6cf18e0ba228580de735258f8f561f261f42d8eb","reviews_A.parquet":"96114eb34595c27eb11aa1a630355d1a4a04f731eb66537e321dc6ec2124bdb6","sentiment_B2.parquet":"584ad8443e03cafd2237db4c8e978e417555bc68740653aa5e4da5725b37a4bc","DatafinitiElectronicsProductData.csv":"2bb2df03dbb6ba78bc2aa075372bce72d4211b781f7cbbfbbd813f91f8123987"}
def locate(name,optional=False):
    paths = sorted(INPUT.rglob(name))
    if not paths and optional: return None
    if len(paths)!=1:
        raise ValueError(f'{name} : {len(paths)} exemplaire(s). Joindre une seule copie dans Input.')
    return paths[0]
def digest(p):
    with p.open('rb') as f:
        return hashlib.sha256(f.read()).hexdigest()
paths = {}
for name,sha in expected.items():
    p = locate(name,optional=name.endswith('.csv'))
    if p is None:
        print('CSV brut absent, contrôle de collecte en attente.')
        continue
    if digest(p)!=sha: raise ValueError(f'Empreinte différente pour {name}. Vérifier la version avec Hafssa.')
    paths[name]=p
cat,a,b = [pd.read_parquet(paths[n+'.parquet']).reset_index(drop=True)
           for n in ('catalog_A','reviews_A','sentiment_B2')]
print('Python',sys.version.split()[0],'pandas',pd.__version__,'sklearn',sklearn.__version__)
print('Catalogue, A2 et B2',len(cat),len(a),len(b))
# %% Vérifier la séparation des produits et des textes
# Les étoiles définissent uniquement les étiquettes faibles de B2. On ne donne au modèle ni le produit, ni le titre, ni la note. Les proportions de Hafssa concernent les groupes de produits. On conserve train, val et test tels quels.
assert cat.product_id.is_unique and set(a.product_id)==set(cat.product_id)
assert set(b.split)=={'train','val','test'}
assert all(set(g.label)==set(classes) for _,g in b.groupby('split'))
both=pd.concat([a.assign(split='A2'),b],ignore_index=True)
assert not both[['review_id','product_id','text']].isna().any().any()
assert both.review_id.is_unique and both.product_id.str.startswith('df:').all()
assert both.groupby('product_id').split.nunique().max()==1
def norm(t): return ' '.join(t.split()).casefold()
assert both.text.map(norm).is_unique
def redact(t):
    t=unicodedata.normalize('NFKC',html.unescape(t)).replace('’',"'")
    t=re.sub(r'<[^>]*>|https?://\S+|www\.\S+|\S+@\S+|@\w+|\+?\d[\d ().-]{7,}\d',' ',t)
    return ' '.join(t.replace('#','').split())
def lex(t):
    t=t.lower().replace("can't","can not").replace("won't","will not").replace("n't"," not")
    return ' '.join(re.findall('[a-z0-9]+',t))
for frame in (a,b):
    frame['clean']=frame.text.map(redact)
    frame['lex']=frame.clean.map(lex)
# Les collisions introduites par la normalisation ne modifient jamais le catalogue ni A2.
# On retire de B2 tous les groupes qui se retrouvent dans plusieurs partitions.
joined=pd.concat([a.assign(split='A2'),b],ignore_index=True)
collisions=joined.groupby('lex').split.nunique()
remove=b.lex.eq('') | b.lex.isin(collisions[collisions>1].index)
excluded=b.loc[remove,'review_id'].tolist()
b=b.loc[~remove].reset_index(drop=True)
assert set(b.split)=={'train','val','test'} and all(set(g.label)==set(classes) for _,g in b.groupby('split'))
print('Avis B2 exclus après normalisation',len(excluded))
print('Avis A2 non exploitables',int(a.lex.eq('').sum()))
tr,va,te=[np.flatnonzero(b.split.eq(s)) for s in ('train','val','test')]
def sample_blind():
    groups=b.iloc[tr].groupby('label',sort=True)
    sample=pd.concat([g.sample(min(50,len(g)),random_state=SEED) for _,g in groups])
    blind=sample[['review_id','clean']].sample(frac=1,random_state=SEED).reset_index(drop=True)
    blind['clean']=blind.clean.map(lambda s:"'"+s if s.startswith(('=','+','-','@')) else s)
    return blind

# %% Mesurer la qualité des étiquettes faibles
# On compare les lectures de Marwa aux étoiles uniquement dans le train. Un désaccord peut révéler un avis mixte, une note incohérente ou une ambiguïté. Il ne mesure pas la performance du classificateur.
ann=pd.read_csv(locate('annotation_complete.csv'),dtype=str,keep_default_na=False,sep=None,engine='python',encoding='utf-8-sig')
blind=sample_blind()
for col in ['manual','mixed']:
    ann[col]=ann[col].str.strip().str.lower()
assert ann.review_id.is_unique and set(ann.review_id)==set(blind.review_id),'Échantillon différent'
assert ann.manual.isin(classes).all() and ann.mixed.isin(['oui','non']).all(),'Compléter manual et mixed'
checked=blind.merge(ann,on=['review_id','clean'],validate='one_to_one')
assert len(checked)==len(blind),'Des textes ont changé'
checked=checked.merge(b.iloc[tr][['review_id','label']],on='review_id',validate='one_to_one')
agreement=checked.assign(accord=checked.manual.eq(checked.label)).groupby('label').accord.agg(['size','mean'])
display(agreement)
agreement.to_csv(OUT/'accord.csv')
checked.loc[checked.manual!=checked.label].to_json(OUT/'desaccords.json',orient='records',force_ascii=False)

for name,d in [('train',b.iloc[tr]),('val',b.iloc[va])]:
    Path(name+'.json').write_text(json.dumps(d.clean.tolist()))
assert not set(b.iloc[tr].lex)&set(b.iloc[va].lex)
