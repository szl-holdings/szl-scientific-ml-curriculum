import hashlib,json,tempfile,threading,urllib.request,urllib.error,sys
from pathlib import Path
from html.parser import HTMLParser
from observatory import projection,dashboard,make_server
p=Path(sys.argv[1]); data=projection(p)
checks=0
def check(ok, name):
    global checks
    if not ok:raise RuntimeError(name)
    checks+=1
check(data["rows"]==1056 and data["authority"]=="NONE","scope")
check(data["candidate_reduction_percent"]=="7.28","reduction")
check(len(data["folds"])==5,"folds")
check('href="evidence.json"' in dashboard(data,api_link="evidence.json"),"offline link")
with tempfile.TemporaryDirectory() as tmp:
    x=Path(tmp)/"tampered.json";x.write_bytes(p.read_bytes()+b" ")
    try:projection(x)
    except ValueError:check(True,"tamper rejected")
    else:raise RuntimeError("tampered accepted")
server=make_server(data)
th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
base="http://127.0.0.1:"+str(server.server_port)
try:
    with urllib.request.urlopen(base+"/",timeout=3) as r:
        page=r.read();check(r.status==200 and "text/html" in r.headers["Content-Type"],"html")
        check(b"REVIEW ONLY" in page and b"7.28%" in page and b"3168" in page,"render")
        check(b"receipt_sha256" in page and b"fold-level" in page.lower(),"lineage")
    with urllib.request.urlopen(base+"/api/v1/materials/evidence",timeout=3) as r:
        body=r.read();check(r.status==200 and json.loads(body)==data,"api")
        check(r.headers["Cache-Control"]=="no-store","cache")
    for path in ["/missing","/api/v1/materials/evidence?x=1"]:
        try:urllib.request.urlopen(base+path,timeout=3)
        except urllib.error.HTTPError as exc:check(exc.code==404,"unknown status")
        else:raise RuntimeError("unknown passed")
finally:server.shutdown();server.server_close();th.join()
print(json.dumps({"status":"LOCAL_REVIEW_ONLY","checks":checks,"html_sha256":hashlib.sha256(page).hexdigest(),"api_sha256":hashlib.sha256(body).hexdigest(),"receipt_sha256":data["receipt_sha256"]},sort_keys=True))
