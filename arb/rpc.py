"""Dependency-free Solana JSON-RPC with bounded 429 retries and jitter."""
import json
import os
import fcntl
import math
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import random
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlparse

PRODUCTION_SOURCE_TRANSPORT="PRODUCTION_RPC_READ_ONLY_V1"
SOURCE_READ_METHODS=frozenset(("getAccountInfo","getMultipleAccounts","getSlot",
    "getRecentPrioritizationFees"))

def configured_source_endpoint():
    """Resolve one explicit provider; credentials never enter evidence."""
    if os.environ.get("SURFPOOL_EXPLICITLY_OFFLINE")=="1":
        raise ValueError("source RPC prohibited in isolated offline mode")
    production=os.environ.get("SOLANA_SOURCE_RPC_URL","")
    legacy=os.environ.get("SURFPOOL_DATASOURCE_RPC_URL","")
    if production and legacy and production!=legacy:
        raise ValueError("conflicting source RPC configuration")
    url=production or legacy
    try:
        parsed=urlparse(url)
        if (parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.fragment or parsed.hostname.lower() in ("localhost","127.0.0.1","::1")):
            raise ValueError("not a remote HTTPS provider")
        _=parsed.port
    except (ValueError,TypeError):
        raise ValueError("explicit HTTPS source provider required") from None
    return url


class ProductionSourceRPC:
    """Explicit read transport, not a URL accepted by local execution guards.

    Only the account/slot/recent-fee methods needed by the existing scanner
    are allowed. The same RPC retry/pacing implementation is reused.
    """
    __slots__=("__endpoint",)

    def __init__(self):
        self.__endpoint=configured_source_endpoint()

    def __repr__(self):
        return "ProductionSourceRPC(read_only=True)"

    def validate(self):
        if self.__endpoint!=configured_source_endpoint():
            raise ValueError("production source configuration changed")

    def read(self,method,params=None,**options):
        self.validate()
        if method not in SOURCE_READ_METHODS:
            raise ValueError("method not permitted by production source transport")
        try:
            return call(self.__endpoint,method,params,**options)
        except (RuntimeError,OSError,ValueError,TypeError,KeyError) as exc:
            if _throttled(exc):
                raise RPCError("production source rate limited (429/503)") from None
            raise RPCError("production source read failed: "+type(exc).__name__) from None


def source_rpc_only(rpc):
    """Read-side gate; do not use this in a signer or account mutation path."""
    if type(rpc) is ProductionSourceRPC:
        rpc.validate()
    else:
        from arb.pumpswap_local_simulation import local_rpc_only
        local_rpc_only(rpc)


def production_source_transport(rpc):
    return type(rpc) is ProductionSourceRPC


class RPCError(RuntimeError):
    pass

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
    """Retry ONLY throttling with capped exponential full jitter; fail closed."""
    if type(url) is ProductionSourceRPC:
        return url.read(method,params,timeout=timeout,retries=retries,base_delay=base_delay,max_delay=max_delay)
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
