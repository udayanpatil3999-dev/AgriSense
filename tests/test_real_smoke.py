"""Optional real-mode plumbing smoke test using synthetic constant-logit TorchScript fixtures.
These are test doubles, never trained models or bundled production weights.
"""
import sys,io,json
from pathlib import Path
import pytest
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'streamlit'))
from utils.predict import predict

def test_real_pipeline(monkeypatch,tmp_path):
    torch=pytest.importorskip('torch')
    class Constant(torch.nn.Module):
        def __init__(self,v):super().__init__();self.register_buffer('logits',torch.tensor([v],dtype=torch.float32))
        def forward(self,x):return self.logits+x.mean()*0
    cfg=json.loads((ROOT/'models/registry.example.json').read_text(encoding="utf-8"));
    for k,m in cfg['models'].items():
        logits=[8.,0.] if k=='leaf_gate' else [8.,0.,0.] if k=='crop_router' else [0.,8.,0.]
        torch.jit.trace(Constant(logits),torch.zeros(1,3,224,224)).save(str(tmp_path/m['path']))
        import hashlib
        m['sha256']=hashlib.sha256((tmp_path/m['path']).read_bytes()).hexdigest()
    p=tmp_path/'registry.json';p.write_text(json.dumps(cfg));monkeypatch.setenv('AGRISENSE_MODE','real');monkeypatch.setenv('AGRISENSE_REGISTRY',str(p))
    b=io.BytesIO();im=Image.effect_noise((224,224),45).convert('RGB');im.save(b,'PNG');r=predict(b.getvalue());assert r['status']=='success' and r['crop']=='Cotton' and r['disease_id']=='cotton_bacterial_blight' and r['mode']=='real';assert r['severity'] is None
    rejected=predict(b.getvalue(),'Soybean');assert rejected['status']=='rejected' and 'advisory' not in rejected
