"""F10–F12. Indices par proposition, à distinguer du sentiment de l'avis entier."""
from init import *
from sklearn.feature_extraction.text import TfidfVectorizer
from collections import Counter
import re
ASPECTS={
'Autonomie et charge':r'batter(?:y|ies)|charg(?:e|ing|er|es)|battery life',
'Son':r'sound(?:s| quality)?|bass|treble|audio|volume|clarity',
'Connexion':r'bluetooth|wi[ -]?fi|pair(?:ing)?|connection|signal|connect(?:ing|ivity)?|reception',
'Image':r'picture|screen|display|resolution|image|colors?',
'Installation':r'set[ -]?up|install(?:ation|ing)?|assembly|assemble|configure',
'Ergonomie':r'comfortable|uncomfortable|comfort|keyboard|keys|buttons?|fit|weight|portable|portability|grip|size',
'Prix':r'price|value|money|cost|expensive|overpriced|affordable',
'Fiabilité':r'durability|reliable|unreliable|broke|broken|stopped working|failed|dead|defective|died|lasted',
'Performance':r'performance|fast|speed|slow|responsive|lag|response time',
'Utilisation':r'controls?|to use|instructions?|interface|software|remote|app',
}
positive=r'great|good|best|excellent|amazing|awesome|easy|easily|perfect(?:ly)?|clear|fantastic|love|loved|nice|comfortable|affordable|reliable|responsive|fast|superb|happy|simple|beautiful|solid|worth|impressive|outstanding|well'
negative=r'bad|poor|terrible|horrible|awful|uncomfortable|hard|difficult|complicated|confusing|slow|lag|overpriced|expensive|weak|unreliable|disappoint\w*|broke|broken|stopped working|failed|dead|defective|died|hate|noisy|problem|issue|useless|waste|worse|worst|distort\w*|frustrat\w*'
patterns={k:re.compile(r'\b(?:'+v+r')\b') for k,v in ASPECTS.items()}
pol=re.compile(r'\b(?:(?P<plus>'+positive+r')|(?P<minus>'+negative+r'))\b')
def analyse(text):
    for sentence in re.split(r'[.!?;\n]+|\b(?:but|however|although|yet|whereas|except)\b',text,flags=re.I):
        clause=sentence.strip(' ,:-')
        if len(clause)<7 or len(clause)>160:continue
        s=clause.lower().replace("can't","can not").replace("n't"," not")
        if re.search(r"\b(?:everything else|my old|my previous|hard to find|not saying|might have|minimum of|no lag|not noticeable|no problem|no issue|no longer|not only|not just|no complaints|no issues|no problems|can not beat|could not be happier)\b",s):continue
        signs=[]
        for hit in pol.finditer(s):
            prefix=s[:hit.start()].split()[-3:]
            val=1 if hit.lastgroup=='plus' else -1
            if set(prefix)&{'no','not','never','without','hardly'}:val=-val
            signs.append((hit.start(),val))
        for aspect,pat in patterns.items():
            match=pat.search(s)
            if not match:continue
            near={val for pos,val in signs if len(s[min(pos,match.start()):max(pos,match.start())].split())<=4}
            if len(near)!=1:continue
            if re.search(r'\b(?:broken in|hard buttons|not for expensive|more expensive speaker|not very much more expensive|skip any possibility|some reviewers|not beats|my phone died|factory speakers|stock stereo|battery dies|slow internet|overloaded networks)\b',s):continue
            if aspect=='Son' and 'expensive' in s and 'expensive' in s[:match.start()]:continue
            if aspect=='Prix' and re.search(r'for the price|for its price',s) and not re.search(r'worth|value|expensive|cheap|affordable|overpriced|money|great price|good price',s):continue
            if aspect=='Performance' and re.search(r'lag (is|was) not|not (?:any )?lag',s):continue
            if re.search(r'\b(?:old|previous|prior)\b',s) and aspect=='Fiabilité':continue
            sentiment='positive' if near.pop()==1 else 'negative'
            yield aspect,sentiment,clause
def phrase_table(a):
    rows=[]
    for row in a.itertuples():
        for aspect,sign,clause in analyse(row.clean):
            rows.append([row.product_id,row.review_id,aspect,sign,clause])
    return pd.DataFrame(rows,columns=['product_id','review_id','aspect','polarity','excerpt']).drop_duplicates(['product_id','review_id','aspect','polarity'])
def keywords(texts):
    if len(texts)==0:return []
    vec=TfidfVectorizer(ngram_range=(1,2),stop_words='english',min_df=1 if len(texts)<8 else 2,sublinear_tf=True,token_pattern=r'(?u)\b[a-z][a-z]+\b')
    try:x=vec.fit_transform(texts)
    except ValueError:return []
    means=np.asarray(x.mean(0)).ravel()
    freq=x.getnnz(axis=0)
    names=vec.get_feature_names_out()
    return [dict(term=str(names[i]),review_count=int(freq[i])) for i in np.argsort(-means)[:8]]
def group_aspects(frame,n):
    return [dict(aspect=k,review_count=int(v),total=n,proportion=round(v/n,6)) for k,v in frame.groupby('aspect').review_id.nunique().sort_values(ascending=False).items()]
def evidence_key(r):
    return hashlib.sha256('|'.join([r['review_id'],r['aspect'],r['polarity'],r['excerpt']]).encode()).hexdigest()
def build():
    approved=set(json.loads(Path(__file__).with_name('approved.json').read_text()))
    preds=pd.read_parquet(OUT/'sentiment_A2_predictions.parquet')
    data=a.merge(preds[['product_id','review_id','sentiment']],on=['review_id','product_id'],validate='one_to_one')
    assert len(data)==len(a) and data.sentiment.isin(classes).all()
    ph=phrase_table(data)
    ph.to_parquet(OUT/'aspect_evidence.parquet',index=False)
    table=[]
    for pid,d in data.groupby('product_id'):
        count=len(d)
        p=ph[ph.product_id==pid]
        row=dict(product_id=pid,review_count=count)
        values={'sentiment_counts':{k:int(d.sentiment.eq(k).sum()) for k in classes},'keywords':keywords(d.lex),'evidence':[]}
        for label in ['positive','negative']:
            sub=p[p.polarity==label]
            groups=group_aspects(sub,count)
            values[label+'_aspects']=groups
            for item in groups[:3]:
                opts=sub[sub.aspect==item['aspect']]
                opts=opts[opts.excerpt.str.len().between(12,125)&~opts.excerpt.str.contains(r'@|\d{5}|https?://|www\.',case=False)]
                if opts.empty:continue
                best=opts.loc[(opts.excerpt.str.len()-46).abs().idxmin()]
                proof=dict(review_id=best.review_id,aspect=best.aspect,polarity=label,excerpt=best.excerpt)
                if evidence_key(proof) in approved:values['evidence'].append(proof)
        assert sum(values['sentiment_counts'].values())==count
        row.update({k:json.dumps(v,ensure_ascii=False) for k,v in values.items()})
        table.append(row)
    result=pd.DataFrame(table)
    assert len(result)==len(cat) and result.review_count.sum()==len(a) and set(result.product_id)==set(cat.product_id)
    result.to_parquet(OUT/'product_insights.parquet',index=False)
    print('aspects',len(ph),ph.review_id.nunique())
    print(ph.groupby(['aspect','polarity']).review_id.nunique().unstack())
if __name__=='__main__':build()
