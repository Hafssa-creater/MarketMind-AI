"""Dans l’environnement Python 3.9 séparé, passer le dossier NLPL 193 décompressé."""
import sys
import numpy as np
from simple_elmo import ElmoModel
model=ElmoModel()
model.load(sys.argv[1])
vectors=model.get_elmo_vectors([['test','sentence']])
assert vectors.shape==(1,2,1024) and np.isfinite(vectors).all()
print('ELMo OK',vectors.shape)
