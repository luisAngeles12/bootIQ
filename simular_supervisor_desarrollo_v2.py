"""Pure simulation of supervisor policy; no I/O, network or executable runner."""
from politica_reintentos_desarrollo_v2 import next_decision
from limites_temporales_desarrollo_v2 import NS

def simulate(plan,index,start_ns,attempts):
    """Replay synthetic (duration_seconds, outcome) pairs on a virtual clock."""
    history=[]
    now=start_ns
    pending=iter(attempts)
    while True:
        decision=next_decision(plan,index,now,history)
        status=decision["status"]
        if status=="WAIT_OFFLINE_ONLY":
            now=decision["earliest_ns"]
            continue
        if status!="OFFLINE_BUDGET_ONLY":
            return dict(status=status,history=history,now_ns=now)
        try:
            duration,outcome=next(pending)
        except StopIteration:
            return dict(status="SIMULATION_INPUT_EXHAUSTED",history=history,now_ns=now)
        if type(duration) is not int or duration<0:
            raise ValueError("INVALID_SYNTHETIC_DURATION")
        if outcome not in ("ACCEPTED","RETRY_CONNECTION_LOST","STOP_UNVERIFIED"):
            raise ValueError("INVALID_SYNTHETIC_OUTCOME")
        end=now+duration*NS
        if end>=decision["deadline_ns"]:
            return dict(status="STOP_SIMULATED_DEADLINE",history=history,
                        now_ns=decision["deadline_ns"])
        if duration > decision["seconds"]:
            return dict(status="STOP_SIMULATED_RESERVE",history=history,
                        now_ns=now+decision["seconds"]*NS)
        history.append(dict(attempt=len(history)+1,started_ns=now,
                            ended_ns=end,outcome=outcome))
        now=end
