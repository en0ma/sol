"""Preflight the actual historical packet and fresh primary prefix evidence.

A ready plan is not authority to capture. It must be reconstructed from the
pinned source manifests and independent audits before source RPC, and the
eventual primary terminal must cover the same immutable full candidate queue.
"""
from pathlib import Path
from arb.m5_economic_campaign import SAFE
from arb.m5_economic_continuation import initial_progress,canonical_digest
from arb.m5_primary_recovered_controls import prior_packets
from arb.m5_replacement_capture import terminal_packets
from arb.m5_replacement_topology import PINNED,safe
from arb.m5_replacement_refresh import require_refreshed,CURRENT_SHA,CURRENT_QUEUE_SHA
from arb.m5_retained_unpriced_recovery import load

POLICY="REPLACEMENT_PRE_CAPTURE_PACKET_AND_QUEUE_BINDING_V1"
TERMINAL_NAME="economic-queue-terminal-coverage.json"
HISTORICAL_DIGESTS={
    "original/"+TERMINAL_NAME:"2359e4be06407f360aeb2e119c81551b1259796922d5c1d24cc40f08c8e50813",
    "previous/"+TERMINAL_NAME:"757e20f96e0885a93d96590c4408b00483489a775037894fc147e3cbb11079a2",
    "signed/primary-recovered-audit.json":"00d44aa1c989ef454b5a9ed0f4dee58bc90d3390f18dff97edd185749996c7bf",
    "retry/retry-plan.json":PINNED["retry/retry-plan.json"],
    "prior/sdk-recovered-audit-2/audit.json":"535c755d2b8bea81b5d49885f2d1f087e4caa87bf1cde8a9a01f4c6fc80bd601",
    "prior/sdk-recovered-audit-4/audit.json":"f9fd9cc205a551e396167c4506992f49ddb2e930b551f1117c346f4b72f5f2cf",
    "prior/sparse-recovered-audit-1/audit.json":"8fde64dd7d0eb8803ab0505ab83aacf3d6c6507341f2615d5af87f9256aba10e",
    "prior/sparse-recovered-audit-3/audit.json":"ea1b3adf3ee0234063971d66cd9ef2f52e509e886652e3fd1458485e2ba3b934",
}
INITIAL_DIGESTS={
    "initial/report/economic-offline-report.json":"0d70da80da17e3ae94fabe3ace371d04f0dc66f956f77648dc9d1d25f11e764f",
    "initial/audit/economic-independent-audit.json":"2da1d6c57eba7537ef06167f300816b4e14a57a526aea2e0f9c9ad75ccc33a07",
}
INITIAL_COUNTS={"candidate_count":3305,"attempted_candidates":342,"source_captured":307,
    "source_capture_blocked":35,"pricing_attempted":307,"complete_model":233,"costed_model":213,
    "positive_model":3,"signed_attempted":3,"independently_accepted":3,
    "unattempted_candidates":2963,"unattempted_pricing_candidates":0,
    "unattempted_positive_candidates":0}


def pinned(root,expected):
    result={}
    for name,digest in expected.items():
        value,actual=load(Path(root)/name)
        if actual!=digest:
            raise ValueError("replacement packet preflight artifact digest differs: "+name)
        safe(value)
        result[name]=value
    return result


def add_disjoint(seen,packets,*,label):
    if (not isinstance(packets,(set,list)) or any(not isinstance(s,str) or not s for s in packets)
            or len(set(packets))!=len(packets) or seen.intersection(packets)):
        raise ValueError("replacement packet partition collision: "+label)
    return seen|set(packets)


def historical_partition(root):
    p=Path(root);data=pinned(p,HISTORICAL_DIGESTS)
    original=data["original/"+TERMINAL_NAME];previous=data["previous/"+TERMINAL_NAME]
    terminal_packets(original);terminal_packets(previous)
    recovered=[p/"prior"/name/"audit.json" for name in (
        "sdk-recovered-audit-2","sdk-recovered-audit-4","sparse-recovered-audit-1","sparse-recovered-audit-3")]
    seen=prior_packets(previous,p/"original"/TERMINAL_NAME,recovered)
    if len(seen)!=32:
        raise ValueError("historical independent packet population differs")
    signed=data["signed/primary-recovered-audit.json"]
    if (signed.get("control")!="LATEST_PRIMARY_RECOVERED_SIGNED_CONTROL_V1"
            or signed.get("native_recovery_gate") is not True
            or signed.get("attempted")!=2 or signed.get("independently_accepted")!=2
            or signed.get("unattempted_recovery_controls")!=0
            or signed.get("prior_distinct_packets")!=32
            or set(signed["accepted_ids"])!={"EC-00385","EC-00960"}
            or len(signed["new_packets"])!=4):
        raise ValueError("historical primary recovered controls differ")
    seen=add_disjoint(seen,signed["new_packets"],label="primary recovered")
    retry=data["retry/retry-plan.json"]
    # Retry references the same four sparse-recovery packets. Verify they
    # are the actual pinned subset, never add them as a new acceptance.
    sparse=set(data["prior/sparse-recovered-audit-1/audit.json"]["new_packets"])|set(
        data["prior/sparse-recovered-audit-3/audit.json"]["new_packets"])
    if set(retry["prior_recovery_packets"])!=sparse or len(retry["prior_recovery_packets"])!=4:
        raise ValueError("retained retry prior recovery subset differs")
    return seen


def initial_partition(root):
    p=Path(root);pinned(p,INITIAL_DIGESTS)
    source,raw=load(p/"current/economic-source-inventory.json")
    primary,ph=load(p/"current/three-hop-inventory.json")
    if raw!=CURRENT_SHA["economic-source-inventory.json"] or ph!=CURRENT_SHA["three-hop-inventory.json"]:
        raise ValueError("current primary queue binding differs")
    progress=initial_progress(p/"current/economic-source-inventory.json",
        p/"initial/report/economic-offline-report.json",p/"initial/audit/economic-independent-audit.json",
        primary["routes"])
    if (progress["parent_candidate_inventory_sha256"]!=CURRENT_QUEUE_SHA
            or any(progress.get(k)!=v for k,v in INITIAL_COUNTS.items())
            or len(progress["packet_signatures"])!=6):
        raise ValueError("current initial independently audited progress differs")
    return progress


def preflight(root):
    plan,_,_,_=require_refreshed(root)
    historical=historical_partition(root)
    initial=initial_partition(root)
    seen=add_disjoint(historical,initial["packet_signatures"],label="current primary initial")
    return {"policy":POLICY,"plan_sha256":canonical_digest(plan),
        "candidate_inventory_sha256":plan["candidate_inventory_sha256"],
        "historical_artifact_sha256":HISTORICAL_DIGESTS,"initial_artifact_sha256":INITIAL_DIGESTS,
        "historical_distinct_packets":len(historical),"initial_distinct_packets":len(initial["packet_signatures"]),
        "distinct_packets_rechecked":len(seen),"packet_partition_sha256":canonical_digest(sorted(seen)),
        "initial_progress_sha256":canonical_digest(initial),"initial_counts":INITIAL_COUNTS,
        "current_primary_terminal_verified":False,"fresh_source_capture_allowed":False,
        "original_queue_coverage_modified":False,"net_profit_verified":False,**SAFE}


def require_preflight(root):
    report=preflight(root)
    archived,_=load(Path(root)/"capture-preflight.json")
    if archived!=report:
        raise ValueError("replacement capture preflight reconstruction differs")
    return report


def bind_active_terminal(terminal,initial,historical):
    packets=terminal_packets(terminal)
    if (terminal.get("parent_source_inventory_sha256")!=CURRENT_SHA["economic-source-inventory.json"]
            or terminal.get("parent_candidate_inventory_sha256")!=CURRENT_QUEUE_SHA
            or terminal.get("candidate_count")!=INITIAL_COUNTS["candidate_count"]
            or any(type(terminal.get(k)) is not int or terminal[k]<initial[k]
                   for k in ("attempted_candidates","source_captured","source_capture_blocked",
                       "pricing_attempted","complete_model","costed_model","positive_model",
                       "signed_attempted","independently_accepted"))
            or terminal.get("source_captured")+terminal.get("source_capture_blocked")!=terminal["candidate_count"]
            or not set(initial["packet_signatures"])<=packets
            or terminal.get("distinct_audited_packets")!=len(packets)):
        raise ValueError("active primary terminal does not extend pinned initial evidence")
    return add_disjoint(historical,packets,label="completed current primary")


def authorize(root,terminal_path):
    p=Path(root);pre=require_preflight(p)
    terminal,digest=load(terminal_path)
    packets=authorized_packets(p,terminal,digest)
    return {"policy":POLICY,"preflight_sha256":canonical_digest(pre),
        "active_primary_terminal_sha256":digest,"prior_distinct_packets":len(packets),
        "prior_packet_partition_sha256":canonical_digest(sorted(packets)),
        "current_primary_terminal_verified":True,"fresh_source_capture_allowed":True,
        "net_profit_verified":False,**SAFE}


def load_prior(root):
    p=Path(root);terminal=p/"active"/TERMINAL_NAME
    gate=authorize(p,terminal)
    record,_=load(p/"capture-authorization.json")
    if record!=gate:
        raise ValueError("replacement capture authorization does not reproduce")
    value,digest=load(terminal)
    packets=authorized_packets(p,value,digest)
    return packets,{"capture_authorization_sha256":canonical_digest(gate),
        "active_primary_terminal_sha256":gate["active_primary_terminal_sha256"],
        "prior_packet_partition_sha256":gate["prior_packet_partition_sha256"]}

def authorized_packets(root,terminal,digest):
    """Pin successful retry artifact, excluding the earlier incomplete terminal."""
    if digest!="1aff369cba99e196bf5b9e4f12aa4aef83715c182bd77e5d771237dd499f2b26":
        raise ValueError("successful primary terminal digest differs")
    packets=bind_active_terminal(terminal,initial_partition(root),historical_partition(root))
    audit,raw=load(Path(root)/"current-recovery/current-native-audit.json")
    if (raw!="40f01ff533149739315744f021b9965ae26b6fdef5b2d3073b084552adbb4f71"
            or audit.get("signed_recovery_verified") is not True
            or audit.get("accepted_ids")!=["EC-00088"]
            or audit.get("attempted")!=1 or audit.get("independently_accepted")!=1
            or len(audit["new_packets"])!=2):
        raise ValueError("current signed recovery audit differs")
    safe(audit)
    return add_disjoint(packets,audit["new_packets"],label="current signed recovery")
