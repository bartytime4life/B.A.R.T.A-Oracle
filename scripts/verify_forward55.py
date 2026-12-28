"""Optional independent public-only numerical replay with SciPy and NumPy."""
from datetime import date, timedelta
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import event_lab
import forecast55
import macro


def fit(x, y):
    def objective(b):
        z=x@b
        cost=np.logaddexp(0,z).sum()-y@z+b[1:]@b[1:]/2
        return cost, x.T@(expit(z)-y)+np.r_[0,b[1:]]
    result=minimize(objective,np.zeros(x.shape[1]),jac=True,method="BFGS",options={"gtol":1e-9})
    assert np.max(np.abs(result.jac)) < 1e-4
    return result.x


def check():
    data=forecast55.release()
    # Read the labeled first-vintage series independently of the row indexing in forecast55.
    series={(s,d):(at,v) for s,d,age,at,v,_ in macro.cpi_rows(macro.release())
            if age==1 and s in ("CPI-ALL-M","CPI-CORE-M")}
    inputs=[]
    for s,d in sorted(series):
        prev=(date.fromisoformat(d+"-01")-timedelta(days=1)).isoformat()[:7]
        if s!="CPI-ALL-M" or (s,prev) not in series:
            continue
        at,v=series[s,d]
        inputs.append((d,at,int(v>2),1,series[s,prev][1]/10,series["CPI-CORE-M",prev][1]/10))
    errors=[]
    for panel in data["cpi"]:
        for method,k in (("headline",2),("core",3)):
            losses=[]
            for row in panel["rows"]:
                x,y=zip(*[(r[3:3+k],r[2]) for r in inputs if r[1]<row["cutoff"]])
                target=next(r for r in inputs if r[0]==row["day"])
                assert target[2]==row["y"]
                b=fit(np.array(x),np.array(y))
                p=expit(np.array(target[3:3+k])@b)
                errors.append(abs(p-row[method]))
                losses.append((p-target[2])**2)
            assert abs(np.mean(losses)-panel["scores"][method]["brier"]) < 1e-7
    pairs=np.array([(forecasts[-1][1],reports[0][1]) for _,_,forecasts,reports in
                    event_lab.source("weather")["rows"] if forecasts and reports])
    assert pairs.shape==(724,2)
    b=fit(np.column_stack([np.ones(len(pairs)),(pairs[:,0]-60)/10]),(pairs[:,1]>60).astype(float))
    dates=[day for day,_,forecasts,reports in event_lab.source("weather")["rows"] if forecasts and reports]
    # Independently reconstruct all threshold families and the seasonal selection.
    for month in range(1,13):
        group=pairs[[int(day[5:7])==month for day in dates]]
        forecast=forecast55.predict(f"2027-{month:02d}-01",60)
        assert len(group)==forecast["parameters"]["monthN"]
        assert abs(60+np.average(pairs[:,1]-pairs[:,0])-forecast["corrected"])<1e-12
        for item in forecast["estimates"]:
            for key,subset in (("pooled",pairs),("month",group)):
                expected=(np.count_nonzero(subset[:,1]>item["threshold"])+1)/(len(subset)+2)
                assert abs(expected-item["probabilities"][key])<1e-12
    for high in range(-20,111):
        for e in forecast55.predict("2027-01-01",high)["estimates"]:
            t=e["threshold"]
            errors.append(abs(expit(b[0]+b[1]*(high-t)/10)-e["probabilities"]["logistic"]))
            rate=(1+np.count_nonzero(pairs[:,1]-pairs[:,0]+high>t))/(len(pairs)+2)
            assert abs(rate-e["probabilities"]["errors"])<1e-12
            blend=(rate+expit(b[0]+b[1]*(high-t)/10))/2
            assert abs(blend-e["probabilities"]["blend"])<1e-7
            assert abs(np.ptp(list(e["probabilities"].values()))-e["gap"])<1e-12
    print(len(errors),"probabilities verified. Maximum logistic deviation",float(max(errors)))
    assert max(errors)<1e-6


if __name__=="__main__":
    check()
