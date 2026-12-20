from init import *
import subprocess,sys,time
from sklearn.metrics import ConfusionMatrixDisplay
from pathlib import Path
selection=json.loads((OUT/'selection.json').read_text())
assert selection['validation_sha256']==digest(OUT/'comparison.csv')
assert selection['test_ids_sha256']==hashlib.sha256('|'.join(b.iloc[te].review_id).encode()).hexdigest()
def classify(name,frame,split):
    model=name.removesuffix('_balanced')
    if name.startswith(('RNN','LSTM','GRU')):
        import sequences
        sequences.time=time
        sequences.SEED=SEED
        sequences.OUT=OUT
        sequences.classes=classes
        return sequences.sequence(name)(frame)
    if name=='TinyBERT_FT':
        import torch
        from transformers import BertTokenizerFast,BertForSequenceClassification
        tok=BertTokenizerFast.from_pretrained(OUT/name)
        net=BertForSequenceClassification.from_pretrained(OUT/name).eval()
        with torch.inference_mode():
            return np.array(classes)[np.concatenate([net(**tok(frame.clean.iloc[k:k+32].tolist(),max_length=128,padding=True,truncation=True,return_tensors='pt')).logits.argmax(1).numpy() for k in range(0,len(frame),32)])]
    clf=joblib.load(OUT/(name+'.joblib'))
    if name.startswith(('BoW','TFIDF')):return clf.predict(frame.lex)
    if model in ['BERT','SBERT','ELMo']:
        Path(split+'.json').write_text(json.dumps(frame.clean.tolist()))
        cmd=[os.environ['MM_ELMO'],str(Path(__file__).with_name('elmo_run.py'))] if model=='ELMo' else [sys.executable,str(Path(__file__).with_name('encode.py')),model]
        subprocess.run(cmd+[split],check=True)
        return clf.predict(np.load(model+'_'+split+'.npy'))
    from compare import static
    return clf.predict(static(model,frame))
def apply():
    d=a[['review_id','product_id','timestamp']].copy()
    assert a.lex.ne('').all()
    d['sentiment']=classify(selection['winner'],a[['clean','lex']],'A2')
    assert d.review_id.is_unique and len(d)==3045 and d.sentiment.isin(classes).all()
    d.to_parquet(OUT/'sentiment_A2_predictions.parquet',index=False)
    pd.crosstab(d.timestamp.dt.strftime('%Y-%m').fillna('inconnue'),d.sentiment).to_csv(OUT/'periods.csv')
    pd.crosstab(d.product_id,d.sentiment).to_csv(OUT/'products.csv')
    print('A2',d.sentiment.value_counts())
def evaluate():
    rows=[];detail=[];cms={}
    for name in selection['finalists']:
        p=OUT/('test_'+name+'.npy')
        if not p.exists(): np.save(p,np.asarray(classify(name,b.iloc[te][['clean','lex']],'test'),dtype=str))
        pred=np.load(p)
        truth=b.label.iloc[te]
        result=classification_report(truth,pred,labels=classes,zero_division=0,output_dict=True)
        rows.append({'model':name,'accuracy':result['accuracy'],'macro_f1':result['macro avg']['f1-score']})
        for label in classes:detail.append(dict(model=name,label=label,**result[label]))
        cms[name]=confusion_matrix(truth,pred,labels=classes).tolist()
        if name==selection['winner']:
            errors=b.iloc[te][['review_id','clean','label']].assign(predicted=pred)
            errors[errors.label!=errors.predicted].to_json(OUT/'errors.json',orient='records',force_ascii=False)
    pd.DataFrame(rows).to_csv(OUT/'test_metrics.csv',index=False)
    pd.DataFrame(detail).to_csv(OUT/'test_classes.csv',index=False)
    (OUT/'matrices.json').write_text(json.dumps(cms,indent=2))
    print(rows,cms)
if __name__=='__main__':
    if sys.argv[1]=='a2': apply()
    else: evaluate()
