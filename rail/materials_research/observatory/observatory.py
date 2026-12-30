"""Read-only review projection of one content-pinned scientific receipt."""
from decimal import Decimal
from pathlib import Path
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import argparse, hashlib, json, re

PIN = "369132ff306eacd9b84a1603679fc1511d0abb5a609431e83fc8af73d03e7837"
RESEARCH = "REVIEW_ONLY"
def require(ok, message):
    if not ok:
        raise ValueError(message)
def unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate JSON key")
        out[k] = v
    return out
def decimal(value):
    require(isinstance(value,str) and re.fullmatch(r"-?[0-9]{1,5}(?:\.[0-9]{1,40})?",value) is not None, "invalid decimal")
    return Decimal(value)
def projection(path):
    with Path(path).open("rb") as f:
        raw=f.read(65537)
    require(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==PIN,"receipt hash mismatch")
    obj=json.loads(raw, object_pairs_hook=unique_pairs)
    p=obj["result"]
    require(obj["status"]==RESEARCH and p["schema"]=="szl.materials.grouped-baseline-receipt/v1", "unexpected scope")
    require(p["physical_verified"] is False and p["production_authority"]=="NONE","unexpected authority")
    require(obj["normal_log_sha256"]==obj["optimized_log_sha256"],"replay mismatch")
    rows,folds=p["rows"],p["folds"]
    require(type(rows) is int and rows==1056 and p["coverage"]==rows and len(folds)==5,"coverage")
    require([f["fold"] for f in folds]==list(range(5)) and sum(f["test"] for f in folds)==rows,"fold coverage")
    require(all(type(f["test"]) is int and 0<f["test"]<rows and f["train"]+f["test"]==rows and 0<=f["candidate_fallback"]<=f["test"] for f in folds),"fold counts")
    for key, fk in [("global_mae","baseline_mae"),("group_median_mae","candidate_mae"),("shuffled_group_mae","shuffle_mae")]:
        avg=sum(decimal(f[fk])*f["test"] for f in folds)/rows
        require(abs(avg-decimal(p[key]))<Decimal("1e-24"),"aggregate mismatch")
    require(p["willay_exact_error_comparisons"]==3*rows,"comparison coverage")
    require(decimal(p["global_mae"])>0 and decimal(p["group_median_mae"])>=0,"invalid error")
    reduction=(1-decimal(p["group_median_mae"])/decimal(p["global_mae"]))*100
    return {"schema":"szl.materials.observatory/v1","status":RESEARCH,"authority":"NONE","physical_verified":False,
      "receipt_sha256":PIN,"dataset_sha256":p["dataset_sha256"],"protocol_sha256":p["protocol_sha256"],
      "assignment_sha256":p["assignment_sha256"],"comparison_digest":p["comparison_digest"],
      "scope":p["scope"],"rows":rows,"groups":p["groups"],"folds":folds,"negative_controls":p["negative_controls"],
      "mae":{"baseline":p["global_mae"],"candidate":p["group_median_mae"],"shuffle":p["shuffled_group_mae"]},
      "candidate_reduction_percent":str(reduction.quantize(Decimal("0.01"))),
      "willay_comparisons_per_mode":p["willay_exact_error_comparisons"],"replay_modes":["normal","optimized"],
      "independent_review":"PENDING","source":"https://zenodo.org/records/4987552"}
def dashboard(p, api_link="/api/v1/materials/evidence"):
    e=lambda x:escape(str(x),quote=True)
    def fmt(x): return f"{decimal(x):.4f}"
    cards="".join(f'<div class="card"><span>{e(k)}</span><strong>{fmt(v)}</strong><meter min="0" max="1" value="{e(v)}">{fmt(v)}</meter></div>' for k,v in p["mae"].items())
    table="".join(f'<tr><th scope="row">{f["fold"]}</th><td>{f["test"]}</td><td>{fmt(f["baseline_mae"])}</td><td>{fmt(f["candidate_mae"])}</td><td>{fmt(f["shuffle_mae"])}</td><td>{f["candidate_fallback"]}</td></tr>' for f in p["folds"])
    controls="".join(f"<li>{e(x)}: passed</li>" for x in p["negative_controls"])
    refs="".join(f"<dt>{e(k)}</dt><dd><code>{e(p[k])}</code></dd>" for k in ("receipt_sha256","dataset_sha256","protocol_sha256","assignment_sha256","comparison_digest"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SZL Materials Evidence Observatory</title><style>body{{background:#091421;color:#ecf6ff;font:16px system-ui;margin:0}}main{{max-width:1040px;margin:auto;padding:24px}}header{{border-bottom:1px solid #36536c}}h1{{font-size:clamp(1.8rem,4vw,3rem)}}a{{color:#6eecdf}}.pill{{color:#ffd682;border:1px solid #ffd682;padding:4px 8px;border-radius:6px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}}.card,section{{background:#13283a;border:1px solid #35586e;border-radius:12px;padding:18px;margin-top:14px}}strong{{font-size:2rem;display:block}}meter{{width:100%}}table{{width:100%;border-collapse:collapse}}th,td{{text-align:right;padding:7px;border-bottom:1px solid #426071}}dd{{overflow-wrap:anywhere;margin:0 0 8px}}.scroll{{overflow:auto}}svg{{max-width:100%;height:auto}}svg text{{font-size:15px;fill:#ecf6ff}}.node{{fill:#203e55;stroke:#6eecdf;stroke-width:2}}.edge{{stroke:#6eecdf;stroke-width:2;marker-end:url(#arrow)}}:focus-visible{{outline:3px solid #ffd682}}</style></head><body><main><header><p>SZL HOLDINGS / SCIENTIFIC ML / WILLAY</p><h1>Materials Evidence Observatory</h1><p><span class="pill">REVIEW ONLY</span>?Independent reproduction pending ? production authority NONE</p><p>{e(p['scope'])}</p><p><a href="{e(p['source'])}">CC0 source dataset</a> ? <a href="{e(api_link)}">Machine-readable evidence</a></p></header><section><h2>Held-out mean absolute error</h2><p>{p['rows']} observations ? {p['groups']} composition groups ? five folds</p><div class="grid">{cards}</div><p>Candidate MAE is {e(p['candidate_reduction_percent'])}% lower descriptively. Not a statistical superiority or materials measurement claim.</p></section><section><h2>Evidence lineage</h2><svg role="img" aria-label="Dataset to frozen split to compared baselines to Willay numerical check to review receipt" viewBox="0 0 760 200"><defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0 L6 3 L0 6Z" fill="#6eecdf"/></marker></defs><path class="edge" d="M130 100H165 M295 100H330 M460 100H495 M625 100H655"/><g class="node"><rect x="5" y="70" width="125" height="60" rx="9"/><rect x="165" y="70" width="130" height="60" rx="9"/><rect x="330" y="70" width="130" height="60" rx="9"/><rect x="495" y="70" width="130" height="60" rx="9"/><rect x="655" y="70" width="100" height="60" rx="9"/></g><g text-anchor="middle"><text x="68" y="105">Source</text><text x="230" y="105">Group split</text><text x="395" y="105">MAE comparison</text><text x="560" y="105">Willay check</text><text x="705" y="105">Receipt</text></g></svg><p>{p['willay_comparisons_per_mode']} exact error comparisons per mode; normal and optimized replay match. Diagram shows the recorded derivation, not a physical model or signed proof.</p></section><section><h2>Fold-level results</h2><div class="scroll"><table><thead><tr><th scope="col">Fold</th><th scope="col">Held-out</th><th scope="col">Baseline</th><th scope="col">Candidate</th><th scope="col">Shuffle</th><th scope="col">Fallbacks</th></tr></thead><tbody>{table}</tbody></table></div><h3>Negative controls</h3><ul>{controls}</ul></section><section><h2>Content identity</h2><dl>{refs}</dl><p>Content pin is not a signature or proof of authorship; no live inference, training, publication or measurement.</p></section></main></body></html>"""
def make_server(data):
    routes={"/":("text/html; charset=utf-8",dashboard(data).encode()),"/api/v1/materials/evidence":("application/json",json.dumps(data,sort_keys=True,separators=(",",":")).encode())}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            item=routes.get(self.path)
            if item is None:
                self.send_error(404);return
            kind,body=item
            self.send_response(200)
            self.send_header("Content-Type",kind)
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers();self.wfile.write(body)
        def log_message(self,*args):pass
    return HTTPServer(("127.0.0.1",0),Handler)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--receipt",required=True)
    m=a.add_mutually_exclusive_group(required=True)
    m.add_argument("--output")
    m.add_argument("--serve",action="store_true")
    v=a.parse_args()
    p=projection(v.receipt)
    if v.serve:
        server=make_server(p)
        print(f"http://127.0.0.1:{server.server_port}/",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
        raise SystemExit(0)
    output=Path(v.output)
    output.mkdir(exist_ok=False)
    (output/"index.html").write_text(dashboard(p,api_link="evidence.json"),encoding="utf-8")
    (output/"evidence.json").write_text(json.dumps(p,sort_keys=True,indent=2)+"\n",encoding="utf-8")
