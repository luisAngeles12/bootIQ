"""Research-only prefix replay of the existing confirmation engine."""
from copy import deepcopy
import math
from motor_protocolos import buscar_entrada_confirmada, evaluar_protocolo_live_sombra


def audit(velas, idx, senal):
    if type(idx) is not int or idx < 2 or idx + 4 >= len(velas):
        raise ValueError("INSUFFICIENT_WINDOW")
    if senal.get("cerebro_unico_decision") != "OPERAR_CON_PROTOCOLO":
        raise ValueError("NOT_AUTHORIZED_PROTOCOL")
    window = deepcopy(velas[:idx+5])
    times = [v["from"] for v in window]
    if any(type(t) is not int or t <= 0 or t % 60 for t in times) or any(b-a != 60 for a,b in zip(times,times[1:])):
        raise ValueError("DISCONTINUOUS_M1")
    for v in window:
        o,c,h,l = (v[k] for k in ("open","close","max","min"))
        if not all(math.isfinite(x) for x in (o,c,h,l)) or not 0 < l <= min(o,c) <= max(o,c) <= h:
            raise ValueError("INVALID_OHLC")
    if senal.get("vela_detectada") != times[idx]//60:
        raise ValueError("SIGNAL_TIME_MISMATCH")
    full, reason = buscar_entrada_confirmada(deepcopy(window),idx,deepcopy(senal))
    trace = []
    first = None
    violations = []
    for j in range(idx,idx+4):
        result = evaluar_protocolo_live_sombra(deepcopy(window[:j+1]),deepcopy(senal),60)
        state, entry = result["estado"],result["idx_entrada"]
        trace.append({"offset":j-idx,"state":state,"entry":entry})
        if state == "CONFIRMADA":
            if entry != j or j <= idx or first is not None:
                violations.append("INVALID_CURRENT_CONFIRMATION")
            if first is None:
                first = entry
        if state == "CONFIRMACION_PASADA" and (first is None or entry != first):
            violations.append("UNSEEN_PAST_CONFIRMATION")
        if first is not None and j > first and (state != "CONFIRMACION_PASADA" or entry != first):
            violations.append("CONFIRMATION_CHANGED")
    if first != full:
        violations.append("PREFIX_FULL_MISMATCH")
    if full is not None and not idx < full <= idx+3:
        violations.append("FULL_ENTRY_OUTSIDE_WINDOW")
    return {"research_only":True,"full_entry":full,"full_reason":reason,
            "first_prefix_entry":first,"trace":trace,"violations":violations}
