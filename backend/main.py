from pathlib import Path
import sys,os,sqlite3,logging
from datetime import datetime,timezone
from fastapi import FastAPI,File,UploadFile,Form,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from starlette.concurrency import run_in_threadpool
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'streamlit'))
from utils.predict import predict,mode,diseases,model_inventory,decode,quality,MAX_BYTES
from . import schemas
app=FastAPI(title='AgriSense API',version='1.0.0')
origins=os.getenv('AGRISENSE_CORS','http://localhost:8000,http://127.0.0.1:8000,http://localhost:8080,http://127.0.0.1:8080').split(',')
app.add_middleware(CORSMiddleware,allow_origins=[o.strip() for o in origins if o.strip()],allow_methods=['GET','POST'],allow_headers=['Content-Type'],allow_credentials=False)
async def read_image(image):
    raw=await image.read(MAX_BYTES+1);await image.close()
    if len(raw)>MAX_BYTES: raise HTTPException(413,'Image exceeds 10 MB.')
    return raw
@app.get('/health',response_model=schemas.Health,response_model_exclude_unset=True)
def health():
    try: models=model_inventory();return {'status':'ok','mode':mode(),'model_count':len(models)}
    except Exception: logging.exception('Model registry unavailable');raise HTTPException(503,'Model registry is unavailable. Check server logs.')
@app.get('/models',response_model=schemas.Inventory,response_model_exclude_unset=True)
def models():
    try:return {'mode':mode(),'models':model_inventory()}
    except Exception: logging.exception('Registry error');raise HTTPException(503,'Model registry unavailable.')
@app.get('/diseases',response_model=list[schemas.Condition],response_model_exclude_unset=True)
def library():return diseases()
@app.get('/treatment/{disease_id}',response_model=schemas.Condition,response_model_exclude_unset=True)
def treatment(disease_id:str):
    for d in diseases():
        if d['id']==disease_id:return d
    raise HTTPException(404,'Unknown disease ID.')
@app.post('/validate',response_model=schemas.Validation,response_model_exclude_unset=True)
async def validate(image:UploadFile=File(...)):
    raw=await read_image(image)
    try: ok,msg,checks=await run_in_threadpool(lambda:quality(decode(raw)));return {'accepted':ok,'message':msg,'checks':checks,'leaf_verified':False}
    except ValueError as e:raise HTTPException(422,str(e))
@app.post('/predict',response_model=schemas.Prediction,response_model_exclude_unset=True)
async def diagnosis(image:UploadFile=File(...),crop:str=Form('Auto'),check_quality:bool=Form(False)):
    raw=await read_image(image)
    try:return await run_in_threadpool(predict,raw,crop,check_quality)
    except ValueError as e:raise HTTPException(422,str(e))
    except Exception:logging.exception('Prediction failed');raise HTTPException(503,'Prediction engine unavailable; no demo fallback was used.')
class Feedback(BaseModel):
    prediction_id:str|None=Field(default=None,max_length=80)
    message:str=Field(min_length=1,max_length=500)
@app.post('/feedback',response_model=schemas.Receipt,response_model_exclude_unset=True)
def feedback(body:Feedback):
    p=Path(os.getenv('AGRISENSE_FEEDBACK_DB',str(ROOT/'feedback.sqlite3')));p.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(p) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS feedback (timestamp TEXT, prediction_id TEXT, message TEXT)');conn.execute('INSERT INTO feedback VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),body.prediction_id,body.message))
    return {'status':'recorded'}
import asyncio, json, time
from collections import deque
from utils.predict import registry_path, runner, read_registry
from fastapi.responses import JSONResponse
from functools import lru_cache
from PIL import Image

requests=deque()
@app.middleware("http")
async def guard(request,call_next):
    if request.method=="POST":
        length=request.headers.get("content-length","")
        if not length.isdecimal() or len(length)>10 or int(length)>MAX_BYTES+65536:
            return JSONResponse({"detail":"Size limit or missing length"},413)
        now=time.monotonic()
        while requests and requests[0][0]<now-60: requests.popleft()
        host=request.client.host if request.client else "unknown"
        if len(requests)>=1000 or sum(ip==host for _,ip in requests)>=60:
            return JSONResponse({"detail":"Retry later"},429)
        requests.append((now,host))
    try: return await asyncio.wait_for(call_next(request),30)
    except asyncio.TimeoutError: return JSONResponse({"detail":"Timeout"},504)

@lru_cache(maxsize=1)
def smoke(path):
    for key in read_registry(path)["models"]:
        runner(path,key).infer(Image.new("RGB",(224,224)))
    return True

@app.get("/ready",response_model=schemas.Ready,response_model_exclude_unset=True)
def ready():
    try:
        real=mode()=="real" and smoke(str(registry_path()))
        return dict(ready=True,mode=mode(),models_ready=real,crops=["Cotton","Soybean"])
    except Exception: raise HTTPException(503,"Models unavailable")

@app.get("/benchmarks")
def benchmarks()->list[dict]:
    return json.loads((ROOT/"benchmarks.json").read_text(encoding="utf8"))

@app.post("/identify-crop",response_model=schemas.Routing,response_model_exclude_unset=True)
async def identify(image:UploadFile):
    raw=await read_image(image)
    return await run_in_threadpool(route_image,raw)

def route_image(raw):
    if mode()!="real": raise HTTPException(503,"Router unavailable in demo")
    try:
        im=decode(raw)
        if not quality(im)[0]: raise HTTPException(422,"Unsuitable image")
        path=str(registry_path())
        for key in ("leaf_gate","crop_router"):
            model=runner(path,key)
            label,p,_=model.infer(im)
            if label in ("non_leaf","Unsupported") or p<model.m.get("threshold",.8):
                return dict(status="rejected")
        return dict(status="success",crop=label,confidence=p)
    except HTTPException: raise
    except ValueError: raise HTTPException(422,"Invalid image or model output")
    except Exception: raise HTTPException(503,"Identification unavailable")

# Keep static route last, after all API endpoints.
app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')
