import time,sys,resource,json,logging,numpy as np
from pathlib import Path
from simple_elmo import ElmoModel
model=ElmoModel()
model.load('english')
for split in sys.argv[1:]:
 t=time.monotonic()
 words=[s.split()[:96] for s in json.loads(Path(split+'.json').read_text())]
 order=sorted(range(len(words)),key=lambda i:len(words[i]))
 out=np.empty((len(words),1024),np.float32)
 for start in range(0,len(order),384):
    ix=order[start:start+384]
    batch=[words[i] for i in ix]
    x=model.get_elmo_vectors(batch,layers='average',warmup=False)
    for i,v in zip(ix,x):out[i]=v[:len(words[i])].mean(0)
    del x
    print(split,start,time.monotonic()-t,flush=True)
 np.save('ELMo_'+split,out)
 Path('ELMo_'+split+'.stats').write_text(json.dumps([time.monotonic()-t,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024]))
