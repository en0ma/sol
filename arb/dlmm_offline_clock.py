"""Fail-closed offline Clock alignment for authenticated permissioned DLMM swaps.

Never alters source pool data, never broadcasts, and never uses wall-clock time.
Supports slot-activated permissioned and customizable permissionless LbPairs.
"""
import base64
from arb.meteora_dlmm import decode,PROGRAM
from arb.next_ten_fork_pool_probe import source_clock
from arb.pumpswap_local_simulation import local_rpc_only
from arb.rpc import call

def permissioned_dlmm_slot_requirement(fixture):
    if (not isinstance(fixture,dict) or
            fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL" or
            fixture.get("fixture_kind")!="AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE" or
            any(fixture.get(k)is not False for k in
                ("actionable","live_execution_approved","broadcast"))):
        raise ValueError("safe authenticated source fixture required")
    venues=fixture.get("route_venues")
    pools=fixture.get("route_pool_addresses")
    accounts=fixture.get("accounts")
    source_slot=fixture.get("state_accounts_observed_slot")
    if (not isinstance(venues,list) or not isinstance(pools,list)
            or len(venues)!=len(pools) or not isinstance(accounts,dict)
            or type(source_slot)is not int or source_slot<0):
        raise ValueError("source route identities and slot missing")
    restricted=[]
    for venue,pool in zip(venues,pools):
        if venue!="meteora_dlmm":
            continue
        record=accounts.get(pool)
        if not isinstance(record,dict) or record.get("owner")!=PROGRAM:
            raise ValueError("source DLMM owner missing or mismatched")
        raw=base64.b64decode(record["data"][0],validate=True)
        state=decode(raw)
        if state["pair_type"] not in (1,2):
            continue
        if state["status"]!=0 or state["activation_type"]!=0:
            raise ValueError("permissioned/customizable DLMM pool disabled or non-slot activation unsupported")
        if source_slot<state["activation_point"]:
            raise ValueError("source snapshot predates permissioned DLMM activation")
        restricted.append({"pool":pool,"activation_point":state["activation_point"]})
    return source_slot,restricted

def align_permissioned_dlmm_clock(rpc,fixture):
    """Read back real SVM Clock after forward-only travel; reject failed parity."""
    local_rpc_only(rpc)
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    target,pools=permissioned_dlmm_slot_requirement(fixture)
    if not pools:
        return {"status":"NO_PERMISSIONED_DLMM_CLOCK_ALIGNMENT_REQUIRED",
                "permissioned_pools":[]}
    before=source_clock(rpc)
    if before["slot"]<target:
        call(rpc,"surfnet_timeTravel",[{"absoluteSlot":target}])
    after=source_clock(rpc)
    if after["slot"]<target or after["slot"]<max(p["activation_point"] for p in pools):
        raise ValueError("permissioned DLMM offline Clock source-slot alignment failed")
    return {"status":"PERMISSIONED_DLMM_SOURCE_SLOT_ALIGNMENT_VERIFIED",
            "source_slot":target,"offline_before":before,"offline_after":after,
            "permissioned_pools":pools,
            "source_clock_timestamp_parity_claimed":False}


def contextual_dlmm_activation_requirements(fixture,pricing):
    """Recheck all DLMM activation modes at the retained authenticated Clock."""
    from arb.meteora_dlmm import authenticated_swap_activation
    from arb.source_snapshot_manifest import verify
    verify(fixture)
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    if (fixture.get("source")!="READ_ONLY_MAINNET_BACKED_SURFPOOL"
            or fixture.get("fixture_kind")!="AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE"
            or any(fixture.get(k) is not False for k in SAFE)
            or not isinstance(pricing,dict) or pricing.get("source_slot")!=fixture["state_accounts_observed_slot"]
            or any(pricing.get(k) is not False for k in SAFE)
            or pricing!=contextual_pricing_clock(fixture)):
        raise ValueError("DLMM activation contextual source identity differs")
    clock=pricing["clock"]
    venues=fixture["route_venues"];pools=fixture["route_pool_addresses"]
    if len(venues)!=len(pools):
        raise ValueError("DLMM activation route identity differs")
    observations=[]
    for venue,pool in zip(venues,pools):
        if venue!="meteora_dlmm":
            continue
        evidence=authenticated_swap_activation(fixture,pool,slot=clock["slot"],
            unix_timestamp=clock["unix_timestamp"])
        if evidence["swap_eligible"] is not True:
            raise ValueError("DLMM source Clock activation blocked: "+evidence["reason"])
        # A restricted slot-activated pool must also be past activation in the
        # original account context, not merely the one-slot-ahead model.
        if (evidence["pair_type"] in (1,2) and evidence["activation_type"]==0
                and evidence["activation_point"]>pricing["source_slot"]):
            raise ValueError("source snapshot predates permissioned DLMM activation")
        observations.append(evidence)
    return observations


CLOCK_REPLAY_POLICY="EXPLICIT_CONTEXTUAL_SLOT_AND_TIMESTAMP_OFFLINE_REPLAY_V1"
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}


def contextual_replay_target(fixture):
    from arb.source_snapshot_manifest import verify
    from arb.next_ten_fork_pool_probe import contextual_pricing_clock
    verify(fixture)
    pricing=contextual_pricing_clock(fixture)
    if pricing is None:
        raise ValueError("contextual replay requires retained usable source Clock")
    clock=pricing["clock"]
    if (type(clock.get("slot")) is not int or not 0<clock["slot"]<2**64
            or type(clock.get("unix_timestamp")) is not int
            or not 0<clock["unix_timestamp"]<=(2**64-1)//1000):
        raise ValueError("contextual replay Clock target invalid")
    contextual_dlmm_activation_requirements(fixture,pricing)
    return pricing


def align_contextual_replay_clock(rpc,fixture):
    """Explicit experiment on a paused, source-disconnected local simulator.

    Surfpool absoluteSlotAt accepts a slot and UNIX milliseconds. Never
    hydrate or alter the source Clock account. The selected local time
    scenario may move time backward, but not the slot. No historical bank
    or consensus-state claim follows from these matching readbacks.
    """
    import os
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("contextual Clock replay requires source-disconnected offline fork")
    pricing=contextual_replay_target(fixture)
    target=pricing["clock"]
    before=source_clock(rpc)
    if before["slot"]>target["slot"]:
        raise ValueError("contextual replay cannot rewind offline slot")
    request={"absoluteSlotAt":{"slot":target["slot"],
                              "timestamp":target["unix_timestamp"]*1000}}
    if before!=target:
        call(rpc,"surfnet_timeTravel",[request])
    after=source_clock(rpc)
    if after!=target:
        raise ValueError("contextual replay Clock readback differs")
    # Only new timestamp-restricted cases carry the new evidence field;
    # keep the older slot-only receipt schema stable.
    activation=contextual_dlmm_activation_requirements(fixture,pricing)
    timestamp=[r for r in activation if r["pair_type"] in (1,2) and r["activation_type"]==1]
    return {"policy":CLOCK_REPLAY_POLICY,"source_slot":fixture["state_accounts_observed_slot"],
        **({"timestamp_activation_evidence":timestamp} if timestamp else {}),
        "manifest_sha256":fixture["state_account_manifest_sha256"],
        "source_pricing_clock":pricing,"before":before,"after":after,
        "requested_time_travel":request if before!=target else None,
        "source_bank_reproduced":False,"consensus_state_attested":False,**SAFE}


def select_contextual_signing_clock(rpc,fixture,attempt,selector):
    """Choose once from the actual paused signing Clock, not a pre-hydration read.

    The N-leg runner owns the pause/resume lifetime. Selection must happen
    after account hydration and runtime account preparation. A retry may
    already be beyond the retained target: record that nonaligned scenario,
    never rewind or silently retry after an alignment failure.
    """
    import os
    local_rpc_only(rpc)
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")!="1" or os.environ.get("SURFPOOL_DATASOURCE_RPC_URL"):
        raise ValueError("contextual signing selection requires source-disconnected offline fork")
    if not isinstance(attempt,dict) or "clock_selection" in attempt or not callable(selector):
        raise ValueError("invalid or repeated contextual signing selection")
    before=source_clock(rpc)
    selection=selector(fixture,before)
    if (not isinstance(selection,dict) or selection.get("offline_before_selection")!=before
            or type(selection.get("use_contextual_replay")) is not bool
            or any(selection.get(k) is not False for k in SAFE)):
        raise ValueError("contextual signing selection not bound to actual Clock")
    attempt["clock_selection"]=selection
    if not selection["use_contextual_replay"]:
        attempt["offline_clock_alignment"]=align_permissioned_dlmm_clock(rpc,fixture)
    return selection["use_contextual_replay"]


def audit_contextual_replay_clock(fixture,receipt):
    """Verify original Clock provenance and actual signed readbacks, not RPC authenticity."""
    from arb.meteora_dlmm_signed_event_audit import stable_execution_clock
    claim=receipt.get("contextual_clock_replay")
    if not isinstance(claim,dict) or claim.get("policy")!=CLOCK_REPLAY_POLICY:
        raise ValueError("contextual replay Clock receipt missing")
    pricing=contextual_replay_target(fixture)
    target=pricing["clock"]
    before=claim.get("before")
    if (not isinstance(before,dict) or type(before.get("slot")) is not int
            or type(before.get("unix_timestamp")) is not int
            or not 0<=before["slot"]<=target["slot"] or before["unix_timestamp"]<0
            or claim.get("source_pricing_clock")!=pricing or claim.get("after")!=target
            or claim.get("source_slot")!=fixture["state_accounts_observed_slot"]
            or claim.get("manifest_sha256")!=fixture["state_account_manifest_sha256"]
            or any(claim.get(k) is not False for k in (*SAFE,"source_bank_reproduced",
                "consensus_state_attested"))):
        raise ValueError("contextual replay Clock identity differs")
    expected={"absoluteSlotAt":{"slot":target["slot"],"timestamp":target["unix_timestamp"]*1000}}
    if claim.get("requested_time_travel")!=(expected if before!=target else None):
        raise ValueError("contextual replay Clock request differs")
    activation=contextual_dlmm_activation_requirements(fixture,pricing)
    timestamp=[r for r in activation if r["pair_type"] in (1,2) and r["activation_type"]==1]
    if claim.get("timestamp_activation_evidence",[])!=timestamp:
        raise ValueError("contextual replay timestamp activation evidence differs")
    actual=stable_execution_clock(receipt["recorded_n_leg_audit_evidence"])
    if actual!=target:
        raise ValueError("signed contextual replay Clock was not stable at target")
    return {"status":"CONTEXTUAL_REPLAY_CLOCK_READBACK_RECHECKED",
        "source_slot":claim["source_slot"],"source_pricing_clock":pricing,
        "signed_execution_clock":actual,"source_bank_reproduced":False,
        "rpc_response_cryptographically_attested":False,
        "independent_svm_replay":False,**SAFE}
