"""Independent post-study numerical checks. Optional NumPy and SciPy only."""
import argparse
from datetime import date
import json
from pathlib import Path
from contextlib import closing
import chronology as cr
from physical import require


def audit(db):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import expit
    cases=[(json.loads(v),y) for v,y in db.execute("""select f.detail,g.y from forward_result f
        join statement16_targets g on g.cik=json_extract(f.detail,'$.cik')
        where json_extract(f.detail,'$.reason')='first' order by f.id""")]
    rates={}
    for key,condition in [('below10',lambda x:x['cash'] is not None and 10*x['cash']<x['assets']),
                          ('other',lambda x:x['cash'] is not None and 10*x['cash']>=x['assets']),
                          ('unknown',lambda x:x['cash'] is None)]:
        group=[y for q,y in cases if not q['train'] and condition(q)]
        rates[key]=dict(unknown=group.count(None),n=len(group))
    def data(train):
        rows=[([q['cash']/q['assets'],q['cfo']/q["assets"],(date.fromisoformat(q["accepted"][:10])-date.fromisoformat(q["period"])).days],y) for q,y in cases
              if q['train']==train and y is not None and q['cash'] is not None]
        return map(np.array,zip(*rows))
    x,y=data(True)
    z,t=data(False)
    def scale(a):
        return np.column_stack([np.ones(len(a)),np.clip((a-x.mean(0))/x.std(0),-5,5)])
    scores={}
    for name,cols in [('cash',[0,1]),('cfo',[0,2]),('both',[0,1,2]),("timing",[0,1,2,3])]:
        a=scale(x)[:,cols]
        def objective(w):
            u=a@w
            return np.logaddexp(0,u).sum()-y@u+.5*w[1:]@w[1:],a.T@(expit(u)-y)+np.r_[0.,w[1:]]
        fit=minimize(objective,np.zeros(len(cols)),jac=True,method='BFGS',options={'gtol':1e-9})
        require(max(abs(fit.jac))<1e-5,"optimizer residual")
        scores[name]=float(((expit(scale(z)[:,cols]@fit.x)-t)**2).mean())
    expected=json.loads(db.execute("select detail from statement16_stats").fetchone()[0])["expanded"]["scores"]
    require(abs(expected["forward"]["brier"]-scores["both"])<1e-8,"score mismatch")
    require(abs(expected["timing"]["brier"]-scores["timing"])<1e-8,"lag mismatch")
    return dict(training=len(y),evaluation=len(t),missing=rates,postHoc=scores)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("database",type=Path)
    with closing(cr.tr.open_base(parser.parse_args().database)) as conn:
        print(json.dumps(audit(conn),indent=2))
