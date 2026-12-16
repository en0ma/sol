"""One disposable source-disconnected SVM per positive economic candidate."""
from contextlib import contextmanager
from pathlib import Path
import os
import re
import socket
import subprocess
import time

POLICY="FRESH_OFFLINE_FORK_PER_POSITIVE_V1"
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}


class OfflineForkLifecycleError(RuntimeError):
    """An ambiguous shutdown is a hard CI error, never a candidate rejection."""


def require_offline_environment():
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("candidate fork requires explicit offline environment")


def port_open():
    with socket.socket() as connection:
        connection.settimeout(.25)
        return connection.connect_ex(("127.0.0.1",8899))==0


@contextmanager
def fresh_candidate_fork(rpc,candidate_id,logs_directory):
    """Own an exact named Docker container; never stop an unrelated process.

    The pinned/default image must already be installed by ci/install_surfpool.sh.
    No host workspace, source RPC credential or funded signer is mounted.
    """
    require_offline_environment()
    if rpc!="http://127.0.0.1:8899" or not isinstance(candidate_id,str) or not re.fullmatch(r"EC-[0-9]{5,}",candidate_id):
        raise ValueError("invalid isolated candidate fork identity")
    if port_open():
        raise RuntimeError("offline candidate RPC port already occupied")
    image=os.environ.get("SURFPOOL_DOCKER_IMAGE","surfpool/surfpool")
    if not (image=="surfpool/surfpool" or image.startswith(("surfpool/surfpool:","surfpool/surfpool@sha256:"))):
        raise ValueError("untrusted candidate Surfpool image")
    root=Path(logs_directory);root.mkdir(parents=True,exist_ok=True)
    name="m5-offline-"+str(os.getpid())+"-"+candidate_id.lower()
    cidfile=root/(candidate_id+".cid")
    if cidfile.exists():
        raise ValueError("candidate fork identity already used")
    from arb.rpc import call
    from arb.dlmm_offline_clock import source_clock
    with (root/(candidate_id+".log")).open("xb") as log:
        process=subprocess.Popen(["docker","run","--rm","--name",name,"--cidfile",str(cidfile),
            "--network","host","-e","SURFPOOL_PUBLIC_HOST=127.0.0.1",
            image,"start","--ci","--offline","--no-deploy"],
            stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            for _ in range(80):
                if process.poll() is not None:
                    raise RuntimeError("candidate offline simulator exited during startup")
                try:
                    if call(rpc,"getLatestBlockhash")["value"]["blockhash"]:
                        clock=source_clock(rpc)
                        break
                except (ValueError,RuntimeError,OSError,KeyError):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("candidate offline simulator unavailable")
            if not cidfile.is_file():
                raise RuntimeError("candidate offline container identity unavailable")
            cid=cidfile.read_text().strip()
            if not re.fullmatch(r"[0-9a-f]{64}",cid):
                raise ValueError("candidate offline container identity malformed")
            yield {"policy":POLICY,"candidate_id":candidate_id,"initial_clock":clock,
                "container_id":cid,"source_rpc_configured":False,
                "independent_svm_replay":False,**SAFE}
        finally:
            # Docker owns the server process. Killing only the docker client
            # can leave the server alive on the next candidate's port.
            subprocess.run(["docker","rm","-f",name],stdout=log,stderr=subprocess.STDOUT,
                timeout=30,check=False)
            try:process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill();process.wait(timeout=15)
            for _ in range(20):
                if not port_open():break
                time.sleep(.25)
            else:raise OfflineForkLifecycleError("candidate offline simulator did not release RPC port")


def audit_fork_attempt(attempt,fixture,seen):
    """Check recorded lifecycle and exact contextual Clock; not process attestation."""
    from arb.dlmm_offline_clock import contextual_replay_target
    claim=attempt.get("isolated_signing_fork")
    if claim is None:
        if attempt.get("status")!="SIGNED_PREPARATION_BLOCKED" or "clock_selection" in attempt:
            raise ValueError("isolated signing fork evidence absent")
        return
    if (not isinstance(claim,dict) or claim.get("policy")!=POLICY
            or claim.get("candidate_id")!=attempt["id"]
            or any(claim.get(k) is not False for k in (*SAFE,"source_rpc_configured","independent_svm_replay"))):
        raise ValueError("isolated signing fork identity differs")
    cid=claim.get("container_id");clock=claim.get("initial_clock")
    if (not isinstance(cid,str) or not re.fullmatch(r"[0-9a-f]{64}",cid) or cid in seen
            or not isinstance(clock,dict) or type(clock.get("slot")) is not int or clock["slot"]<0
            or type(clock.get("unix_timestamp")) is not int or clock["unix_timestamp"]<0):
        raise ValueError("isolated signing fork reused or malformed")
    seen.add(cid)
    target=contextual_replay_target(fixture)
    selection=attempt.get("clock_selection")
    if selection is not None:
        from arb.m5_economic_campaign import economic_clock_selection
        if (selection!=economic_clock_selection(fixture,selection.get("offline_before_selection"))
                or clock["slot"]>selection["offline_before_selection"]["slot"]):
            raise ValueError("isolated signing Clock selection differs")
    if attempt["status"]!="SIGNED_PREPARATION_BLOCKED" and (
            clock["slot"]>target["clock"]["slot"] or not isinstance(selection,dict)
            or selection.get("use_contextual_replay") is not True):
        raise ValueError("isolated signing requires contextual Clock replay")
