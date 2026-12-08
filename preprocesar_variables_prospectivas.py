"""Development-only preprocessing; no model fitting or production access."""
from dataclasses import dataclass
from math import isfinite
from statistics import fmean, pstdev
from variables_prospectivas import ALL_FEATURE_NAMES, BASE_NAMES

MODES = ("V1-FULL", "V1-BASE", "V1-REDUCED")
CORRELATION_LIMIT = .95


def eligible_training(rows, cutoff):
    if type(cutoff) is not int or cutoff % 60:
        raise ValueError("INVALID_TRAINING_CUTOFF")
    selected = []
    seen = set()
    for r in rows:
        t, m = r["signal_ts"], r["maturity_ts"]
        if type(t) is not int or type(m) is not int or t % 60 or m != t+60:
            raise ValueError("INVALID_TRAINING_TIME")
        if m >= cutoff:
            continue
        key = (r["asset"], t)
        if key in seen:
            raise ValueError("DUPLICATE_TRAINING_ROW")
        seen.add(key)
        outcome = r["outcome"]
        if outcome not in ("CALL", "PUT", "FLAT", "MISSING"):
            raise ValueError("INVALID_TRAINING_LABEL")
        if outcome in ("CALL", "PUT"):
            selected.append(r)
    return tuple(sorted(selected, key=lambda r:(r["signal_ts"],r["asset"])))


def validate_features(f):
    if set(f) != set(ALL_FEATURE_NAMES) or not all(isfinite(v) for v in f.values()):
        raise ValueError("INVALID_FEATURE_ROW")


@dataclass(frozen=True)
class Preprocessor:
    mode: str
    cutoff: int
    training_count: int
    names: tuple
    means: tuple
    scales: tuple
    constants: tuple
    redundant: tuple

    def transform(self, features):
        validate_features(features)
        values = tuple((features[k]-m)/s for k,m,s in zip(self.names,self.means,self.scales))
        if not all(isfinite(v) for v in values):
            raise ValueError("NONFINITE_TRANSFORM")
        return values


def fit(rows, *, cutoff, mode):
    if mode not in MODES:
        raise ValueError("INVALID_FEATURE_MODE")
    train = eligible_training(rows,cutoff)
    if len(train)<2:
        raise ValueError("INSUFFICIENT_TRAINING")
    for r in train:
        validate_features(r["features"])
    names = BASE_NAMES if mode=="V1-BASE" else ALL_FEATURE_NAMES
    kept,means,scales,constants,redundant = [],[],[],[],[]
    normalized = {}
    for k in names:
        values = [r["features"][k] for r in train]
        if min(values)==max(values):
            constants.append(k)
            continue
        mean,sd = fmean(values),pstdev(values)
        if not isfinite(mean) or not isfinite(sd) or sd<=0:
            raise ValueError("INVALID_TRAINING_SCALE")
        z = [(v-mean)/sd for v in values]
        match = None
        if mode=="V1-REDUCED":
            for previous in kept:
                corr=max(-1.0,min(1.0,fmean(a*b for a,b in zip(z,normalized[previous]))))
                if abs(corr)>=CORRELATION_LIMIT:
                    match=(k,previous,corr)
                    break
        if match is not None:
            redundant.append(match)
            continue
        kept.append(k)
        means.append(mean)
        scales.append(sd)
        normalized[k]=z
    # Empty schema is valid: downstream can compare an intercept-only model.
    return Preprocessor(mode,cutoff,len(train),tuple(kept),tuple(means),tuple(scales),
                        tuple(constants),tuple(redundant))
