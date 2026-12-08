"""Development-only binary probability models, not trading rules."""
from dataclasses import dataclass
from math import isfinite
import numpy as np
from preprocesar_variables_prospectivas import eligible_training, fit, validate_features

MODELS = ("M5", "M6", "M7", "M8")
MODES = {"M6":"V1-BASE", "M7":"V1-FULL", "M8":"V1-REDUCED"}
L2 = 0.1
MAX_ITER = 1000
TOL = 1e-7


def sigmoid(x):
    return np.exp(-np.logaddexp(0.0,-x))


def objective(x,y,w):
    z=x@w
    return float(np.mean(np.logaddexp(0.0,z)-y*z)+L2/2*np.dot(w[1:],w[1:]))


def logistic(x,y):
    # Deterministic full-batch gradient descent with backtracking.
    w=np.zeros(x.shape[1],dtype=float)
    for iteration in range(MAX_ITER+1):
        z=x@w
        grad=x.T@(sigmoid(z)-y)/len(y)
        grad[1:]+=L2*w[1:]
        norm=float(np.linalg.norm(grad))
        if not isfinite(norm):
            raise ValueError("NONFINITE_GRADIENT")
        if norm<=TOL:
            return tuple(float(v) for v in w),iteration,norm
        if iteration==MAX_ITER:
            break
        old=objective(x,y,w)
        step=1.0
        for _ in range(60):
            proposal=w-step*grad
            if objective(x,y,proposal)<=old-1e-4*step*norm**2:
                w=proposal
                break
            step*=0.5
        else:
            raise ValueError("OPTIMIZER_LINE_SEARCH_FAILED")
    raise ValueError("OPTIMIZER_NOT_CONVERGED")


@dataclass(frozen=True)
class ProbabilityModel:
    name: str
    cutoff: int
    training_count: int
    prior_call: float
    preprocessor: object
    coefficients: tuple
    iterations: int
    gradient_norm: float

    def predict_call(self,features):
        validate_features(features)
        if self.preprocessor is None:
            return self.prior_call
        x=self.preprocessor.transform(features)
        z=float(np.dot(self.coefficients,(1.0,)+x))
        if not isfinite(z):
            raise ValueError("NONFINITE_LOGIT")
        return float(sigmoid(z))


def train(rows,*,cutoff,name):
    if name not in MODELS:
        raise ValueError("INVALID_MODEL")
    rows=tuple(rows)
    training=eligible_training(rows,cutoff)
    if len(training)<2:
        raise ValueError("INSUFFICIENT_TRAINING")
    for r in training:
        validate_features(r["features"])
    calls=sum(r["outcome"]=="CALL" for r in training)
    prior=(calls+1)/(len(training)+2)
    if name=="M5":
        return ProbabilityModel(name,cutoff,len(training),prior,None,(),0,0.0)
    if calls==0 or calls==len(training):
        raise ValueError("TRAINING_SINGLE_CLASS")
    prep=fit(training,cutoff=cutoff,mode=MODES[name])
    x=np.asarray([(1.0,)+prep.transform(r["features"]) for r in training],dtype=float)
    y=np.asarray([r["outcome"]=="CALL" for r in training],dtype=float)
    w,it,norm=logistic(x,y)
    return ProbabilityModel(name,cutoff,len(training),prior,prep,w,it,norm)
