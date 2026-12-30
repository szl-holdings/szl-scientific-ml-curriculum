import pathlib,json,hashlib,decimal,re,math,collections,random,sys
from fractions import Fraction
import argparse
ap=argparse.ArgumentParser(description='Review-only public computed refractive-index baseline')
ap.add_argument('--dataset',type=pathlib.Path,required=True)
ap.add_argument('--output-dir',type=pathlib.Path,required=True)
ap.add_argument('--willay-core-dir',type=pathlib.Path,required=True)
args=ap.parse_args()
D=args.output_dir.resolve()
W=args.willay_core_dir.resolve()
sha=lambda b:hashlib.sha256(b).hexdigest()
def require(ok,reason):
 if not ok:raise ValueError(reason)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
require(sha((W/'pure_core.py').read_bytes())=='1f0566289d3e0dbbf6d1816ebccaf3d76e79f3c98d66c2117f6abc56bc0e2b3f','source')
sys.path.insert(0,str(W))
from pure_core import Program,Value,unavailable
raw=args.dataset.resolve().read_bytes()
require(sha(raw)=='6745137b965dfa9692fad0cd8fd623985054cdec8ca1a6c59e09ae2e629aaeb6','dataset hash')
protocol={'schema':'szl.materials.grouped-baseline/v1','dataset_doi':'10.5061/dryad.ph81h','record':'https://zenodo.org/records/4987552','dataset_sha256':sha(raw),'publisher_md5':'8b2b888dd864740eaa24a5237e665f6c','license':'CC0-1.0 (Zenodo record declaration)','source_paper':'https://doi.org/10.1038/sdata.2016.134','target':'n (DFPT computed refractive index, not measured)','features':['meta.space_group'],'group':'canonical reduced composition from metadata formula (no target use)','split':'sha256 UTF-8 canonical group string mod 5; publicly available target, not sealed or official Matbench folds','global_baseline':'train-only median n','candidate':'train-only median per space_group when group has >=5 training rows, otherwise global median','negative':'train-label permutation within each training fold, fixed seed 20261230+fold; constant/null feature matches global baseline; invalid and missing controls','metric':'per-fold and aggregate paired absolute error, availability count; descriptive fold spread only, no calibrated prediction interval','authority':'NONE'}
protocol['schema_revision']='v2: parser-only schema correction before any scores, 60 parenthesized formulas observed; original frozen plan retained'
pr=D/'protocol-v2.json'
if not pr.exists():pr.write_bytes(canon(protocol));pr.chmod(0o600)
require(pr.read_bytes()==canon(protocol),'frozen protocol')
rows=json.loads(raw,parse_float=decimal.Decimal)
require(type(rows) is list and len(rows)==1056,'count')
PAT=re.compile(r'[A-Z][a-z]?|[()]|[0-9]+(?:\.[0-9]+)?')
NUM=re.compile(r'[0-9]+(?:\.[0-9]+)?')
def group(formula):
 tokens=PAT.findall(formula)
 require(tokens and ''.join(tokens)==formula and len(tokens)<=128,'unsupported composition')
 stack=[collections.defaultdict(Fraction)];i=0
 while i<len(tokens):
  t=tokens[i];i+=1
  if t=='(':
   require(len(stack)<8,'composition nesting bound');stack.append(collections.defaultdict(Fraction));continue
  if t==')':
   require(len(stack)>1 and stack[-1],'unbalanced composition')
   part=stack.pop()
   mul=Fraction(tokens[i]) if i<len(tokens) and NUM.fullmatch(tokens[i]) else Fraction(1)
   if i<len(tokens) and NUM.fullmatch(tokens[i]):i+=1
   require(mul>0,'nonpositive multiplier')
   for k,v in part.items():stack[-1][k]+=v*mul
   continue
  require(re.fullmatch(r'[A-Z][a-z]?',t) is not None,'unexpected formula token')
  mul=Fraction(tokens[i]) if i<len(tokens) and NUM.fullmatch(tokens[i]) else Fraction(1)
  if i<len(tokens) and NUM.fullmatch(tokens[i]):i+=1
  require(mul>0,'nonpositive element count');stack[-1][t]+=mul
 require(len(stack)==1 and stack[0],'unbalanced composition')
 counts=stack[0]
 scale=math.lcm(*(v.denominator for v in counts.values()))
 ints={k:int(v*scale) for k,v in counts.items()}
 gcd=math.gcd(*ints.values())
 return ';'.join(k+':'+str(v//gcd) for k,v in sorted(ints.items()))
require(group('Ba(AgS)2')==group('Ag2BaS2'),'parenthesis normalization')
require(group('Si2O4')==group('O2Si'),'reduced composition')

rec=[]
for row in rows:
 meta=row['meta']; n=row['n'];sg=meta['space_group'];mid=meta['material_id']
 require(type(mid) is str and re.fullmatch(r'mp-[0-9]+',mid),'material identity')
 require(type(sg) is int and 1<=sg<=230,'space group')
 require(type(n) in (int,decimal.Decimal) and decimal.Decimal(n).is_finite() and n>0,'target')
 g=group(meta['formula']);f=int(sha(g.encode()),16)%5
 rec.append({'id':mid,'group':g,'fold':f,'sg':sg,'y':decimal.Decimal(n)})
def validate_rows(rs):
 require(len({x['id'] for x in rs})==len(rs),'DUPLICATE_ID')
 belong={}
 for x in rs:
  if x['group'] in belong:require(belong[x['group']]==x['fold'],'GROUP_LEAKAGE')
  belong[x['group']]=x['fold']
 require(set(belong.values())==set(range(5)),'EMPTY_FOLD')
validate_rows(rec)
assignment=[{'id':x['id'],'group':x['group'],'fold':x['fold']} for x in rec]
assign_sha=sha(canon(assignment))
def median(values):
 require(bool(values),'empty median')
 vals=sorted(values); n=len(vals)
 return vals[n//2] if n%2 else (vals[n//2-1]+vals[n//2])/2
def fit(train,feature):
 require(feature in ('meta.space_group',None),'FORBIDDEN_FEATURE')
 base=median([r['y'] for r in train])
 groups=collections.defaultdict(list)
 if feature:
  for r in train:groups[r['sg']].append(r['y'])
 return base,{k:median(v) for k,v in groups.items() if len(v)>=5}
program=Program('def main(p,y):\n err=p-y\n if err<0:\n  return -err\n return err')
def err(pred,y):
 got=program.run('main',(Value(Fraction(pred),frozenset({'Synthetic','Reported'})),Value(Fraction(y),frozenset({'Reported'}))))
 val=got['value']
 require(got['proof_verified'] is False and got['production_authority']=='NONE' and got['measurement_verified'] is False,'authority')
 require(val['labels']==['Reported','Synthetic'] and val['data'] is not None,'labels')
 # Decimal absolute difference is reference, independent of Willay control/arith.
 want=abs(pred-y)
 require(Fraction(*val['data'])==Fraction(want),'absolute error oracle')
 return want,got['receipt_sha256']
total=[decimal.Decimal(0)]*3;folds=[];digest=hashlib.sha256();tested=set();pairs=0;negative=[]
for f in range(5):
 train=[r for r in rec if r['fold']!=f];test=[r for r in rec if r['fold']==f]
 require(not ({r['group'] for r in train}&{r['group'] for r in test}),'split overlap')
 base,model=fit(train,'meta.space_group')
 null,nullmap=fit(train,None);require(null==base and not nullmap,'null parity')
 ys=[r['y'] for r in train];random.Random(20261230+f).shuffle(ys)
 shuffled=[{**r,'y':y} for r,y in zip(train,ys)];sbase,smodel=fit(shuffled,'meta.space_group');require(sbase==base,'shuffled distribution')
 sums=[decimal.Decimal(0)]*3; fallback=0
 for r in test:
  require(r['id'] not in tested,'repeat test');tested.add(r['id'])
  pred=model.get(r['sg'],base); fallback+=int(r['sg'] not in model)
  for i,x in enumerate([base,pred,smodel.get(r['sg'],sbase)]):
   error,h=err(x,r['y']);sums[i]+=error;total[i]+=error;digest.update(canon([f,r['id'],i,h])+bytes([10]));pairs+=1
 folds.append({'fold':f,'train':len(train),'test':len(test),'candidate_fallback':fallback,'baseline_mae':str(sums[0]/len(test)),'candidate_mae':str(sums[1]/len(test)),'shuffle_mae':str(sums[2]/len(test))})
require(len(tested)==1056,'test coverage')
for name,fn in [('duplicate id',lambda:validate_rows(rec+[rec[0]])),('cross-fold group',lambda:validate_rows(rec+[{**rec[0],'id':'mp-999999999','fold':(rec[0]['fold']+1)%5}])),('target derived feature',lambda:fit(rec,'poly_electronic'))]:
 try:fn()
 except ValueError:negative.append(name)
 else:raise ValueError('control accepted '+name)
m=program.run('main',(unavailable('missing prediction'),Value(Fraction(2),frozenset({'Reported'}))))
require(m['value']['data'] is None and 'Unavailable' in m['value']['labels'],'missingness abstention');negative.append('missing prediction abstains')
out={'schema':'szl.materials.grouped-baseline-receipt/v1','protocol_sha256':sha(pr.read_bytes()),'dataset_sha256':sha(raw),'assignment_sha256':assign_sha,'rows':len(rec),'groups':len(set(r['group'] for r in rec)),'folds':folds,'coverage':len(tested),'willay_exact_error_comparisons':pairs,'comparison_digest':digest.hexdigest(),'global_mae':str(total[0]/len(rec)),'group_median_mae':str(total[1]/len(rec)),'shuffled_group_mae':str(total[2]/len(rec)),'paired_candidate_minus_baseline_mae':str((total[1]-total[0])/len(rec)),'negative_controls':negative,'physical_verified':False,'production_authority':'NONE','scope':'historical computed DFPT refractive indexes; internal composition-grouped split; not Matbench result; no deployed model or measurement claim'}
print(json.dumps(out,sort_keys=True,separators=(',',':')))
