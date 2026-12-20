import io
from fastapi.testclient import TestClient
from PIL import Image
from backend.main import app
import pytest

@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.setenv("AGRISENSE_MODE","demo")
    monkeypatch.setenv("AGRISENSE_FEEDBACK_DB",str(tmp_path/"feedback.sqlite3"))
    return TestClient(app)

def test_service(client):
    assert client.get('/ready').json()==dict(ready=True,models_ready=False,mode="demo",crops=["Cotton","Soybean"])
    assert isinstance(client.get('/benchmarks').json(),list)
    records=client.get('/diseases').json()
    assert sum(d['crop']=='Cotton' for d in records)==16
    for d in records:
        assert set(d['names'])==set(d['signs'])=={'en','mr','hi'}
    assert client.post('/feedback',json={'message':'test'}).status_code==200
    assert client.post('/feedback',json={'message':''}).status_code==422
    assert client.post('/identify-crop',files={'image':('test.png',b'x')}).status_code==503

@pytest.mark.parametrize('fmt',['PNG','WEBP','JPEG'])
def test_upload(client,fmt):
    buffer=io.BytesIO()
    Image.effect_noise((256,256),45).convert('RGB').save(buffer,fmt)
    files={'image':('test',buffer.getvalue())}
    assert client.post('/validate',files=files).json()['accepted']
    result=client.post('/predict',files=files).json()
    assert result['mode']=='demo' and not result.get('gradcam')

def test_limits(client):
    assert client.post('/predict',files={'image':('x',bytes(10485761))}).status_code==413
    assert client.post('/validate',files={'image':('x',b'bad')}).status_code==422

def test_single_upload_quality(client):
    for size,status in [(32,422),(256,200)]:
        buf=io.BytesIO()
        Image.effect_noise((size,size),45).convert('RGB').save(buf,'PNG')
        response=client.post('/predict',files={'image':('leaf.png',buf.getvalue())},data={'check_quality':'true'})
        assert response.status_code==status
        if status==200: assert response.json()['quality_checks']['width']==size
        else: assert 'disease' not in response.json()

def test_guide_integrity(client):
    records={d["id"]:d for d in client.get("/diseases").json()}
    for key,d in records.items():
        assert all(records[item]["crop"]==d["crop"] and item!=key for item in d["compare"])
        for lang in ("en","mr","hi"):
            assert d["field_checks"][lang] and len(d["care"][lang])==2
