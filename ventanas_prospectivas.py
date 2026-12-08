"""Chronological development folds, with no independent evaluation access."""
from dataclasses import dataclass
from preprocesar_variables_prospectivas import eligible_training, validate_features

DAY = 86400

@dataclass(frozen=True)
class Fold:
    start: int
    end: int
    training: tuple
    prediction: tuple


def folds(rows, *, start, end):
    if type(start) is not int or type(end) is not int or start % 60 or end % 60 or start >= end:
        raise ValueError("INVALID_WINDOW")
    seen = set()
    ordered = []
    for r in rows:
        t,m,a = r["signal_ts"],r["maturity_ts"],r["asset"]
        if type(t) is not int or type(m) is not int or t%60 or m!=t+60 or not start<=t or m>=end:
            raise ValueError("INVALID_ROW_TIME")
        if not isinstance(a,str) or not a or (a,t) in seen:
            raise ValueError("INVALID_ROW_ID")
        seen.add((a,t))
        if r["outcome"] not in ("CALL","PUT","FLAT","MISSING"):
            raise ValueError("INVALID_LABEL")
        validate_features(r["features"])
        ordered.append(r)
    ordered.sort(key=lambda r:(r["signal_ts"],r["asset"]))
    result=[]
    first=(start//DAY+1)*DAY
    for cutoff in range(first,end,DAY):
        stop=min(cutoff+DAY,end)
        train=eligible_training(ordered,cutoff)
        # Prediction views deliberately omit outcome and maturity fields.
        prediction=tuple(dict(asset=r["asset"],signal_ts=r["signal_ts"],
                              features=dict(r["features"]))
                         for r in ordered if cutoff<=r["signal_ts"]<stop)
        result.append(Fold(cutoff,stop,train,prediction))
    expected={(r["asset"],r["signal_ts"]) for r in ordered if r["signal_ts"]>=first}
    actual=[(r["asset"],r["signal_ts"]) for f in result for r in f.prediction]
    if len(actual)!=len(set(actual)) or set(actual)!=expected:
        raise ValueError("FOLD_COVERAGE_MISMATCH")
    return tuple(result)
