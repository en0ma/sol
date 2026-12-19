"""Dependency-free Solana JSON-RPC with bounded 429 retries and jitter."""
import json
import os
import fcntl
import math
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import random
import time
from contextlib import contextmanager
from contextvars import ContextVar
from urllib.parse import urlparse
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

class RPCError(RuntimeError):
    pass

SOURCE_READ_POLICY="DIRECT_UPSTREAM_READ_ONLY_NO_LOCAL_ACCOUNT_CACHE_V1"
SOURCE_READ_METHODS=frozenset(("getAccountInfo","getMultipleAccounts","getSlot",
    "getGenesisHash","getLatestBlockhash","getEpochInfo","getBlockTime","getMinimumBalanceForRentExemption"))
_SOURCE_READ=ContextVar("sol_source_read_scope",default=None)


@contextmanager
def source_read_scope(gateway):
    """Keep capture APIs local while reading account bytes directly from upstream."""
    from arb.pumpswap_local_simulation import local_rpc_only
    local_rpc_only(gateway)
    endpoint=os.environ.get("SURFPOOL_DATASOURCE_RPC_URL","")
    parsed=urlparse(endpoint)
    if (os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")=="1" or parsed.scheme!="https"
            or not parsed.hostname or parsed.hostname in ("localhost","127.0.0.1","::1")
            or parsed.username or parsed.password or parsed.fragment):
        raise ValueError("fresh source reads require an explicit HTTPS upstream in source mode")
    proof={"policy":SOURCE_READ_POLICY,"methods":{},"context_slots":[],"slot_observations":[],
        "local_account_cache_used":False,"cryptographic_source_attestation":False}
    token=_SOURCE_READ.set((gateway,endpoint,proof))
    try:
        yield proof
    finally:
        _SOURCE_READ.reset(token)


def validate_source_read_proof(proof,*,captured,final_slot,source_slots):
    if (not isinstance(proof,dict) or proof.get("policy")!=SOURCE_READ_POLICY
            or proof.get("local_account_cache_used") is not False
            or proof.get("cryptographic_source_attestation") is not False
            or not isinstance(proof.get("methods"),dict)
            or not set(proof["methods"])<=SOURCE_READ_METHODS
            or any(type(n) is not int or n<1 for n in proof["methods"].values())):
        raise ValueError("invalid upstream read-only source provenance")
    for field in ("context_slots","slot_observations"):
        values=proof.get(field)
        if (not isinstance(values,list) or any(type(n) is not int or n<0 for n in values)
                or values!=sorted(set(values))):
            raise ValueError("invalid upstream source slot provenance")
    if (final_slot not in proof["slot_observations"] or not set(source_slots)<=set(proof["context_slots"])
            or (captured and not proof["methods"].get("getMultipleAccounts",0))):
        raise ValueError("upstream read provenance does not cover captured source slots")

def _throttled(error):
    if isinstance(error, HTTPError):
        return error.code in (429, 503)
    if isinstance(error, RPCError):
        msg = str(error).lower()
        return ("429" in msg or "too many requests" in msg or
                "rate limit" in msg or "rate-limit" in msg)
    return False

def _retry_after(error):
    """HTTP Retry-After delta-seconds or HTTP-date; ignore malformed values."""
    if not isinstance(error, HTTPError):
        return None
    header = error.headers.get("Retry-After") if error.headers else None
    if not header:
        return None
    try:
        seconds = float(header)
        if seconds >= 0 and seconds != float("inf"):
            return seconds
    except (ValueError, TypeError):
        try:
            target = parsedate_to_datetime(header)
            if target.tzinfo is None:
                return None
            return max(0.0, (target - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            pass
    return None

def _pace_request():
    """Optional cross-process RPC pacing. Disabled unless configured in CI."""
    value=os.environ.get("SOLANA_RPC_MIN_INTERVAL_SECONDS")
    if value is None:
        return
    try:
        interval=float(value)
    except (TypeError,ValueError) as exc:
        raise ValueError("invalid RPC pacing interval") from exc
    if not math.isfinite(interval) or not 0 < interval <= 10:
        raise ValueError("invalid RPC pacing interval")
    path=os.environ.get("SOLANA_RPC_PACING_FILE","/tmp/solana-rpc-last-request")
    with open(path,"a+") as state:
        fcntl.flock(state,fcntl.LOCK_EX)
        try:
            state.seek(0)
            try:
                last=float(state.read().strip())
            except ValueError:
                last=0.0
            if not math.isfinite(last) or last<0:
                last=0.0
            now=time.monotonic()
            remaining=last+interval-now
            if remaining>0:
                time.sleep(remaining)
            state.seek(0)
            state.truncate()
            state.write(str(time.monotonic()))
            state.flush()
        finally:
            fcntl.flock(state,fcntl.LOCK_UN)

def call(url, method, params=None, timeout=20, retries=3, base_delay=0.35, max_delay=3.0):
    scope=_SOURCE_READ.get()
    if scope is None:
        return _transport_call(url,method,params,timeout,retries,base_delay,max_delay)
    gateway,endpoint,proof=scope
    if url!=gateway or method not in SOURCE_READ_METHODS:
        raise RPCError("non-read or unexpected RPC target inside source refresh scope")
    result=_transport_call(endpoint,method,params,timeout,retries,base_delay,max_delay)
    proof["methods"][method]=proof["methods"].get(method,0)+1
    slot=result.get("context",{}).get("slot") if isinstance(result,dict) else None
    if type(slot) is int and slot>=0:
        proof["context_slots"]=sorted(set(proof["context_slots"])|{slot})
    if method=="getSlot" and type(result) is int and result>=0:
        proof["slot_observations"]=sorted(set(proof["slot_observations"])|{result})
    return result


def _transport_call(url, method, params=None, timeout=20, retries=3, base_delay=0.35, max_delay=3.0):
    """Retry ONLY throttling with capped exponential full jitter; fail closed."""
    if not isinstance(retries, int) or not 0 <= retries <= 6:
        raise ValueError("invalid retry bound")
    if not (0 < base_delay <= max_delay <= 15):
        raise ValueError("invalid backoff settings")
    if os.environ.get("SOLANA_RPC_ALCHEMY_FREE_TIER")=="1":
        retries=max(retries,6)
        base_delay=max(base_delay,1.0)
        max_delay=max(max_delay,10.0)
    data = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": [] if params is None else params}).encode()
    for attempt in range(retries + 1):
        try:
            _pace_request()
            request = Request(url, data=data, headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=timeout) as res:
                response = json.load(res)
            if "error" in response:
                raise RPCError(str(response["error"]))
            if "result" not in response:
                raise RPCError("RPC missing result")
            return response["result"]
        except (HTTPError, RPCError) as exc:
            if not _throttled(exc) or attempt == retries:
                raise
            delay = min(max_delay, base_delay * (2 ** attempt))
            minimum = _retry_after(exc)
            # Never retry earlier than Retry-After, but keep total sleep bounded.
            # A server asking for a longer wait than the budget fails closed.
            if minimum is not None and minimum > max_delay:
                raise RPCError("RPC rate limit Retry-After exceeds backoff budget") from exc
            time.sleep(max(minimum or 0.0, random.uniform(0, delay)))
    raise AssertionError("unreachable")

def inspect_account(url, address, expected_owner=None):
    result = call(url, "getAccountInfo", [address, {"encoding": "base64", "commitment": "processed"}])
    account = result.get("value")
    if not account:
        return {"address": address, "exists": False}
    actual_owner = account["owner"]
    return {"address": address, "exists": True,
            "owner": actual_owner, "executable": account["executable"],
            "lamports": account["lamports"], "space": account.get("space"),
            "owner_matches": expected_owner is None or expected_owner == actual_owner}

