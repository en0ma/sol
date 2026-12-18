import unittest
from arb.m5_source_activation_gate import (
    PRIMARY, REPLACEMENT, SIZING, require_completed_campaigns,
    require_no_source_overlap, verify_required_run,
)

def record(run, status="completed", conclusion="success"):
    return dict(id=run.run_id,head_sha=run.head_sha,status=status,conclusion=conclusion)

class ActivationTests(unittest.TestCase):
    def test_wait_exact_sizing_only(self):
        clock=[0]
        calls=[]
        def get(path):
            calls.append(path)
            if path==f"runs/{SIZING.run_id}":
                return record(SIZING,"in_progress",None) if clock[0]<2 else record(SIZING)
            run=PRIMARY if path==f"runs/{PRIMARY.run_id}" else REPLACEMENT
            return record(run)
        self.assertEqual(require_completed_campaigns(get,max_wait_seconds=5,poll_seconds=1,
                        monotonic=lambda:clock[0],sleep=lambda n:clock.__setitem__(0,clock[0]+n)),
                        (PRIMARY.run_id,REPLACEMENT.run_id,SIZING.run_id))
        self.assertEqual(calls.count(f"runs/{SIZING.run_id}"),3)

    def test_failed_or_wrong_sha_never_authorized(self):
        for obj in (record(SIZING,"completed","failure"),record(SIZING,"completed","cancelled"),
                    {**record(SIZING),"head_sha":"wrong"},record(PRIMARY,"in_progress",None)):
            with self.assertRaises(RuntimeError):
                verify_required_run(obj,PRIMARY if obj["id"]==PRIMARY.run_id else SIZING)

    def test_wait_exhaustion_fails(self):
        def get(path):
            return next(record(r,"in_progress",None) if r==SIZING else record(r)
                        for r in (PRIMARY,REPLACEMENT,SIZING) if path==f"runs/{r.run_id}")
        with self.assertRaisesRegex(RuntimeError,"wait exhausted"):
            require_completed_campaigns(get,max_wait_seconds=0,monotonic=lambda:0)

    def test_source_overlap_fails_and_own_run_allowed(self):
        own={"id":7,"name":"M5 Capture Blocked Direction Alternatives"}
        other={"id":8,"name":"M5 Maximum Unique Start Mint Source Bridge Scout"}
        require_no_source_overlap(lambda _:dict(total_count=1,workflow_runs=[own]),7)
        with self.assertRaises(RuntimeError):
            require_no_source_overlap(lambda _:dict(total_count=2,workflow_runs=[own,other]),7)

    def test_incomplete_scan_fails(self):
        with self.assertRaises(RuntimeError):
            require_no_source_overlap(lambda _:dict(total_count=2,workflow_runs=[]),7)
