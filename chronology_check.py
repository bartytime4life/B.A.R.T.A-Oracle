"""Optional independent NumPy/SciPy and chronological regression checks on the local v12 file."""
from chronology import Path,closing,tr,roster,source,sha,require,json,argparse,release


def run(db):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import expit
    releases=release()
    reports=list(source(db))
    full=roster(reports)
    for year in range(2010,2015):
        cut=str(year)
        earlier=roster([r for r in reports if r["accepted"]<cut],cut)
        require(earlier==[r for r in full if r["accepted"]<cut],"prefix changed")
    rows=[json.loads(raw) for raw, in db.execute("select detail from forward_result where json_extract(detail,'$.reason')='first' order by id")]
    train,test=[[q for q in rows if q['train']==flag and q['cash'] is not None and q['y'] is not None]
                for flag in (True,False)]
    def arrays(qs):
        return np.array([[q['cash']/q['assets'],q['cfo']/q['assets']] for q in qs]),np.array([q['y'] for q in qs])
    x,y=arrays(train)
    z,t=arrays(test)
    def transform(a):
        return np.column_stack([np.ones(len(a)),np.clip((a-x.mean(0))/x.std(0),-5,5)])
    report=dict(prefixes=5,roster=sha(full),n=len(test),scores={})
    for label,cols in [('cash',[0,1]),('cfo',[0,2]),('both',[0,1,2])]:
        a=transform(x)[:,cols]
        def objective(w):
            u=a@w
            return np.logaddexp(0,u).sum()-y@u+.5*w[1:]@w[1:],a.T@(expit(u)-y)+np.r_[0.,w[1:]]
        fit=minimize(objective,np.zeros(len(cols)),jac=True,method='BFGS',options={'gtol':1e-9})
        pred=expit(transform(z)[:,cols]@fit.x)
        report['scores'][label]=float(((pred-t)**2).mean())
        if label=='both':
            err=float(max(abs(pred-np.array([r['p']['forward'] for r in test]))))
            require(err<1e-6,"independent replication")
            report['maxError']=err
    report['baseline']=float(((y.mean()-t)**2).mean())
    require(report['roster']==releases['roster'],"receipt")
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    with closing(tr.open_base(ap.parse_args().database)) as conn:
        print(json.dumps(run(conn),indent=2))
