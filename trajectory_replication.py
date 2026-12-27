"""Optional SciPy replication from a read-only version 10 database."""
import sqlite3
from contextlib import closing
from pathlib import Path
import json
import sys


def replicate(path):
    import numpy as np
    from scipy.special import expit
    from scipy.optimize import minimize
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        s=[json.loads(row[0]) for row in db.execute("select detail from trajectory_sample order by cik")]
    train,test=[[r for r in s if r['train']==part and None not in r['values'] and r['y'] is not None] for part in (True,False)]
    X,Z=[np.array([r['values'] for r in rows]) for rows in (train,test)]
    y=np.array([r['y'] for r in train])
    X,Z=[np.column_stack([np.ones(len(a)),np.clip((a-X.mean(0))/X.std(0),-5,5)]) for a in (X,Z)]
    for name,n in zip(['levels','velocity','acceleration','combined'],[4,6,8,10]):
        A=X[:,:n]
        def objective(w):
            u=A@w
            return np.logaddexp(0,u).sum()-y@u+.5*w[1:]@w[1:],A.T@(expit(u)-y)+np.r_[0.,w[1:]]
        b=minimize(objective,np.zeros(n),jac=True,method='BFGS',options={'gtol':1e-10})
        err=np.max(np.abs(expit(Z[:,:n]@b.x)-np.array([r['p'][name] for r in test])))
        print(name,err)
        if not err<1e-6:
            raise ValueError("forecast difference")


if __name__=="__main__":
    replicate(Path(sys.argv[1]))
