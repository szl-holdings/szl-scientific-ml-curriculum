import json,hashlib,sys,tempfile
from pathlib import Path
from compare_receipts import project,html
a,b=map(Path,sys.argv[1:]);p=project(a,b)
def check(x,m):
 if not x:raise RuntimeError(m)
check(p["authority"]=="NONE" and p["status"]=="REVIEW_ONLY","authority")
check([r["support"] for r in p["protocols"]]==[924,932],"support counts")
check([r["fallback"] for r in p["protocols"]]==[132,124],"fallback counts")
check(len(p["graph"]["nodes"])==13 and len(p["graph"]["edges"])==12,"graph")
check({e["from"] for e in p["graph"]["edges"]}|{e["to"] for e in p["graph"]["edges"]}=={x["id"] for x in p["graph"]["nodes"]},"edge closure")
page=html(p);check("Rotate left" in page and "REVIEW ONLY" in page and "comparison.json" in page,"ui")
with tempfile.TemporaryDirectory() as t:
 for path,other,first in [(a,b,True),(b,a,False)]:
  q=Path(t)/"tampered.json";q.write_bytes(path.read_bytes()+b" ")
  try:project(q,other) if first else project(other,q)
  except ValueError:pass
  else:raise RuntimeError("altered receipt accepted")
print(json.dumps({"status":"REVIEW_ONLY","checks":8,"nodes":13,"edges":12,"html_sha256":hashlib.sha256(page.encode()).hexdigest(),"json_sha256":hashlib.sha256(json.dumps(p,sort_keys=True,separators=(",",":")).encode()).hexdigest()},sort_keys=True))
