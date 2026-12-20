"""Shared inference engine. No training, no automatic checkpoint downloads."""
from __future__ import annotations
import os, json, io, time, base64, threading, uuid
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageOps, ImageStat, ImageFilter, UnidentifiedImageError
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'streamlit'/'diseases.json'
MAX_BYTES=10*1024*1024
MAX_PIXELS=25_000_000
Image.MAX_IMAGE_PIXELS=MAX_PIXELS

def diseases():
    return _catalogue(DATA.stat().st_mtime_ns)

@lru_cache(maxsize=1)
def _catalogue(modified_ns):
    return json.loads(DATA.read_text(encoding='utf-8'))

def fnv1a(raw:bytes)->int:
    h=2166136261
    for b in raw: h=((h^b)*16777619)&0xffffffff
    return h

def decode(raw):
    if not raw or len(raw)>MAX_BYTES: raise ValueError('Image must be between 1 byte and 10 MB.')
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in ('JPEG','PNG','WEBP'): raise ValueError('Only JPG, PNG and WEBP images are accepted.')
            if source.width*source.height>MAX_PIXELS: raise ValueError('Image exceeds 25 megapixels.')
            source.load(); return ImageOps.exif_transpose(source).convert('RGB')
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e: raise ValueError('Unable to decode image safely.') from e

def quality(image):
    # Baseline heuristics, not calibrated leaf validation.
    gray=ImageOps.grayscale(image); gray.thumbnail((384,384))
    mean=ImageStat.Stat(gray).mean[0]
    blur=ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES).crop((1,1,gray.width-1,gray.height-1))).var[0] if min(gray.size)>4 else 0
    checks={'width':image.width,'height':image.height,'brightness':round(mean,2),'edge_variance':round(blur,2)}
    if min(image.size)<96: return False,'Image resolution is too low.',checks
    if mean<25 or mean>235: return False,'Image lighting is unsuitable.',checks
    if blur<12: return False,'Image may be too blurry.',checks
    return True,'Basic quality checks passed.',checks

def demo_predict(raw,crop='Auto'):
    h=fnv1a(raw); crop=('Cotton' if h%2 else 'Soybean') if crop=='Auto' else crop
    pool=[d for d in diseases() if d['crop']==crop and d['scope']=='model_candidate']; d=pool[h%len(pool)]
    return dict(status='demo',mode='demo',crop=crop,disease=d['name'],disease_id=d['id'],confidence=(72+(h>>8)%27)/100,severity=None,model='Deterministic demo',model_version='1.0',advisory=d,notes='Synthetic result; does not analyze symptoms. Do not use for treatment decisions.',quality_status='format checked only')

def mode():
    value=os.getenv('AGRISENSE_MODE','demo').lower()
    if value not in ('demo','real'): raise RuntimeError('AGRISENSE_MODE must be demo or real.')
    return value

def registry_path(): return Path(os.getenv('AGRISENSE_REGISTRY',str(ROOT/'models'/'registry.json'))).resolve()

@lru_cache(maxsize=2)
def read_registry(path):
    p=Path(path); cfg=json.loads(p.read_text(encoding="utf-8")); by_id={d['id']:d for d in diseases()}; models=cfg['models']
    if not isinstance(models,dict) or not {'leaf_gate','crop_router','cotton','soybean'}<=models.keys(): raise ValueError('Registry requires leaf_gate, crop_router, cotton, soybean.')
    for key,m in models.items():
        if m['format'] not in ('torchscript','onnx','pytorch'): raise ValueError(f'Invalid model format: {key}')
        if not (p.parent/m['path']).resolve().is_file(): raise FileNotFoundError(f'Missing model artifact for {key}: {m["path"]}')
        import hashlib
        if m.get("sha256") != hashlib.sha256((p.parent/m["path"]).read_bytes()).hexdigest():
            raise ValueError("Artifact checksum mismatch")
        labels=m['labels']; size=m['input_size']; mean=m['mean']; std=m['std']; temp=m.get('temperature',1.0); threshold=m.get('threshold',.7)
        if len(labels)<2 or len(set(labels))!=len(labels) or len(size)!=2 or min(size)<16 or max(size)>2048 or len(mean)!=3 or len(std)!=3 or any(s<=0 for s in std) or not 0<temp<=100 or not 0<threshold<=1: raise ValueError(f'Invalid metadata: {key}')
        if key=='leaf_gate' and set(labels)!={'leaf','non_leaf'}: raise ValueError('leaf_gate labels must be leaf/non_leaf.')
        if key=='crop_router' and set(labels)!={'Cotton','Soybean','Unsupported'}: raise ValueError('crop_router labels must be Cotton/Soybean/Unsupported.')
        if key in ('cotton','soybean') and any(l not in by_id or by_id[l]['crop']!=key.title() or by_id[l]['scope']!='model_candidate' for l in labels): raise ValueError(f'Invalid disease label for {key}.')
    return cfg

class Runner:
    def __init__(self,key,m,path):
        import numpy as np
        self.np=np; self.m=m; self.lock=threading.RLock(); self.model=None; self.session=None
        if m['format']=='onnx':
            import onnxruntime as ort
            self.session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
        else:
            import torch
            self.torch=torch
            if m['format']=='torchscript': self.model=torch.jit.load(str(path),map_location='cpu')
            else:
                import timm
                self.model=timm.create_model(m['architecture'],pretrained=False,num_classes=len(m['labels']))
                weights=torch.load(str(path),map_location='cpu',weights_only=True)
                self.model.load_state_dict(weights.get('state_dict',weights),strict=True)
            self.model.eval()
    def tensor(self,img):
        np=self.np; h,w=self.m['input_size']; x=np.asarray(img.resize((w,h),Image.Resampling.BILINEAR),dtype=np.float32)/255
        x=(x-np.asarray(self.m['mean'],dtype=np.float32))/np.asarray(self.m['std'],dtype=np.float32)
        return np.ascontiguousarray(x.transpose(2,0,1)[None])
    def infer(self,img):
        np=self.np; x=self.tensor(img)
        with self.lock:
            if self.session is not None: logits=self.session.run(None,{self.session.get_inputs()[0].name:x})[0]
            else:
                with self.torch.inference_mode(): logits=self.model(self.torch.from_numpy(x)).detach().cpu().numpy()
        logits=np.asarray(logits,dtype=np.float64)
        if logits.shape!=(1,len(self.m['labels'])) or not np.isfinite(logits).all(): raise ValueError('Model output must be finite [1, class_count] logits.')
        z=logits[0]/self.m.get('temperature',1.0); p=np.exp(z-z.max()); p/=p.sum(); i=int(p.argmax())
        return self.m['labels'][i],float(p[i]),i
    def gradcam(self,img,index):
        # Only eager PyTorch checkpoints with a configured spatial target layer.
        if self.m['format']!='pytorch' or not self.m.get('gradcam_layer'): return None
        torch=self.torch; np=self.np
        with self.lock,torch.enable_grad():
            layer=self.model.get_submodule(self.m['gradcam_layer']); cache={}
            def hook(mod,inp,out):
                if not isinstance(out,torch.Tensor) or out.ndim!=4: raise ValueError('Grad-CAM layer must output NCHW feature maps.')
                cache['act']=out; out.retain_grad()
            handle=layer.register_forward_hook(hook)
            try:
                x=torch.from_numpy(self.tensor(img)).requires_grad_(True); self.model.zero_grad(set_to_none=True); self.model(x)[0,index].backward()
                a=cache['act']; g=a.grad; cam=(g.mean((2,3),keepdim=True)*a).sum(1).relu()[0].detach().cpu().numpy(); cam=(cam-cam.min())/(cam.max()-cam.min()+1e-8)
                thumb=img.copy(); thumb.thumbnail((700,700)); mask=np.asarray(Image.fromarray((cam*255).astype('uint8')).resize(thumb.size,Image.Resampling.BILINEAR),dtype=np.float32)/255
                rgb=np.asarray(thumb,dtype=np.float32); heat=np.stack([255*mask,130*(1-mask),255*(1-mask)],axis=-1); blended=np.uint8(np.clip(rgb*(1-.45*mask[...,None])+heat*(.45*mask[...,None]),0,255)); buf=io.BytesIO(); Image.fromarray(blended).save(buf,format='PNG')
                overlay='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
                buf=io.BytesIO()
                Image.fromarray(np.uint8(heat)).save(buf,format='PNG')
                return overlay,'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
            finally: handle.remove(); self.model.zero_grad(set_to_none=True)

@lru_cache(maxsize=12)
def runner(path,key):
    m=read_registry(path)['models'][key]; return Runner(key,m,(Path(path).parent/m['path']).resolve())

def model_inventory():
    if mode()=='demo': return []
    cfg=read_registry(str(registry_path()))
    return [dict(crop=k.title(),name=m.get('name',k),version=m.get('version','unversioned'),format=m['format'],class_count=len(m['labels']),metrics=m.get('metrics',{})) for k,m in cfg['models'].items()]

def predict(image:bytes,crop='Auto',check_quality=False)->dict:
    start=time.perf_counter(); pid=str(uuid.uuid4())
    if crop not in ('Auto','Cotton','Soybean'): raise ValueError('Crop must be Auto, Cotton or Soybean.')
    im=decode(image); m=mode()
    if m=='demo':
        if check_quality:
            ok,msg,checks=quality(im)
            if not ok: raise ValueError(msg)
        out=demo_predict(image,crop)
        if check_quality: out.update(quality_status=msg,quality_checks=checks)
    else:
        path=str(registry_path()); cfg=read_registry(path)['models']; ok,msg,checks=quality(im)
        def reject(reason,c=None,confidence=None): return dict(status='rejected',mode='real',crop=c,confidence=confidence,severity=None,notes=reason,quality_status=msg,quality_checks=checks)
        if not ok: out=reject(msg)
        else:
            leaf,lp,_=runner(path,'leaf_gate').infer(im)
            if leaf!='leaf' or lp<cfg['leaf_gate'].get('threshold',.8): out=reject('Leaf not confidently detected. Upload a clearer leaf photo.',confidence=lp)
            else:
                found,cp,_=runner(path,'crop_router').infer(im)
                if found=='Unsupported' or cp<cfg['crop_router'].get('threshold',.8): out=reject('Crop unsupported or uncertain.',confidence=cp)
                elif crop!='Auto' and crop!=found: out=reject('Selected crop disagrees with automatic crop identification.',found,cp)
                else:
                    key=found.lower(); r=runner(path,key); label,prob,index=r.infer(im); threshold=cfg[key].get('threshold',.7)
                    if prob<threshold: out=reject('Disease confidence is below the configured threshold. Seek expert review.',found,prob)
                    else:
                        d=next(d for d in diseases() if d['id']==label); cam=None; extra=''
                        try: cam=r.gradcam(im,index)
                        except (ValueError,RuntimeError,AttributeError,KeyError): extra=' Grad-CAM could not be generated.'
                        out=dict(status='success',mode='real',crop=found,disease=d['name'],disease_id=label,confidence=prob,crop_confidence=cp,leaf_confidence=lp,severity=None,model=cfg[key].get('name',key),model_version=cfg[key].get('version','unversioned'),advisory=d,gradcam=cam[0] if cam else None,heatmap=cam[1] if cam else None,notes='Preliminary model screening; confidence is not diagnostic certainty. Confirm before treatment.'+extra,quality_status=msg,quality_checks=checks)
    out.update(prediction_id=pid,inference_time_ms=round((time.perf_counter()-start)*1000,2)); return out
