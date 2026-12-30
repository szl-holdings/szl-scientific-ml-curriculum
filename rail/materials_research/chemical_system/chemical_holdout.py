import json,hashlib,re,collections,random,decimal,sys,math
from pathlib import Path
from fractions import Fraction
import argparse
a=argparse.ArgumentParser(description="Frozen research-only chemical-system comparison")
a.add_argument("--dataset",type=Path,required=True)
a.add_argument("--willay-core-dir",type=Path,required=True)
a.add_argument("--protocol",type=Path,required=True)
args=a.parse_args()
P=args.dataset.resolve()
W=args.willay_core_dir.resolve()
protocol_path=args.protocol.resolve()
sha=lambda b:hashlib.sha256(b).hexdigest()
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
Dec=decimal.Decimal
def req(x,m):
 if not x:raise ValueError(m)
raw=P.read_bytes()
req(sha(raw)=='6745137b965dfa9692fad0cd8fd623985054cdec8ca1a6c59e09ae2e629aaeb6','dataset')
req(sha((W/'pure_core.py').read_bytes())=='1f0566289d3e0dbbf6d1816ebccaf3d76e79f3c98d66c2117f6abc56bc0e2b3f','willay')
sys.path.insert(0,str(W))
from pure_core import Program,Value,unavailable
protocol={'schema':'szl.materials.chemical-system-holdout/v1','dataset_sha256':sha(raw),'source':'https://zenodo.org/records/4987552','group':'sorted unique chemical elements in validated formula, independent of proportions','split':'sha256 UTF-8 semicolon-joined elements mod5, frozen before scoring','primary':'pooled held-out MAE','secondary':'pooled held-out RMSE and support strata','predictors':['train-only global median','train-only space group median support>=5 else global','train-only crystal system median support>=5 else global','fixed train-wide label shuffle then space group median support>=5 else global'],'crystal_system_ranges':[2,15,74,142,167,194,230],'crystal_reference':'https://journals.iucr.org/j/issues/2026/01/00/yr5160/yr5160.pdf','shuffle_seed':'20261230+fold','controls':['duplicate IDs','cross-fold system','forbidden feature','missing output abstains','null feature matches global','leave-space-group-out fallback equal to train-only global'],'target':'positive historical DFPT computed n; no measurement, no sealed test, no official Matbench','scope':'REVIEW_ONLY','authority':'NONE'}
req(protocol_path.read_bytes()==canon(protocol),'protocol not frozen')
PAT=re.compile(r'[A-Z][a-z]?|[()]|[0-9]+(?:\.[0-9]+)?')
EL=re.compile(r'[A-Z][a-z]?')
NUM=re.compile(r'[0-9]+(?:\.[0-9]+)?')
def chem(s):
 toks=PAT.findall(s);req(toks and ''.join(toks)==s and len(toks)<=128,'formula')
 stack=[set()];i=0
 while i<len(toks):
  t=toks[i];i+=1
  if t=='(':
   req(len(stack)<8,'nesting');stack.append(set());continue
  if t==')':
   req(len(stack)>1 and bool(stack[-1]),'parenthesis');g=stack.pop();stack[-1].update(g)
  else:
   req(EL.fullmatch(t) is not None,'element');stack[-1].add(t)
  if i<len(toks) and NUM.fullmatch(toks[i]):
   req(Fraction(toks[i])>0,'count');i+=1
 req(len(stack)==1 and bool(stack[0]),'unbalanced')
 return ';'.join(sorted(stack[0]))
req(chem('Ba(AgS)2')==chem('Ag2BaS2') and chem('SiO2')==chem('Si2O3'),'chemical system parser')
for bad in ['(Si','Si0','O)2','2O','()']:
 try:chem(bad)
 except ValueError:pass
 else:raise ValueError('bad formula accepted')
def crystal(sg):
 req(type(sg) is int and 1<=sg<=230,'space group')
 return next(i for i,r in enumerate(protocol['crystal_system_ranges']) if sg<=r)
rs=[]
for r in json.loads(raw,parse_float=Dec):
 m=r['meta'];v=r['n'];sg=m['space_group'];mid=m['material_id'];g=chem(m['formula'])
 req(type(mid) is str and re.fullmatch(r'mp-[0-9]+',mid) is not None,'material identity')
 req(type(v) in (int,Dec) and Dec(v).is_finite() and v>0,'target')
 rs.append({'id':mid,'system':g,'fold':int(sha(g.encode()),16)%5,'sg':sg,'cs':crystal(sg),'y':Dec(v)})
def validate(rows):
 req(len({r['id'] for r in rows})==len(rows),'duplicate')
 by={}
 for r in rows:
  f=by.setdefault(r['system'],r['fold']);req(f==r['fold'],'system leakage')
 req(set(by.values())==set(range(5)),'empty fold')
validate(rs);req(len(rs)==1056,'coverage')
assignment=sha(canon(sorted((r['id'],r['system'],r['fold']) for r in rs)))
def med(v):
 req(bool(v),'empty median');s=sorted(v);n=len(s);return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2
def fit(train,feature):
 req(feature in (None,'sg','cs'),'forbidden feature')
 b=med([r['y'] for r in train]);z=collections.defaultdict(list)
 if feature:
  for r in train:z[r[feature]].append(r['y'])
 return b,{k:med(v) for k,v in z.items() if len(v)>=5}
program=Program('def main(p,y):\n err=p-y\n if err<0:\n  return -err\n return err')
digest=hashlib.sha256();pairs=0
def err(x,y,f,i,mid):
 global pairs
 got=program.run('main',(Value(Fraction(x),frozenset({'Synthetic','Reported'})),Value(Fraction(y),frozenset({'Reported'}))))
 req(got['proof_verified'] is False and got['measurement_verified'] is False and got['production_authority']=='NONE','authority')
 req(got['value']['labels']==['Reported','Synthetic'] and Fraction(*got['value']['data'])==Fraction(abs(x-y)),'error mismatch')
 digest.update(canon([f,mid,i,got['receipt_sha256']])+b'\n');pairs+=1
 return abs(x-y)
names=['global','space_group','crystal_system','shuffled_space_group']
tot={n:[Dec(0),Dec(0)] for n in names}
strata={k:{s:[0,Dec(0),Dec(0)] for s in ['supported','fallback']} for k in ['space_group','crystal_system']}
folds=[];seen=set()
for f in range(5):
 tr=[r for r in rs if r['fold']!=f];te=[r for r in rs if r['fold']==f]
 req(not ({r['system'] for r in tr}&{r['system'] for r in te}),'leakage')
 b,sm=fit(tr,'sg');bc,cm=fit(tr,'cs');bn,nm=fit(tr,None);req(b==bc==bn and not nm,'null')
 vals=[r['y'] for r in tr];random.Random(20261230+f).shuffle(vals)
 bs,sh=fit([{**r,'y':y} for r,y in zip(tr,vals)],'sg');req(bs==b,'shuffle distribution')
 s={n:[Dec(0),Dec(0)] for n in names};fallback={'space_group':0,'crystal_system':0}
 for r in te:
  req(r['id'] not in seen,'repeat');seen.add(r['id'])
  p=[b,sm.get(r['sg'],b),cm.get(r['cs'],b),sh.get(r['sg'],bs)]
  es=[err(x,r['y'],f,i,r['id']) for i,x in enumerate(p)]
  for n,e in zip(names,es):
   s[n][0]+=e;s[n][1]+=e*e;tot[n][0]+=e;tot[n][1]+=e*e
  for j,(n,key,model) in enumerate([('space_group','sg',sm),('crystal_system','cs',cm)],1):
   st='supported' if r[key] in model else 'fallback';fallback[n]+=int(st=='fallback')
   a=strata[n][st];a[0]+=1;a[1]+=es[0];a[2]+=es[j]
   if st=='fallback':req(es[j]==es[0],'fallback parity')
 folds.append({'fold':f,'train':len(tr),'test':len(te),'systems':len({r['system'] for r in te}),'mae':{n:str(s[n][0]/len(te)) for n in names},'fallback':fallback})
req(len(seen)==len(rs),'coverage')
for fn in [lambda:validate(rs+[rs[0]]),lambda:validate(rs+[{**rs[0],'id':'mp-99999999999','fold':(rs[0]['fold']+1)%5}]),lambda:fit(rs,'y')]:
 try:fn()
 except ValueError:pass
 else:raise ValueError('control accepted')
m=program.run('main',(unavailable('missing prediction'),Value(Fraction(2),frozenset({'Reported'}))))
req(m['value']['data'] is None and 'Unavailable' in m['value']['labels'],'missingness')
leave=0
for sg in sorted({r['sg'] for r in rs}):
 tr=[r for r in rs if r['sg']!=sg];te=[r for r in rs if r['sg']==sg]
 b,sm=fit(tr,'sg');req(sg not in sm,'heldout space group leaked')
 for r in te:
  req(sm.get(sg,b)==b,'leave-space-group-out fallback');leave+=1
req(leave==len(rs),'leave control coverage')
out={'schema':'szl.materials.chemical-system-holdout-receipt/v1','scope':'REVIEW_ONLY','physical_verified':False,'production_authority':'NONE','protocol_sha256':sha(protocol_path.read_bytes()),'dataset_sha256':sha(raw),'willay_source_sha256':sha((W/'pure_core.py').read_bytes()),'source_sha256':sha(Path(__file__).read_bytes()),'assignment_sha256':assignment,'rows':len(rs),'systems':len({r['system'] for r in rs}),'folds':folds,'mae':{n:str(tot[n][0]/len(rs)) for n in names},'rmse':{n:str((tot[n][1]/len(rs)).sqrt()) for n in names},'strata':{n:{k:{'rows':a[0],'global_mae':str(a[1]/a[0]) if a[0] else None,'candidate_mae':str(a[2]/a[0]) if a[0] else None} for k,a in v.items()} for n,v in strata.items()},'comparisons':pairs,'comparison_digest':digest.hexdigest(),'leave_space_group_out_fallback_checks':leave,'controls_passed':6}
print(json.dumps(out,sort_keys=True,separators=(',',':')))
