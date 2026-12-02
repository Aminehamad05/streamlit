import argparse,io,json,zipfile
from copy import deepcopy
import demo_ro as demo
p=argparse.ArgumentParser()
p.add_argument('mode',choices=['demo','backend','reel'])
mode=p.parse_args().mode
from services_ro import services
b,solve=services(mode)
def near(a,v):assert abs(a-v)<=1e-6,(a,v)
d=b.load_json((demo.D/'exemple_commun.json').read_bytes())
csvs={f.name:f.read_bytes() for f in demo.D.glob('*.csv')}
assert demo.canonical(b.load_csv(csvs,1))==demo.canonical(d)==demo.canonical(demo.base)
orig=deepcopy(d)
bad=deepcopy(d)
bad['servers'].append(bad['servers'][0])
assert b.validate_data(bad)
if mode!='demo':
    u=b.apply_scenario(d,{'demand_multiplier':2})
    near(sum(i['cpu_demand'] for i in u['workloads']),92)
for n in (5,9,22):
    x=b.apply_scenario(d,{})
    next(i for i in x['workloads'] if (i['workload_id'],i['period_id'])==('W1','T3'))['cpu_demand']=n
    assert b.validate_data(x)==[] and d==orig
    snapshot=deepcopy(x)
    r=solve(x)
    s,h,a=[r[k] for k in ('selection','scheduling','allocation')]
    if n==22:
        assert s['status']=='infeasible' and h is None and a is None,r
    else:
        assert all(y and y['status']=='optimal' for y in (s,h,a)),r
        m,q,l=s['maintenance'],h['schedule'],a['allocations']
        assert [len(m),len(q),len(l)]==[12,12,24]
        def key(i):return i['server_id'],i['period_id']
        avail={key(i):i['available'] for i in m}
        assert len(avail)==len({key(i) for i in q})==12
        assert len({(key(i),i['workload_id']) for i in l})==24
        assert all(i['available']==1-i['in_maintenance'] for i in m)
        for i in q:
            assert i['active']<=avail[key(i)] and i['provisioned_cpu']<=8*i['active']+1e-6
            near(sum(j['allocated_cpu'] for j in l if key(j)==key(i)),i['provisioned_cpu'])
        for i in x['workloads']:
            near(sum(j['allocated_cpu'] for j in l if all(j[k]==i[k] for k in ('period_id','workload_id'))),i['cpu_demand'])
        near(sum(i['energy_kwh'] for i in q),h['total_energy_kwh'])
        near(sum(i['electricity_cost_dt'] for i in q),h['total_electricity_cost_dt'])
        if n==5:
            near(s['objective_value'],14)
            near(h['total_energy_kwh'],.746)
            near(h['total_electricity_cost_dt'],.2238)
            near(a['objective_value'],19)
    old=deepcopy(r)
    with zipfile.ZipFile(io.BytesIO(b.export_results(x,r))) as z:
        assert b.load_json(z.read('input.json'))==x
        assert json.loads(z.read('results.json'))==r
        tables={'maintenance.csv','schedule.csv','allocations.csv'}
        if n==22: assert not tables.intersection(z.namelist())
        else: assert tables.issubset(z.namelist())
    assert x==snapshot and d==orig and r==old
    print(mode,n,'OK')

