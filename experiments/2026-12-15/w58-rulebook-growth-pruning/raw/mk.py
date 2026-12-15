import json, sys
def ev(w,k,r,c): return {"week":w,"kind":k,"rule":r,"caretaker":c}
def doc(evs, sunset="off", as_of=None, **kw):
    last = max(e["week"] for e in evs)
    p = {"caretakers":["C1","C2","C3"],"as_of_week": last+1 if as_of is None else as_of,"expiry_week": 60,"dead_weeks":2,"dead_threshold":"1/3","monotone_k":3,"sunset":sunset,"on_unmeasured":"HOLD","on_expiry":"HOLD"}
    p.update(kw); return {"schema":"w58-rulebook/1","events":evs,"params":p}
