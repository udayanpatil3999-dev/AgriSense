"""Input directory layout: label/group/photo.jpg. Group by plant or plot."""
import argparse,hashlib,json
from pathlib import Path
from PIL import Image,ImageOps
from sklearn.model_selection import StratifiedGroupKFold
import numpy as np

def prepare(folder):
    rows=[]; seen={}; near={}; review=[]
    for p in sorted(folder.glob('*/*/*')):
        if not p.is_file(): continue
        try:
            with Image.open(p) as im:
                im.load()
                thumb=np.asarray(ImageOps.grayscale(im).resize((9,8)))
        except Exception:
            review.append(['invalid',str(p)]); continue
        digest=hashlib.sha256(p.read_bytes()).hexdigest()
        if digest in seen:
            review.append(['duplicate',str(p),seen[digest]]); continue
        seen[digest]=str(p)
        h=int.from_bytes(np.packbits(thumb[:,1:]>thumb[:,:-1]).tobytes(),'big')
        for other,path in near.items():
            if (h^other).bit_count()<=4:
                review.append(['review',str(p),path]); break
        near[h]=str(p)
        rows.append(dict(path=str(p.resolve()),label=p.parent.parent.name,group=p.parent.name,sha256=digest))
    Path('data').mkdir(exist_ok=True)
    Path('data/review.json').write_text(json.dumps(review,indent=2),encoding='utf8')
    y=[r['label'] for r in rows]
    groups=[r['group'] for r in rows]
    split=StratifiedGroupKFold(20,shuffle=True,random_state=42)
    for i,(_,idx) in enumerate(split.split(rows,y,groups)):
        for j in idx: rows[j]['split']='train' if i<14 else 'val' if i<17 else 'test'
    for subset in ('train','val','test'):
        if {r['label'] for r in rows if r['split']==subset}!=set(y):
            raise ValueError('Missing class in '+subset+'. Review group counts.')
    Path('data/manifest.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    prepare(parser.parse_args().folder)
