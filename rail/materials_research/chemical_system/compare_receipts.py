"""Review-only projection of two exact public-computed-property aggregate receipts."""
from pathlib import Path
from decimal import Decimal
from html import escape
import argparse, hashlib, json, re
OLD="369132ff306eacd9b84a1603679fc1511d0abb5a609431e83fc8af73d03e7837"
NEW="8993e9192f044719c7f5da2117ac59b3ae8880947388cecb1553534962858723"
def req(v,m):
 if not v:raise ValueError(m)
def pairs(ps):
 d={}
 for k,v in ps:
  req(k not in d,"duplicate key");d[k]=v
 return d
def read(path,pin):
 with Path(path).open("rb") as f:b=f.read(65537)
 req(len(b)<=65536 and hashlib.sha256(b).hexdigest()==pin,"pinned receipt mismatch")
 return json.loads(b,object_pairs_hook=pairs)
def dec(v):
 req(type(v) is str and re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,40})?",v) is not None,"nonnegative decimal expected")
 return Decimal(v)
def validate_folds(folds, total):
 req(type(total) is int and total>0 and type(folds) is list and len(folds)==5,"fold count")
 req(all(type(f) is dict and type(f.get("fold")) is int for f in folds),"fold identity")
 req([f["fold"] for f in folds]==list(range(5)),"fold order/uniqueness")
 for f in folds:
  req(all(type(f.get(k)) is int and f[k]>=0 for k in ("heldout","support","fallback")),"fold counts")
  req(f["heldout"]>0 and f["heldout"]==f["support"]+f["fallback"],"fold coverage")
 req(sum(f["heldout"] for f in folds)==total,"total coverage")
def validate_graph(nodes,edges,n_nodes,n_edges):
 req(type(nodes) is list and type(edges) is list and len(nodes)==n_nodes and len(edges)==n_edges,"graph count")
 req(all(type(n) is dict and type(n.get("id")) is str and bool(n["id"]) for n in nodes),"node identity")
 ids=[n["id"] for n in nodes];known=set(ids);req(len(ids)==len(known),"duplicate node")
 seen=set()
 for e in edges:
  req(type(e) is dict and all(type(e.get(k)) is str and bool(e[k]) for k in ("from","to","type")),"edge identity")
  req(e["from"] in known and e["to"] in known and e["from"]!=e["to"],"invalid endpoint")
  key=(e["from"],e["to"],e["type"]);req(key not in seen,"duplicate typed edge");seen.add(key)
def row(label,r,base,cand,shuffle,old):
 req(r["physical_verified"] is False and r["production_authority"]=="NONE","authority")
 folds=r["folds"];n=r["rows"]
 req(type(n) is int and n==1056 and all(type(f.get("fold")) is int for f in folds) and [f["fold"] for f in folds]==list(range(5)),"coverage")
 req(sum(f["test"] for f in folds)==n and all(type(f["test"]) is int and 0<f["test"]<n and type(f["train"]) is int and f["train"]+f["test"]==n for f in folds),"fold counts")
 rows=[]
 for f in folds:
  b=f["baseline_mae"] if old else f["mae"]["global"]
  c=f["candidate_mae"] if old else f["mae"]["space_group"]
  sh=f["shuffle_mae"] if old else f["mae"]["shuffled_space_group"]
  fallback=f["candidate_fallback"] if old else f["fallback"]["space_group"]
  req(type(fallback) is int and 0<=fallback<=f["test"],"fallback")
  rows.append({"fold":f["fold"],"heldout":f["test"],"fallback":fallback,"support":f["test"]-fallback,"baseline":b,"candidate":c,"shuffle":sh})
 for key,target in zip(("baseline","candidate","shuffle"),(base,cand,shuffle)):
  avg=sum(dec(x[key])*x["heldout"] for x in rows)/n
  req(abs(avg-dec(target))<Decimal("1e-24"),"aggregate")
 validate_folds(rows,n)
 fb=sum(x["fallback"] for x in rows)
 req(dec(base)>0,"baseline zero")
 return {"protocol":label,"rows":n,"support":n-fb,"fallback":fb,"mae":{"global":base,"space_group":cand,"shuffled":shuffle},"improvement_percent":str(((1-dec(cand)/dec(base))*100).quantize(Decimal(".01"))),"folds":rows,"protocol_sha256":r["protocol_sha256"],"assignment_sha256":r["assignment_sha256"]}
def project(oldpath,newpath):
 a=read(oldpath,OLD);b=read(newpath,NEW)
 req(a["status"]==b["status"]=="REVIEW_ONLY" and b["authority"]=="NONE","scope")
 x,y=a["result"],b["result"]
 req(x["dataset_sha256"]==y["dataset_sha256"]=="6745137b965dfa9692fad0cd8fd623985054cdec8ca1a6c59e09ae2e629aaeb6","dataset")
 req(b["same_results_except_source_identity"] is True and b["portable_result_source_sha256"]==y["source_sha256"],"source identity")
 first=row("Reduced composition",x,x["global_mae"],x["group_median_mae"],x["shuffled_group_mae"],True)
 second=row("Chemical system",y,y["mae"]["global"],y["mae"]["space_group"],y["mae"]["shuffled_space_group"],False)
 second["systems"]=y["systems"];second["crystal_system_mae"]=y["mae"]["crystal_system"];second["leave_space_group_out_fallback_checks"]=y["leave_space_group_out_fallback_checks"]
 req(second["fallback"]==y["strata"]["space_group"]["fallback"]["rows"] and second["support"]==y["strata"]["space_group"]["supported"]["rows"],"stratum")
 req(dec(y["strata"]["space_group"]["fallback"]["global_mae"])==dec(y["strata"]["space_group"]["fallback"]["candidate_mae"]),"fallback parity")
 nodes=[{"id":"dataset","label":"CC0 dataset","type":"data","xyz":[0,-2.6,-1.5]},{"id":"composition","label":"Composition split","type":"protocol","xyz":[-2,0,-0.2]},{"id":"chemical","label":"Chemical system split","type":"protocol","xyz":[2,0,-0.2]}]
 edges=[{"from":"dataset","to":k,"type":"evaluated_under"} for k in ["composition","chemical"]]
 for j,(k,rr) in enumerate(zip(["composition","chemical"],[first,second])):
  for f in rr["folds"]:
   i=f["fold"];key=f"{k}-{i}";nodes.append({"id":key,"label":f"{k} fold {i}","type":"fold","xyz":[(-3.4 if j==0 else 3.4),(i-2)*0.85,0.8],"heldout":f["heldout"],"fallback":f["fallback"],"candidate_mae":f["candidate"]});edges.append({"from":k,"to":key,"type":"contains_fold"})
 validate_graph(nodes,edges,13,12)
 return {"schema":"szl.materials.comparison-projection/v1","status":"REVIEW_ONLY","authority":"NONE","independent_review":"PENDING","physical_verified":False,"source":"https://zenodo.org/records/4987552","receipts":[OLD,NEW],"dataset_sha256":x["dataset_sha256"],"protocols":[first,second],"graph":{"nodes":nodes,"edges":edges,"layout":"illustrative coordinates, actual recorded protocol membership; not a physical reconstruction"}}
def html(p):
 esc=lambda x:escape(str(x),quote=True)
 table=""
 for r in p["protocols"]:
  table+=f'<h2>{esc(r["protocol"])}</h2><p>{r["rows"]} observations | {r["support"]} supported | {r["fallback"]} fallback | {esc(r["improvement_percent"])}% descriptive MAE reduction</p><table><thead><tr><th>Fold</th><th>Held-out</th><th>Supported</th><th>Fallback</th><th>Global MAE</th><th>Candidate MAE</th><th>Shuffled MAE</th></tr></thead><tbody>'
  for f in r["folds"]:table+=f'<tr><th>{f["fold"]}</th><td>{f["heldout"]}</td><td>{f["support"]}</td><td>{f["fallback"]}</td><td>{dec(f["baseline"]):.4f}</td><td>{dec(f["candidate"]):.4f}</td><td>{dec(f["shuffle"]):.4f}</td></tr>'
  table+='</tbody></table>'
 data=json.dumps(p["graph"],separators=(",",":")).replace("<","\\u003c")
 return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>SZL Materials Evidence Comparison</title><style>body{{font:16px system-ui;color:#e9f6ff;background:#071525;margin:0}}main{{max-width:1040px;margin:auto;padding:24px}}section{{margin-top:1em;border:1px solid #36556f;border-radius:12px;padding:14px;background:#10283a}}h1{{font-size:clamp(1.6rem,4vw,3rem)}}a{{color:#75e8d4}}table{{border-collapse:collapse;width:100%;display:block;overflow:auto}}td,th{{padding:8px;text-align:right;border-bottom:1px solid #35556e}}button{{padding:9px;border-radius:6px;color:#e9f6ff;background:#203d55}}button:focus-visible{{outline:3px solid #ffd682}}svg{{width:100%;height:auto;min-height:250px}}svg text{{fill:#e9f6ff;font-size:13px}}code{{overflow-wrap:anywhere}}</style><main><h1>SZL Materials Evidence Comparison</h1><p>REVIEW ONLY | no independent technical approval | no physical measurement or production authority</p><p><a href="https://zenodo.org/records/4987552">CC0 computed-property dataset</a> | <a href="comparison.json">Exact evidence graph JSON</a></p><section><h2>Three-dimensional evidence layout</h2><p>Rotate the illustrative graph of actual dataset, protocol and fold membership. This is not a physical reconstruction. C0-C4 are composition folds; S0-S4 are chemical-system folds. All numeric evidence is in the tables below.</p><button id="left" type="button">Rotate left</button> <button id="right" type="button">Rotate right</button> <button id="reset" type="button">Reset</button><svg id="graph" role="img" aria-label="One dataset, two evaluation protocols, five fold nodes each" viewBox="0 0 1000 500"></svg></section><section>{table}<p>Crystal-system MAE: {dec(p["protocols"][1]["crystal_system_mae"]):.4f}; leave-space-group-out fallback comparisons: {p["protocols"][1]["leave_space_group_out_fallback_checks"]}.</p></section><section><h2>Receipt identities</h2><ul>{"".join(f"<li><code>{esc(x)}</code></li>" for x in p["receipts"])}</ul><p>Same public computed targets, different group splits; neither is a sealed benchmark. The relative reductions must not be pooled as independent statistical replications.</p></section></main><script id="graph-data" type="application/json">{data}</script><script>const G=JSON.parse(document.getElementById("graph-data").textContent),svg=document.getElementById("graph");let angle=.25;const ns="http://www.w3.org/2000/svg";function point(n){{let [x,y,z]=n.xyz,c=Math.cos(angle),s=Math.sin(angle),u=x*c+z*s,v=-x*s+z*c,k=70/(1+v*.045);return [500+u*k,250+y*k,v]}}function elem(tag,attrs,text){{let e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text!==undefined)e.textContent=text;svg.append(e)}}function draw(){{svg.replaceChildren();let pts=new Map(G.nodes.map(n=>[n.id,point(n)]));for(const e of G.edges){{let a=pts.get(e.from),b=pts.get(e.to);elem("line",{{x1:a[0],y1:a[1],x2:b[0],y2:b[1],stroke:"#557b9b","stroke-width":1.5}})}}for(const n of [...G.nodes].sort((a,b)=>pts.get(b.id)[2]-pts.get(a.id)[2])){{let [x,y]=pts.get(n.id);elem("circle",{{cx:x,cy:y,r:n.type==="fold"?5:11,fill:n.type==="fold"?"#75e8d4":"#ffd682"}});elem("text",{{x:x+(n.type==="fold"?9:0),y:y+(n.type==="protocol"?24:n.type==="fold"?-8:-16),"text-anchor":n.type==="fold"?"start":"middle"}},n.type==="fold"?(n.id.startsWith("composition")?"C":"S")+n.id.slice(-1):n.label)}}}}document.getElementById("left").addEventListener("click",()=>{{angle=Math.max(-.7,angle-.2);draw()}});document.getElementById("right").addEventListener("click",()=>{{angle=Math.min(.7,angle+.2);draw()}});document.getElementById("reset").addEventListener("click",()=>{{angle=.25;draw()}});draw();</script></html>"""
if __name__=="__main__":
 a=argparse.ArgumentParser();a.add_argument("--historical",required=True);a.add_argument("--chemical",required=True);a.add_argument("--output",required=True);x=a.parse_args();p=project(x.historical,x.chemical);out=Path(x.output);out.mkdir(exist_ok=False);(out/"comparison.json").write_text(json.dumps(p,sort_keys=True,indent=2)+"\n",encoding="utf8");(out/"index.html").write_text(html(p),encoding="utf8")
