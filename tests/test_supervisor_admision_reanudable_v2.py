import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from supervisor_intravela_v2 import supervise

class ResumeSupervisorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"dataset"
        self.block=self.root/"block_0002"
        self.block.mkdir(parents=True)
        self.digest="a"*64
        self.commands=[]

    def runner(self,command,**kwargs):
        self.commands.append((command,kwargs))
        return SimpleNamespace(returncode=0)

    def test_resume_arguments_transmitted(self):
        with patch("supervisor_intravela_v2.classify",return_value="ACCEPTED"):
            result=supervise(self.block,30,attempts=1,total_timeout=60,
                             resume_index=2,resume_sha256=self.digest,
                             runner=self.runner)
        self.assertEqual(result["status"],"ACCEPTED")
        self.assertEqual(len(self.commands),1)
        cmd,opts=self.commands[0]
        for flag,value in (("--resume-root",str(self.root.resolve())),
                           ("--resume-index","2"),("--resume-sha256",self.digest)):
            self.assertEqual(cmd[cmd.index(flag)+1],value)
        self.assertLessEqual(opts["timeout"],60)
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertTrue(result["evaluation_sealed"])

    def test_legacy_command_unchanged(self):
        with patch("supervisor_intravela_v2.classify",return_value="ACCEPTED"):
            supervise(self.block,30,attempts=1,runner=self.runner)
        self.assertFalse(any(a.startswith("--resume-") for a in self.commands[0][0]))

    def test_invalid_resume_fails_before_launch(self):
        for index,digest,attempts,timeout in (
            (None,self.digest,1,60),(2,None,1,60),(True,self.digest,1,60),
            (-1,self.digest,1,60),(2,"bad",1,60),(2,"z"*64,1,60),
            (2,self.digest,2,60),(2,self.digest,1,None)):
            with self.subTest(index=index,digest=digest,attempts=attempts,timeout=timeout):
                with self.assertRaisesRegex(ValueError,"INVALID_RESUME_SUPERVISION"):
                    supervise(self.block,30,attempts=attempts,total_timeout=timeout,
                              resume_index=index,resume_sha256=digest,runner=self.runner)
        self.assertEqual(self.commands,[])
        self.assertEqual(list(self.block.iterdir()),[])

    def test_wrong_block_fails_before_launch(self):
        with self.assertRaisesRegex(ValueError,"INVALID_RESUME_BLOCK"):
            supervise(self.block,30,attempts=1,total_timeout=60,
                      resume_index=1,resume_sha256=self.digest,runner=self.runner)
        self.assertEqual(self.commands,[])

    def test_rejected_pilot_never_retries(self):
        with patch("supervisor_intravela_v2.classify",return_value="STOP_UNVERIFIED"):
            r=supervise(self.block,30,attempts=1,total_timeout=60,
                        resume_index=2,resume_sha256=self.digest,runner=self.runner)
        self.assertEqual(r["status"],"STOP_UNVERIFIED")
        self.assertEqual(len(self.commands),1)

if __name__=="__main__":
    unittest.main()
