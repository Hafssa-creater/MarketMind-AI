def tokens(frame): return [s.split() for s in frame.lex]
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
    pd.DataFrame(scores).to_csv('recurrent.csv',index=False)
    print(name,round(row['macro_f1'],4))
def classic(name,vec,clf,kind):
    start=time.perf_counter()
    pipe=make_pipeline(vec,clf).fit(b.lex.iloc[tr],y[tr])
    models[name]=lambda frame:pipe.predict(frame.lex)
    x=vec.transform(b.lex.iloc[tr])
    print('Dimension, fraction nulle et extrait',x.shape,1-x.nnz/np.prod(x.shape),x[0].data[:5])
    joblib.dump(pipe,OUT/(name+'.joblib'))
    score(name,lambda idx:models[name](b.iloc[idx]),start,x.shape[1],kind)
classic('BoW_LR_balanced',CountVectorizer(),LogisticRegression(max_iter=1000,class_weight='balanced',random_state=SEED),'pondéré')
import torch,gc
from torch import nn
device='cpu'
def attempt(name,fn):
    try: fn()
    except Exception as e:
        errors[name]=str(e)[:350]
        print('Écart à résoudre',name,errors[name])
        (OUT/'ecarts.json').write_text(json.dumps(errors,indent=2))
    finally:
        gc.collect()
        if device=='cuda': torch.cuda.empty_cache()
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
            self.rnn=getattr(nn,name.split('_')[0])(100,48,batch_first=True)
            self.head=nn.Linear(48,3)
        def forward(self,x):
            length=x.ne(0).sum(1).clamp(min=1).cpu()
            seq=pack_padded_sequence(self.emb(x),length,batch_first=True,enforce_sorted=False)
            _,h=self.rnn(seq)
            if name.startswith('LSTM'): h=h[0]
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
            loss=nn.functional.cross_entropy(net(x[k]),target[k],weight=len(tr)/(3*torch.bincount(target).float()))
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
for name in ('RNN_balanced','LSTM_balanced','GRU_balanced'): attempt(name,lambda:sequence(name))

assert not errors,errors
