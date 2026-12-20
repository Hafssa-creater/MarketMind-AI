def tokens(frame): return [s.split() for s in frame.lex]
import torch,numpy as np
from torch import nn
EVALUATION=True
device="cpu"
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
    def predict(frame):
        net.eval()
        with torch.no_grad():
            pred=torch.cat([net(part).argmax(1) for part in tensor(frame).split(128)])
        return np.array(classes)[pred.cpu().numpy()]
    return predict
