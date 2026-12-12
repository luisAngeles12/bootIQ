"""Extended scheduler integration for offline tests only.
No broker import, connection, live CLI or automatic restart.
"""
from coordinador_c8_offline_v2 import C8OfflineCoordinator
from ciclo_reanudable_experimental_v2 import ResumableSyntheticCycle
from ciclo_reanudable_protegido_offline_v2 import GuardedSyntheticCycle

NS=10**9

class C8SyntheticExecutor(C8OfflineCoordinator):
    """Reuse existing guarded synthetic producer; never use a live supervisor."""
    def step(self,*,usage,synthetic_supervisor):
        if not callable(synthetic_supervisor):
            raise ValueError("SYNTHETIC_PRODUCER_REQUIRED")
        return ResumableSyntheticCycle.step(self,usage=usage,
                                            synthetic_supervisor=synthetic_supervisor)

    def _produce(self,path,budget,journal,producer):
        return GuardedSyntheticCycle._produce(self,path,budget,journal,producer)

def run_schedule(engine,*,wait,step,emit):
    """Clock and step injected by offline harness; stop on any exception.
    Emit only committed progress, not estimated captured records.
    """
    plan=engine.registry.plan
    while engine.target is not None:
        index=engine.target
        begin,end=plan.bounds(index)
        emit(dict(phase="WAITING",index=index,planned_blocks=plan.count,
                  recorded_blocks=len(engine.verifier.blocks)))
        wait((begin+2)*NS)
        stamp=engine.now()
        if plan.position(stamp)!=("WITHIN",index) or stamp>(begin+20)*NS:
            raise ValueError("SCHEDULE_ADMISSION_EXPIRED")
        while len(engine.verifier.blocks)<index:
            engine.record_elapsed_missed()
        emit(dict(phase="PROCESSING",index=index,planned_blocks=plan.count,
                  recorded_blocks=len(engine.verifier.blocks)))
        result=step()
        emit(dict(phase="COMMITTED",index=index,planned_blocks=plan.count,
                  recorded_blocks=len(engine.verifier.blocks),
                  summary=result["summary"]))
    wait(plan.end*NS)
    while len(engine.verifier.blocks)<plan.count:
        engine.record_elapsed_missed()
    emit(dict(phase="FINAL_AUDIT",planned_blocks=plan.count,
              recorded_blocks=len(engine.verifier.blocks)))
    return engine.finalize()
