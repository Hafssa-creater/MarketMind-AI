import sys,time,json,resource
from pathlib import Path
import torch,numpy as np
from transformers import AutoTokenizer,AutoModel
name=sys.argv[1]
folder={'SBERT':'sbert','BERT':'bert'}[name]
tok=AutoTokenizer.from_pretrained(folder)
model=AutoModel.from_pretrained(folder).eval()
print(name,torch.get_num_threads(),flush=True)
with torch.inference_mode():
 for split in sys.argv[2:]:
    start=time.perf_counter()
    texts=json.loads(Path(split+'.json').read_text())
    lens=tok(texts,return_length=True,truncation=False,verbose=False)['length']
    order=np.argsort(lens)
    out=np.empty((len(order),model.config.hidden_size),np.float32)
    for j in range(0,len(order),24):
        idx=order[j:j+24]
        ins=tok([texts[i] for i in idx],padding=True,truncation=True,max_length=128,return_tensors='pt',return_special_tokens_mask=True)
        spec=ins.pop('special_tokens_mask')
        mask=ins.attention_mask
        if name=='BERT':mask=mask*(1-spec)
        h=model(**ins).last_hidden_state
        v=(h*mask.unsqueeze(-1)).sum(1)/mask.sum(1,keepdim=True).clamp(min=1)
        if name=='SBERT': v=torch.nn.functional.normalize(v,dim=1)
        out[idx]=v.numpy()
        if j%240==0:print(split,j,round(time.perf_counter()-start,1),flush=True)
    assert np.isfinite(out).all()
    np.save(name+'_'+split,out)
    Path(name+'_'+split+'.stats').write_text(json.dumps([time.perf_counter()-start,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,float(np.mean(np.array(lens)>128))]))
