from init import *
import torch,time,resource
from transformers import BertTokenizerFast,BertForSequenceClassification
from sklearn.metrics import f1_score,accuracy_score
start=time.perf_counter()
torch.manual_seed(SEED)
tok=BertTokenizerFast.from_pretrained('tiny')
net=BertForSequenceClassification.from_pretrained('tiny',num_labels=3,id2label=dict(enumerate(classes)),label2id={v:k for k,v in enumerate(classes)},weights_only=True)
optim=torch.optim.AdamW(net.parameters(),lr=5e-5)
def encode(texts):return tok(list(texts),max_length=128,truncation=True,padding=True,return_tensors='pt')
@torch.inference_mode()
def predict(frame):
    net.eval()
    return np.array(classes)[np.concatenate([net(**encode(frame.clean.iloc[k:k+32])).logits.argmax(1).numpy() for k in range(0,len(frame),32)])]
labels=torch.tensor([classes.index(x) for x in b.iloc[tr].label])
weights=len(tr)/(3*torch.bincount(labels).float())
best=-1; hist=[]
for epoch in range(4):
    net.train();losses=0
    for ix in torch.randperm(len(tr)).split(32):
        optim.zero_grad()
        out=net(**encode(b.iloc[tr[ix.numpy()]].clean))
        loss=torch.nn.functional.cross_entropy(out.logits,labels[ix],weight=weights)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        optim.step()
        losses+=loss.item()*len(ix)
    pred=predict(b.iloc[va])
    f=f1_score(b.iloc[va].label,pred,average='macro')
    hist.append([epoch+1,losses/len(tr),f])
    print(hist[-1],flush=True)
    if f>best:
        best=f
        net.save_pretrained(OUT/'TinyBERT_FT')
        tok.save_pretrained(OUT/'TinyBERT_FT')
pd.DataFrame(hist,columns=['epoch','train_loss','val_macro_f1']).to_csv(OUT/'TinyBERT_FT_curve.csv',index=False)
net=BertForSequenceClassification.from_pretrained(OUT/'TinyBERT_FT')
t=time.perf_counter();pred=predict(b.iloc[va]);dt=time.perf_counter()-t
np.save(OUT/'TinyBERT_FT_val.npy',pred)
pd.DataFrame([dict(model='TinyBERT_FT',family='transformer',dimension=128,macro_f1=best,accuracy=accuracy_score(b.iloc[va].label,pred),seconds=time.perf_counter()-start,predict_ms=dt*1000/len(va),process_peak_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)]).to_csv('ft.csv',index=False)
