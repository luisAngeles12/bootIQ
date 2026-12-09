"""End-to-end offline fault injection; actual writer, pilot and supervisor."""
import json
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from almacenar_intravela_v2 import verify
from recuperar_intravela_v2 import inspect
from recibir_intravela_v2 import ACTIVOS
from piloto_intravela_v2 import run
from supervisor_intravela_v2 import supervise,classify

T=1796800000000000000
RAW=json.dumps({"name":"timeSync","msg":T//1000000})

def fake(fault):
    ws=SimpleNamespace(on_message=lambda *args:None)
    client=SimpleNamespace(wss=ws,on_message=lambda raw:None)
    codes={a:i+1 for i,a in enumerate(ACTIVOS)}
    state={"connected":True,"mode":"PRACTICE"}
    def subscribe(code):
        ws.on_message(ws,RAW)
        if fault=="disconnect":
            state["connected"]=False
        elif fault=="mode":
            state["mode"]="REAL"
    api=SimpleNamespace(websocket_client=client,
        real_time_candles_maxdict_table=defaultdict(dict),subscribe_all_size=subscribe)
    return SimpleNamespace(api=api,size=[1,60],get_balance_mode=lambda:state["mode"],
        get_all_ACTIVES_OPCODE=lambda:codes,check_connect=lambda:state["connected"],
        get_balance=lambda:100.0)

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)

    def interrupted(self,root,fault):
        with patch("recibir_intravela_v2.time.time_ns",return_value=T):
            with self.assertRaises(RuntimeError):
                run(fake(fault),root,10,initial_balance=100.0,compression_level=6)
        audit=json.loads(next(root.glob("pilot_*_audit.json")).read_text())
        failure=json.loads(next(root.glob("pilot_*_failure.json")).read_text())
        return audit,failure

    def test_disconnect_persistence(self):
        a,f=self.interrupted(self.root,"disconnect")
        self.assertEqual(a["status"],"PILOT_FAILED")
        self.assertEqual(f["reason"],"SESSION_LOST")
        self.assertEqual(f["written"],1)
        self.assertFalse(f["consumer_alive"])
        self.assertEqual(classify(self.root,1),"RETRY_CONNECTION_LOST")
        r=inspect(self.root/a["session"])
        self.assertEqual(r["verified_records"],1)
        self.assertEqual(r["capture_state"],"INCOMPLETE")
        with self.assertRaises(ValueError):
            verify(self.root/a["session"])

    def test_mode_change_is_not_retryable(self):
        a,f=self.interrupted(self.root,"mode")
        self.assertEqual(f["reason"],"PRACTICE_MODE_LOST")
        self.assertEqual(classify(self.root,1),"STOP_UNVERIFIED")

    def test_supervisor_real_failure_reports(self):
        dirs=[]
        def runner(args,**kwargs):
            p=Path(args[args.index("--root")+1])
            dirs.append(p)
            self.interrupted(p,"disconnect" if len(dirs)==1 else "mode")
            return SimpleNamespace(returncode=1)
        delays=[]
        report=supervise(self.root,10,runner=runner,sleeper=delays.append)
        self.assertEqual(report["status"],"STOP_UNVERIFIED")
        self.assertEqual(delays,[5])
        self.assertEqual(len(dirs),2)
        sessions=[next(p.glob("pilot_*_audit.json")) for p in dirs]
        self.assertNotEqual(sessions[0].name,sessions[1].name)
        for p,a in zip(dirs,sessions):
            session=json.loads(a.read_text())["session"]
            self.assertEqual(inspect(p/session)["verified_records"],1)
