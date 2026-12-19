"""Fixtures purement techniques, temporaires et exclues des résultats scientifiques."""
from fastapi.testclient import TestClient
from backend.main import app
from scripts import seller_j1 as j
import pandas as pd
import pytest

def test_api():
    assert TestClient(app).get('/api/health').json()['status']=='ok'

def test_text():
    assert j.clean('Mail a@b.com @nom #test https://a.org')=='Mail test'
    assert 'not' in j.lexical("It doesn't work")
    assert j.lexical('batteries')=='battery'

def fixture():
    meta=[dict(parent_asin=str(i),title='Test') for i in range(60)]
    data=[dict(parent_asin=str(i),text=f'{w} fixture {i}',rating=k,user_id='hidden')
          for i in range(60) for k,w in [(1,'bad'),(3,'average'),(5,'great')]]
    return j.collect(meta,[{},data[0]]+data,5,15,150,lambda s:'en')

def test_pipeline(tmp_path):
    cat,a,b,stats=fixture()
    assert stats['duplicate']==1 and stats['empty']==1
    assert len(cat)==5 and len(a)==15 and len(b)==150
    assert not {'user_id','rating','label'}&set(a)
    assert not {'user_id','rating'}&set(b)
    j.prepare(cat,a,b,tmp_path)
    j.report(a,b,tmp_path)
    assert b.groupby('product_id').split.nunique().max()==1
    assert set(a.product_id).isdisjoint(b.product_id)
    assert pd.read_parquet(tmp_path/'catalog_A.parquet').product_id.tolist()==cat.product_id.tolist()
    assert 'label' not in pd.read_json(tmp_path/'blind.json')
    with pytest.raises(ValueError):
        j.audit_labels(tmp_path)
    scores=j.baselines(b,tmp_path)
    assert len(scores)==3 and all(x['split']=='validation' for x in scores)

@pytest.mark.parametrize('col',['text','product_id'])
def test_leaks(tmp_path,col):
    cat,a,b,_=fixture()
    b.loc[0,col]=a.loc[0,col]
    with pytest.raises(ValueError,match='Fuite'):
        j.prepare(cat,a,b,tmp_path)
