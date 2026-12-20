"""Convert a metrics array between JSON and CSV, preserving nested fields."""
import csv,json,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:])
with src.open(encoding='utf-8-sig',newline='') as f:
    rows=[{k:json.loads(v) for k,v in row.items()} for row in csv.DictReader(f)] if src.suffix=='.csv' else json.load(f)
if not isinstance(rows,list) or any(not {'crop','architecture','dataset','experiment'}<=r.keys() for r in rows):
    raise ValueError('Expected benchmark records')
with dst.open('w',encoding='utf8',newline='') as f:
    if dst.suffix=='.csv':
        w=csv.DictWriter(f,fieldnames=sorted({k for r in rows for k in r}))
        w.writeheader()
        for r in rows:w.writerow({k:json.dumps(r.get(k)) for k in w.fieldnames})
    else: json.dump(rows,f,allow_nan=False,indent=2)
