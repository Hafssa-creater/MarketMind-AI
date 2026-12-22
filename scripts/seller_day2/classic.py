from init import *
EVALUATION=False
from sklearn.feature_extraction.text import CountVectorizer,TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
import sys
if sys.platform!="win32": import resource
scores,models,errors=[],{},{}
y=b.label.to_numpy()
def lr(): return LogisticRegression(max_iter=1000,C=1.0,random_state=SEED)
def score(name,predict,start,dim,kind='classique'):
    t=time.perf_counter()
    pred=predict(va)
    seconds=time.perf_counter()-t
    row=dict(model=name,family=kind,dimension=dim,macro_f1=f1_score(y[va],pred,labels=classes,average='macro',zero_division=0),
             accuracy=accuracy_score(y[va],pred),seconds=time.perf_counter()-start,
             predict_ms=1000*seconds/len(va),process_peak_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024 if sys.platform=="linux" else np.nan)
    scores.append(row)
    np.save(OUT/(name+'_val.npy'),np.asarray(pred,dtype=str))
    pd.DataFrame(scores).to_csv(OUT/'validation.csv',index=False)
    print(name,round(row['macro_f1'],4))
def classic(name,vec,clf,kind):
    start=time.perf_counter()
    pipe=make_pipeline(vec,clf).fit(b.lex.iloc[tr],y[tr])
    models[name]=lambda frame:pipe.predict(frame.lex)
    x=vec.transform(b.lex.iloc[tr])
    print('Dimension, fraction nulle et extrait',x.shape,1-x.nnz/np.prod(x.shape),x[0].data[:5])
    joblib.dump(pipe,OUT/(name+'.joblib'))
    score(name,lambda idx:models[name](b.iloc[idx]),start,x.shape[1],kind)
classic('BoW_LR',CountVectorizer(),lr(),'representation')
classic('TFIDF_LR',TfidfVectorizer(),lr(),'representation')
classic('BoW_NB',CountVectorizer(),MultinomialNB(),'classique')
classic('TFIDF_SVM',TfidfVectorizer(),LinearSVC(random_state=SEED),'classique')
display(pd.DataFrame(scores).sort_values('macro_f1',ascending=False))
classic('TFIDF_LR_balanced',TfidfVectorizer(),LogisticRegression(max_iter=1000,class_weight='balanced',random_state=SEED),'pondéré')
classic('TFIDF_SVM_balanced',TfidfVectorizer(),LinearSVC(class_weight='balanced',random_state=SEED),'pondéré')

# %% Expériences avancées et gestion du temps de calcul
# Activer Internet et un GPU si disponible. Les modèles externes nécessitent des téléchargements. Pour une première vérification rapide, passer ADVANCED à False. Une exécution partielle reste signalée. Les mesures de mémoire représentent le pic du processus jusque-là, pas la mémoire exclusive d’un modèle.
import torch, gc, traceback, subprocess, shutil, zipfile
from torch import nn
from gensim.models import Word2Vec, FastText, Doc2Vec
from gensim.models.doc2vec import TaggedDocument
ADVANCED=True
FINE_TUNE=False
device='cpu'
torch.manual_seed(SEED)
print('Calcul',device,torch.__version__)
def attempt(name,fn):
    try: fn()
    except Exception as e:
        errors[name]=str(e)[:350]
        print('Écart à résoudre',name,errors[name])
        (OUT/'ecarts.json').write_text(json.dumps(errors,indent=2))
    finally:
        gc.collect()
        if device=='cuda': torch.cuda.empty_cache()
def dense(name,encode,start):
    x=encode(b.iloc[tr])
    assert x.ndim==2 and len(x)==len(tr) and np.isfinite(x).all()
    print(name,x.shape,x[0,:5],'vecteurs nuls',int((~x.any(axis=1)).sum()))
    np.save(OUT/(name+'_train_features.npy'),x)
    clf=lr().fit(x,y[tr])
    models[name]=lambda frame:clf.predict(encode(frame))
    joblib.dump(clf,OUT/(name+'.joblib'))
    score(name,lambda idx:models[name](b.iloc[idx]),start,x.shape[1],'representation')
def tokens(frame): return [s.split() for s in frame.lex]
train_tokens=tokens(b.iloc[tr])
# %% Vecteurs de mots et de documents
# Word2Vec apprend les contextes locaux. FastText ajoute les sous-mots. GloVe utilise des cooccurrences préentraînées. On moyenne les mots connus, avec un vecteur nul si aucun ne correspond. Doc2Vec infère directement un vecteur par document.
def mean_words(wv,frame):
    result=[]
    for words in tokens(frame):
        known=[wv[w] for w in words if w in wv]
        result.append(np.mean(known,axis=0) if known else np.zeros(wv.vector_size))
    return np.asarray(result,dtype=np.float32)
def words(name):
    start=time.perf_counter()
    if name=='GloVe':
        from gensim.models import KeyedVectors
        wv=KeyedVectors.load_word2vec_format('glove.gz',binary=False)
    else:
        options={'bucket':50000} if name=='FastText' else {}
        wv=(FastText if name=='FastText' else Word2Vec)(sentences=train_tokens,vector_size=100,
              min_count=1,epochs=8,workers=1,seed=SEED,**options).wv
        wv.save(str(OUT/(name+'.kv')))
    valid_words=' '.join(b.lex.iloc[va]).split()
    print(name,'couverture val',sum(w in wv for w in valid_words)/max(len(valid_words),1))
    dense(name,lambda f:mean_words(wv,f),start)
def documents():
    start=time.perf_counter()
    d=Doc2Vec([TaggedDocument(w,[i]) for i,w in enumerate(train_tokens)],vector_size=100,
              min_count=1,epochs=15,workers=1,seed=SEED)
    d.save(str(OUT/'doc2vec.model'))
    def encode(frame):
        d.random.seed(SEED)
        return np.stack([d.infer_vector(w,epochs=15) for w in tokens(frame)])
    dense('Doc2Vec',encode,start)
attempt('Word2Vec',lambda:words('Word2Vec'))
attempt('FastText',lambda:words('FastText'))
attempt('Doc2Vec',documents)
if ADVANCED: attempt('GloVe',lambda:words('GloVe'))
# %% Comparer RNN, LSTM et GRU sur les mêmes séquences
# Chaque réseau lit au plus 96 mots. Les séquences compactées arrêtent le calcul au dernier mot réel. Les vecteurs Word2Vec du train sont gelés. Le meilleur état est choisi sur validation avec un arrêt après deux époques sans amélioration.
from gensim.models import KeyedVectors
from torch.nn.utils.rnn import pack_padded_sequence
def sequence(name):
    start=time.perf_counter()
    torch.manual_seed(SEED)
    wv=KeyedVectors.load(str(OUT/'Word2Vec.kv'))
    ids={w:i+2 for i,w in enumerate(wv.index_to_key)}
    weights=torch.tensor(np.vstack([np.zeros((2,100)),wv.vectors]),dtype=torch.float32)
    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.emb=nn.Embedding.from_pretrained(weights,freeze=True,padding_idx=0)
            self.rnn=getattr(nn,name)(100,48,batch_first=True)
            self.head=nn.Linear(48,3)
        def forward(self,x):
            length=x.ne(0).sum(1).clamp(min=1).cpu()
            seq=pack_padded_sequence(self.emb(x),length,batch_first=True,enforce_sorted=False)
            _,h=self.rnn(seq)
            if name=='LSTM': h=h[0]
            return self.head(h[-1])
    def tensor(frame):
        return torch.tensor([([ids.get(w,1) for w in ws[:96]]+[0]*96)[:96] for ws in tokens(frame)],device=device)
    net=Net().to(device)
    if EVALUATION:
        net.load_state_dict(torch.load(OUT/(name+'.pt'),map_location='cpu',weights_only=True))
    opt=torch.optim.Adam(net.parameters(),lr=.003)
    x=tensor(b.iloc[tr])
    target=torch.tensor([classes.index(i) for i in y[tr]],device=device)
    def predict(frame):
        net.eval()
        with torch.no_grad():
            pred=torch.cat([net(part).argmax(1) for part in tensor(frame).split(128)])
        return np.array(classes)[pred.cpu().numpy()]
    if EVALUATION: return predict
    history=[]
    best=-1
    path=OUT/(name+'.pt')
    for epoch in range(8):
        net.train()
        total=0.
        for k in torch.randperm(len(tr),device=device).split(64):
            opt.zero_grad()
            loss=nn.functional.cross_entropy(net(x[k]),target[k])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
            opt.step()
            total+=loss.item()*len(k)
        value=f1_score(y[va],predict(b.iloc[va]),labels=classes,average='macro',zero_division=0)
        history.append([epoch+1,total/len(tr),value])
        if value>best:
            best,last=value,epoch
            torch.save(net.state_dict(),path)
        elif epoch-last>=2: break
    net.load_state_dict(torch.load(path,map_location=device,weights_only=True))
    pd.DataFrame(history,columns=['epoch','train_loss','val_macro_f1']).to_csv(OUT/(name+'_curve.csv'),index=False)
    models[name]=predict
    if errors:print(errors)
    score(name,lambda idx:predict(b.iloc[idx]),start,100,'séquentiel')
for name in ('RNN','LSTM','GRU'): attempt(name,lambda:sequence(name))

assert not errors,errors
