"""Recalcul local depuis les entrées privées. Les étapes de test nécessitent une sélection figée."""
from pathlib import Path
import os,sys,subprocess,urllib.request,hashlib,zipfile,argparse
src=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('stage',choices=['validation','final','insights'])
parser.add_argument('--input',required=True,help='Dossier contenant les trois Parquet et annotation_complete.csv')
parser.add_argument('--work',required=True,help='Dossier privé distinct des entrées')
parser.add_argument('--elmo',default='python3.9',help='Interpréteur Python de l’environnement ELMo')
args=parser.parse_args()
root=Path(args.work).absolute()
root.mkdir(parents=True,exist_ok=True)
env=os.environ.copy()
env.update(MM_INPUT=str(Path(args.input).absolute()),MM_ELMO=str(Path(args.elmo).absolute()) if Path(args.elmo).is_file() else args.elmo,
           OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONHASHSEED='42',MPLBACKEND='Agg',
           TF_NUM_INTRAOP_THREADS='3',TF_NUM_INTEROP_THREADS='1',TOKENIZERS_PARALLELISM='false')
def call(script,*options,python=sys.executable,threads=1):
    subprocess.run([python,str(src/script),*options],check=True,cwd=root,env=dict(env,OMP_NUM_THREADS=str(threads)))
def get(url,name,sha=None):
    dest=root/name
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists():
        tmp=dest.with_suffix(dest.suffix+'.tmp')
        urllib.request.urlretrieve(url,tmp)
        tmp.replace(dest)
    if sha:
        with dest.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError('Version différente du fichier '+name)
    return dest
if args.stage=='validation':
    if (root/'out/selection.json').exists():sys.exit('Sélection déjà figée. Conserver ce dossier et choisir un répertoire neuf pour reproduire.')
    call('init.py')
    hashes={s.split()[1]:s.split()[0] for s in (src/'weights.txt').read_text().splitlines()}
    for folder,repo in [('bert','google-bert/bert-base-uncased'),('sbert','sentence-transformers/all-MiniLM-L6-v2'),('tiny','prajjwal1/bert-tiny')]:
        names=['config.json','vocab.txt']+(['pytorch_model.bin'] if folder=='tiny' else ['tokenizer_config.json','tokenizer.json','model.safetensors'])
        for f in names:
            name=folder+'/'+f
            get('https://huggingface.co/'+repo+'/resolve/main/'+f,name,hashes.get(name))
    get('https://github.com/RaRe-Technologies/gensim-data/releases/download/glove-wiki-gigaword-100/glove-wiki-gigaword-100.gz','glove.gz',hashes['glove.gz'])
    z=get('https://vectors.nlpl.eu/repository/20/193.zip','193.zip','7c785a589c05d0f6b7cee2269e5d6d7f4b74cc9aacc5bcdddc6a85ccd405970f')
    with zipfile.ZipFile(z) as archive:archive.extractall(root/'english')
    call('classic.py')
    call('weighted.py')
    call('tiny_run.py',threads=2)
    for name in ['BERT','SBERT']:call('encode.py',name,'train','val',threads=4)
    call('elmo_run.py','train','val',python=env['MM_ELMO'],threads=2)
    call('compare.py')
    call('decide.py')
elif args.stage=='final':
    call('score.py','test',threads=4)
    call('score.py','a2',threads=4)
    call('insights.py')
else:call('insights.py')
