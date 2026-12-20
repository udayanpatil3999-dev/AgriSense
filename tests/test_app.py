import io,json,sys,os
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'streamlit'))
from utils.predict import predict,decode,diseases,fnv1a
from backend.main import app
import pytest
@pytest.fixture(autouse=True)
def demo(monkeypatch):monkeypatch.setenv('AGRISENSE_MODE','demo')
def raw():
    b=io.BytesIO();Image.new('RGB',(224,224),(35,120,45)).save(b,'PNG');return b.getvalue()
def test_library():
    assert (ROOT/'frontend/diseases.json').read_bytes()==(ROOT/'streamlit/diseases.json').read_bytes()
    ds=diseases();assert len(ds)==33;assert len({d['id'] for d in ds})==len(ds)
    for d in ds:assert (ROOT/'frontend/assets'/d['image']).is_file()
def test_deterministic():
    a,b=predict(raw(),'Cotton'),predict(raw(),'Cotton');assert a['disease_id']==b['disease_id'];assert a['confidence']==b['confidence'];assert a['mode']=='demo';assert a['severity'] is None
    assert fnv1a(b'hello')==1335831723
@pytest.mark.parametrize('crop',['Cotton','Soybean','Auto'])
def test_api(crop):
    c=TestClient(app);r=c.post('/predict',files={'image':('leaf.png',raw(),'image/png')},data={'crop':crop});assert r.status_code==200;d=r.json();assert d['mode']=='demo';assert d['crop'] in ('Cotton','Soybean');assert c.get('/treatment/'+d['disease_id']).status_code==200
    assert c.get('/health').json()['mode']=='demo';assert c.get('/models').json()['models']==[]
def test_invalid():
    c=TestClient(app);assert c.post('/predict',files={'image':('bad.png',b'bad','image/png')}).status_code==422
    assert c.post('/predict',files={'image':('leaf.png',raw(),'image/png')},data={'crop':'Rice'}).status_code==422
    assert c.get('/treatment/missing').status_code==404
    assert c.get('/').status_code==200
    with pytest.raises(ValueError):decode(b'bad')
def test_real_missing_fails_closed(monkeypatch,tmp_path):
    monkeypatch.setenv('AGRISENSE_MODE','real');monkeypatch.setenv('AGRISENSE_REGISTRY',str(tmp_path/'missing.json'));c=TestClient(app)
    assert c.get('/health').status_code==503
    assert c.post('/predict',files={'image':('leaf.png',raw(),'image/png')}).status_code==503
