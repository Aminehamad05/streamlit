"""Fixtures de développement uniquement. Aucune optimisation."""
import json, csv, io, zipfile
from copy import deepcopy
from pathlib import Path
D = Path(__file__).parent / 'data'
def read(name):
    return json.loads((D/name).read_text(encoding='utf-8-sig'))
base = read('exemple_commun.json')
def canonical(x):
    y=deepcopy(x)
    for k, ids in [('servers',['server_id']),('workloads',['period_id','workload_id']),
                   ('allocation_preferences',['server_id','workload_id'])]:
        y[k].sort(key=lambda r: tuple(r[i] for i in ids))
    return y
def variant(n):
    v=deepcopy(base)
    next(r for r in v['workloads'] if (r['workload_id'],r['period_id'])==('W1','T3'))['cpu_demand']=n
    return v
def validate_data(data):
    try:
        if canonical(data) in [canonical(variant(n)) for n in (5,9,22)]: return []
    except (KeyError,TypeError,AttributeError): pass
    return ['Démo limitée au cas commun avec W1/T3 = 5, 9 ou 22.']
def checked(x):
    if validate_data(x): raise ValueError(validate_data(x)[0])
    return x
def load_json(source):
    return checked(json.loads(source))
def load_csv(files, period_duration_hours):
    x={'period_duration_hours':period_duration_hours}
    for k in base:
        if k=='period_duration_hours':continue
        s=files[k+'.csv']
        if isinstance(s,bytes): s=s.decode('utf-8-sig')
        x[k]=[{i:v if i.endswith('_id') else json.loads(v) for i,v in r.items()}
              for r in csv.DictReader(io.StringIO(s.lstrip('\ufeff')))]
    return checked(x)
def apply_scenario(data,changes):
    if changes: raise ValueError('Démo limitée à la copie puis édition de W1/T3.')
    return checked(deepcopy(data))
def run_pipeline(data):
    label='Simulation sans solveur'
    def stop(status,msg):
        return dict(selection=dict(status=status,message=label+' / '+msg),scheduling=None,allocation=None)
    if validate_data(data):return stop('error',validate_data(data)[0])
    if canonical(data)==canonical(variant(22)):return stop('infeasible','25 cœurs demandés pour 24 en T3')
    extra=canonical(data)==canonical(variant(9))
    s=read('selection_reference.json')
    h=read('scheduling_reference.json')
    s['message']=h['message']=label
    if extra:
        s['objective_value']=18
        row=next(r for r in h['schedule'] if (r['server_id'],r['period_id'])==('S3','T3'))
        row.update(active=1,provisioned_cpu=4,power_w=138,energy_kwh=.138,electricity_cost_dt=.0414)
        h.update(total_energy_kwh=.884,total_electricity_cost_dt=.2652)
    pairs=[([8,0,4],[0,8,0]),([7,0,0],[1,4,0]),([0,5,4*extra],[0,3,0]),([0,4,0],[0,2,0])]
    rows=[dict(server_id=f'S{i}',workload_id=f'W{j}',period_id=f'T{t}',allocated_cpu=v)
          for t,p in enumerate(pairs,1) for j,a in enumerate(p,1) for i,v in enumerate(a,1)]
    return dict(selection=s,scheduling=h,allocation=dict(status='optimal',message=label,
                objective_value=19+8*extra,allocations=rows))
def export_results(data,results):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        z.writestr('SIMULATION.txt','Simulation sans solveur. Partiel si une étape est absente.')
        for k,v in [('input',data),('results',results)]:z.writestr(k+'.json',json.dumps(v))
        for k,t in zip(('selection','scheduling','allocation'),('maintenance','schedule','allocations')):
            rows=(results[k] or {}).get(t)
            if rows:
                f=io.StringIO()
                w=csv.DictWriter(f,fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
                z.writestr(t+'.csv',f.getvalue())
    return b.getvalue()
