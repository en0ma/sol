"""One source-fork scoped, direction-specific preliminary account-selection cache.

Preflight is not the contextual fixture: no final state-account or ProgramData
bytes are reused. Every capture still performs the existing full verifier.
Cache values are isolated copies; a contextual drift retry bypasses reuse.
"""
from copy import deepcopy
from threading import Lock
import hashlib
import json

POLICY="SHARED_DIRECTION_SINGLE_FLIGHT_PREFLIGHT_V1"
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}


def direction_key(key):
    if (not isinstance(key,tuple) or len(key) not in (4,5)
            or any(not isinstance(x,str) or not x for x in key) or key[2]==key[3]):
        raise ValueError("invalid shared preflight direction")
    return key


def observation_digest(key,value):
    raw=json.dumps([list(key),value],sort_keys=True,separators=(",",":"),
        ensure_ascii=True).encode()
    return hashlib.sha256(raw).hexdigest()


class SharedDirectionalPreflight:
    """A cache lives only within one prepare() call and one source fork."""
    def __init__(self):
        self._guard=Lock()
        self._locks={}
        self._entries={}

    def _lock(self,key):
        with self._guard:
            return self._locks.setdefault(key,Lock())

    def contains(self,key):
        key=direction_key(key)
        with self._lock(key):
            return key in self._entries

    def load(self,key,loader,*,force=False):
        key=direction_key(key)
        if not callable(loader) or type(force) is not bool:
            raise ValueError("invalid shared preflight loader")
        # Different pool directions can proceed independently. Same-key
        # readers never duplicate a concurrent successful preflight.
        with self._lock(key):
            cached=self._entries.get(key)
            if cached is not None and not force:
                value,token,digest=cached
                return deepcopy(value),token,digest,"REUSED_PRELIMINARY_SELECTION"
            if force:
                self._entries.pop(key,None)
            value=loader()
            if (not isinstance(value,tuple) or len(value)!=3
                    or not isinstance(value[0],dict) or value[0].get("authenticated") is not True
                    or type(value[0].get("slot")) is not int or value[0]["slot"]<0
                    or set(value[0].get("mints",[]))!={key[2],key[3]}
                    or not isinstance(value[1],(tuple,list)) or not {key[1],key[2],key[3]}<=set(value[1])
                    or not isinstance(value[2],dict)):
                raise ValueError("invalid authenticated preliminary selection")
            # Object token distinguishes two fresh observations even when
            # the source fork returned identical state and digest.
            token=object()
            snapshot=deepcopy(value)
            digest=observation_digest(key,snapshot)
            self._entries[key]=(snapshot,token,digest)
            return deepcopy(snapshot),token,digest,"FRESH_PRELIMINARY_SELECTION"

    def invalidate(self,key,token):
        key=direction_key(key)
        with self._lock(key):
            current=self._entries.get(key)
            if current is None or current[1] is not token:
                return False
            del self._entries[key]
            return True

    def session(self):
        return DirectionalPreflightSession(self)


class DirectionalPreflightSession(dict):
    """Per-route acquisition log; dict subclass preserves legacy cache API."""
    def __init__(self,shared):
        super().__init__()
        self.shared=shared
        self._tickets={}
        self.events=[]
        self.force_fresh=False
        self.refresh_count=0
        self.invalidated_count=0

    def available(self,key):
        return self.shared.contains(key)

    def acquire(self,key,loader):
        key=direction_key(key)
        # Within one attempt, route and fee path may request the same leg.
        # Return an isolated copy even for a repeated request.
        if key in self._tickets:
            value,token,digest=self._tickets[key]
            outcome="REUSED_WITHIN_ATTEMPT"
        else:
            try:
                value,token,digest,outcome=self.shared.load(key,loader,force=self.force_fresh)
            except (ValueError,RuntimeError,KeyError,TypeError,OSError) as exc:
                self.events.append({"direction":list(key),"attempt":self.refresh_count,
                    "outcome":"PRELIMINARY_LOAD_BLOCKED","error_class":type(exc).__name__})
                raise
            self._tickets[key]=(deepcopy(value),token,digest)
        self.events.append({"direction":list(key),"attempt":self.refresh_count,"outcome":outcome,
            "preliminary_source_slot":value[0]["slot"],"observation_sha256":digest})
        return deepcopy(value)

    def discard_used(self):
        removed=0
        for key,(_,token,_) in self._tickets.items():
            removed+=int(self.shared.invalidate(key,token))
        self._tickets.clear()
        self.invalidated_count+=removed
        return removed

    def retry_fresh(self):
        if self.refresh_count:
            raise ValueError("shared preflight refresh budget exceeded")
        removed=self.discard_used()
        self.refresh_count=1
        self.force_fresh=True
        return removed

    def had_reuse(self):
        return any(e["outcome"]=="REUSED_PRELIMINARY_SELECTION" for e in self.events)

    def evidence(self):
        from collections import Counter
        counts=Counter(e["outcome"] for e in self.events)
        return {"policy":POLICY,"events":deepcopy(self.events),"lookups":len(self.events),
            "fresh_loads":counts["FRESH_PRELIMINARY_SELECTION"],
            "shared_reuses":counts["REUSED_PRELIMINARY_SELECTION"],
            "within_attempt_reuses":counts["REUSED_WITHIN_ATTEMPT"],
            "blocked_loads":counts["PRELIMINARY_LOAD_BLOCKED"],
            "refresh_count":self.refresh_count,"invalidated_count":self.invalidated_count,
            "final_context_bytes_reused":False,"program_bytes_reused":False,
            "rpc_savings_independently_attested":False,**SAFE}


def campaign_direction_key(leg):
    key=tuple(leg[k] for k in ("venue","pool","input","output"))
    mode={"orca":"canonical_orca_tick_arrays","meteora_dlmm":"initialized_bitmap_path"}.get(key[0])
    return direction_key((*key,mode) if mode else key)


def audit_shared_preflight_rows(rows):
    """Reconcile journal events, not actual upstream RPC consumption."""
    from collections import Counter
    counts=Counter();fresh=set();reused=set();directions=set()
    for row in rows:
        evidence=row.get("shared_direction_preflight_evidence")
        if (not isinstance(evidence,dict) or evidence.get("policy")!=POLICY
                or any(evidence.get(k) is not False for k in (*SAFE,"final_context_bytes_reused",
                    "program_bytes_reused","rpc_savings_independently_attested"))
                or not isinstance(evidence.get("events"),list)
                or type(evidence.get("refresh_count")) is not int
                or evidence["refresh_count"] not in (0,1)
                or type(evidence.get("invalidated_count")) is not int
                or evidence["invalidated_count"]<0):
            raise ValueError("shared preflight journal evidence differs")
        allowed={campaign_direction_key(l) for l in row["legs"]}
        plan=row.get("fee_conversion_path_candidates",{})
        for path in plan.get("paths",[]):
            allowed.update(campaign_direction_key(l) for l in path["legs"])
        local=Counter();seen={};last_attempt=0
        for event in evidence["events"]:
            key=direction_key(tuple(event["direction"]));attempt=event.get("attempt")
            outcome=event.get("outcome")
            if (key not in allowed or type(attempt) is not int or not last_attempt<=attempt<=evidence["refresh_count"]
                    or outcome not in ("FRESH_PRELIMINARY_SELECTION","REUSED_PRELIMINARY_SELECTION",
                        "REUSED_WITHIN_ATTEMPT","PRELIMINARY_LOAD_BLOCKED")):
                raise ValueError("shared preflight journal direction or attempt differs")
            last_attempt=attempt;local[outcome]+=1;directions.add(key)
            if outcome=="PRELIMINARY_LOAD_BLOCKED":
                if not isinstance(event.get("error_class"),str) or any(k in event for k in (
                        "preliminary_source_slot","observation_sha256")) or (attempt,key) in seen:
                    raise ValueError("shared preflight failed load evidence differs")
                continue
            slot=event.get("preliminary_source_slot");digest=event.get("observation_sha256")
            if (type(slot) is not int or slot<0 or not isinstance(digest,str) or len(digest)!=64
                    or any(c not in "0123456789abcdef" for c in digest)):
                raise ValueError("shared preflight observation identity differs")
            token=(key,slot,digest)
            previous=seen.get((attempt,key))
            if outcome=="REUSED_WITHIN_ATTEMPT":
                if previous!=token:
                    raise ValueError("shared preflight repeated attempt lacks matching observation")
            else:
                if previous is not None or (attempt and outcome!="FRESH_PRELIMINARY_SELECTION"):
                    raise ValueError("shared preflight fresh refresh or duplicate acquisition differs")
                seen[(attempt,key)]=token
                (fresh if outcome=="FRESH_PRELIMINARY_SELECTION" else reused).add(token)
        expected={"lookups":sum(local.values()),"fresh_loads":local["FRESH_PRELIMINARY_SELECTION"],
            "shared_reuses":local["REUSED_PRELIMINARY_SELECTION"],
            "within_attempt_reuses":local["REUSED_WITHIN_ATTEMPT"],
            "blocked_loads":local["PRELIMINARY_LOAD_BLOCKED"]}
        if any(type(evidence.get(k)) is not int or evidence[k]!=v for k,v in expected.items()):
            raise ValueError("shared preflight lookup totals differ")
        if evidence["invalidated_count"]>expected["fresh_loads"]+expected["shared_reuses"]:
            raise ValueError("shared preflight invalidation count differs")
        for k,v in expected.items():counts[k]+=v
        counts["refresh_count"]+=evidence["refresh_count"]
        counts["invalidated_count"]+=evidence["invalidated_count"]
    if not reused<=fresh:
        raise ValueError("shared preflight reused observation lacks fresh origin")
    return {"policy":POLICY,"attempted_routes":len(rows),"distinct_directions":len(directions),
        **{k:counts[k] for k in ("lookups","fresh_loads","shared_reuses","within_attempt_reuses",
            "blocked_loads","refresh_count","invalidated_count")},
        "fresh_final_context_required":True,"final_context_bytes_reused":False,
        "program_bytes_reused":False,"rpc_savings_independently_attested":False,**SAFE}


def audit_fixture_preflight_binding(row,fixture):
    evidence=row["shared_direction_preflight_evidence"]
    attempt=evidence["refresh_count"]
    selections={tuple(e["direction"]):e["preliminary_source_slot"] for e in evidence["events"]
        if e["attempt"]==attempt and e["outcome"]!="PRELIMINARY_LOAD_BLOCKED"}
    refresh=row.get("source_context_refresh",{})
    if refresh.get("fresh_capture_succeeded") is not bool(attempt):
        raise ValueError("shared preflight fixture refresh differs")
    legs=row["legs"];proofs=fixture["leg_evidence_by_index"]
    if len(legs)!=len(proofs):
        raise ValueError("shared preflight fixture leg count differs")
    for leg,proof in zip(legs,proofs):
        key=campaign_direction_key(leg)
        if (proof.get("source_slot")!=selections.get(key)
                or proof.get("venue")!=leg["venue"] or proof.get("pool")!=leg["pool"]):
            raise ValueError("shared preflight fixture preliminary proof differs")
    return True
