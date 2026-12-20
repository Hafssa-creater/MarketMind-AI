from init import *
frames=[pd.read_csv(p) for p in ['out/validation.csv','recurrent.csv','context.csv','ft.csv']]
df=pd.concat(frames,ignore_index=True)
assert df.model.is_unique and len(df)==28
def family(name):
    if name=='TinyBERT_FT':return 'BERT compact ajusté'
    if name.startswith(('GRU','LSTM','RNN')):return 'Séquentiel'
    if name.startswith(('BoW','TFIDF')):return 'Lexical'
    return 'Vecteurs denses'
df['group']=df.model.map(family)
df=df.sort_values(['macro_f1','predict_ms','model'],ascending=[False,True,True])
rows=[]
for name in df.model:
    # Les fichiers de prédictions proviennent de cette seule exécution locale.
    pred=np.load(OUT/(name+'_val.npy'),allow_pickle=False).astype(str)
    assert np.isclose(f1_score(b.iloc[va].label,pred,labels=classes,average='macro'),df.loc[df.model==name,'macro_f1'].item())
    for label,stats in classification_report(b.iloc[va].label,pred,labels=classes,zero_division=0,output_dict=True).items():
        if label in classes:rows.append(dict(model=name,label=label,**stats))
df.to_csv(OUT/'comparison.csv',index=False)
pd.DataFrame(rows).to_csv(OUT/'class_validation.csv',index=False)
choice=dict(rule='macro-F1 validation puis ms par avis',seed=42,winner=df.iloc[0].model,finalists=df.drop_duplicates('group').model.tolist(),validation_sha256=digest(OUT/'comparison.csv'),test_ids_sha256=hashlib.sha256('|'.join(b.iloc[te].review_id).encode()).hexdigest())
print(df[['model','macro_f1','accuracy']].round(4).to_string(index=False))
print(choice)
with open(OUT/'selection.json','x') as f:json.dump(choice,f,ensure_ascii=False,indent=2)
