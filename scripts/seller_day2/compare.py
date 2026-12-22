from init import *
import time,resource,joblib
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score,accuracy_score
def fit_dense(name,X,V,trainsec,valsec,mem,balanced):
    title=name+('_balanced' if balanced else '')
    start=time.perf_counter()
    model=LogisticRegression(max_iter=1000,C=1.,random_state=42,class_weight='balanced' if balanced else None)
    model.fit(X,b.label.iloc[tr])
    t=time.perf_counter()
    pred=model.predict(V)
    stop=time.perf_counter()
    joblib.dump(model,OUT/(title+'.joblib'))
    np.save(OUT/(title+'_val.npy'),pred)
    result=dict(model=title,family='pondéré' if balanced else 'representation',dimension=X.shape[1],macro_f1=f1_score(b.label.iloc[va],pred,labels=classes,average='macro'),accuracy=accuracy_score(b.label.iloc[va],pred),seconds=trainsec+valsec+stop-start,predict_ms=1000*(valsec+stop-t)/len(va),process_peak_MiB=max(mem,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
    print(title,result['macro_f1'],flush=True)
    return result
def static(name,frame):
    from gensim.models import KeyedVectors,Doc2Vec,FastText
    if name=='Doc2Vec':
        m=Doc2Vec.load(str(OUT/'doc2vec.model'))
        m.random.seed(SEED)
        return np.stack([m.infer_vector(x.split(),epochs=15) for x in frame.lex])
    if name=='GloVe': wv=KeyedVectors.load_word2vec_format('glove.gz',binary=False)
    else: wv=KeyedVectors.load(str(OUT/(name+'.kv')))
    def avg(s):
        ws=[wv[w] for w in s.split() if w in wv]
        return np.mean(ws,axis=0) if ws else np.zeros(100)
    return np.asarray([avg(x) for x in frame.lex],dtype=np.float32)
if __name__=='__main__':
    base=pd.read_csv(OUT/'validation.csv')
    assert len(base)==13,base
    rows=[]
    for name in ['Word2Vec','FastText','Doc2Vec','GloVe']:
        X=np.load(OUT/(name+'_train_features.npy'))
        V=static(name,b.iloc[va])
        check=joblib.load(OUT/(name+'.joblib')).predict(V)
        assert (check==np.load(OUT/(name+'_val.npy'),allow_pickle=True)).all(),name
        col=base.set_index('model').loc[name]
        val=col.predict_ms*len(va)/1000
        rows.append(fit_dense(name,X,V,col.seconds-val,val,col.process_peak_MiB,True))
    for name in ['BERT','SBERT','ELMo']:
        for split in ['train','val']:
            for i in range(1):
                if Path(name+'_'+split+'.stats').exists():break
                raise FileNotFoundError(name+' '+split)
        X,V=[np.load(name+'_'+s+'.npy') for s in ['train','val']]
        assert len(X)==len(tr) and len(V)==len(va)
        tt,tv=[json.loads(Path(name+'_'+s+'.stats').read_text()) for s in ['train','val']]
        print(name,X.shape,X[0,:5],tt,tv,flush=True)
        for balanced in [False,True]:
            rows.append(fit_dense(name,X,V,tt[0],tv[0],max(tt[1],tv[1]),balanced))
        pd.DataFrame(rows).to_csv('context.csv',index=False)
