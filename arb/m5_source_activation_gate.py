"""Fail-closed scheduling gate for the next fresh contextual source workload."""
from dataclasses import dataclass
import time


@dataclass(frozen=True)
class RequiredRun:
    run_id: int
    head_sha: str
    may_wait: bool = False


PRIMARY = RequiredRun(49845862508, "97a6881c1481e2ec551d217104112fb3e136881c")
REPLACEMENT = RequiredRun(49967516033, "1e9f4768e881e29f03c77d5e094c4d61c6e77fd9")
SIZING = RequiredRun(50242640820, "4da6a20d99769a7aad0f9940f1a41195fac8f49e", may_wait=True)
ACTIVE = ("queued", "in_progress", "pending", "waiting", "requested")
SOURCE_NAMES = (
    "Primary Atomic Inventory", "Fresh Context Retry", "Fresh Source Validation",
    "Resume Economic Candidate Queue", "Replacement Fresh Context",
    "Capture Blocked Direction Alternatives", "Source Bridge Scout",
    "Fee Recapture", "Read Only Native Economic Shadow", "Refresh Epoch Integration",
)


def verify_required_run(record, required):
    if not isinstance(record, dict) or record.get("id") != required.run_id or record.get("head_sha") != required.head_sha:
        raise RuntimeError("prior campaign identity mismatch: " + str(required.run_id))
    status = record.get("status")
    if status == "completed":
        if record.get("conclusion") != "success":
            raise RuntimeError("prior campaign not accepted: " + str(required.run_id))
        return True
    if status not in ACTIVE or not required.may_wait or record.get("conclusion") is not None:
        raise RuntimeError("prior campaign not in an eligible waiting state: " + str(required.run_id))
    return False


def require_completed_campaigns(get, *, max_wait_seconds=1800, poll_seconds=30, monotonic=time.monotonic,
                                sleep=time.sleep, report=lambda _: None):
    """Only the pinned sizing run may be awaited; cancelled/failed runs never authorize capture."""
    if type(max_wait_seconds) is not int or not 0 <= max_wait_seconds <= 3600:
        raise ValueError("invalid prior campaign wait budget")
    if type(poll_seconds) is not int or not 1 <= poll_seconds <= 120:
        raise ValueError("invalid prior campaign poll interval")
    deadline = monotonic() + max_wait_seconds
    accepted = []
    for required in (PRIMARY, REPLACEMENT, SIZING):
        while True:
            record = get(f"runs/{required.run_id}")
            if verify_required_run(record, required):
                accepted.append(required.run_id)
                report(f"accepted prior run {required.run_id}")
                break
            remaining = deadline-monotonic()
            if remaining <= 0:
                raise RuntimeError("prior sizing acceptance wait exhausted")
            report(f"waiting for exact sizing run {required.run_id}: {record['status']}")
            sleep(min(poll_seconds, remaining))
    return tuple(accepted)


def require_no_source_overlap(get, current_run):
    if type(current_run) is not int or current_run <= 0:
        raise ValueError("invalid current source run identity")
    for status in ACTIVE:
        result = get(f"runs?status={status}&per_page=100")
        total = result.get("total_count")
        runs = result.get("workflow_runs")
        if (type(total) is not int or not 0 <= total <= 100 or not isinstance(runs,list)
                or len(runs)!=total):
            raise RuntimeError("cannot verify all active source workflows")
        for run in runs:
            if (not isinstance(run,dict) or type(run.get("id")) is not int
                    or not isinstance(run.get("name"),str)):
                raise RuntimeError("active workflow identity differs")
            if run["id"]!=current_run and any(name in run["name"] for name in SOURCE_NAMES):
                raise RuntimeError("another source workload active: "+str(run["id"]))

