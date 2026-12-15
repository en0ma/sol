"""Deterministic source account manifest; integrity check, NOT chain authentication.

A hash records exact captured bytes and contextual slot but cannot prove the
RPC supplied authentic data. Never confuse this with protocol quote evidence.
"""
import hashlib,json
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy

_verified_scope=ContextVar("verified_source_manifest_scope",default=None)


def _plain_json(value):
    # Source files are JSON. Restrict the shortcut to representations for
    # which strict structural equality implies identical canonical bytes.
    # Floats (including signed zero), subclasses, tuples and non-string keys
    # retain the original hash path.
    kind=type(value)
    if kind in (str,int,bool,type(None)):
        return True
    if kind is list:
        return all(_plain_json(v) for v in value)
    if kind is dict:
        return all(type(k) is str and _plain_json(v) for k,v in value.items())
    return False


def _same_json(value, original):
    if type(value) is not type(original):
        return False
    if type(value) is list:
        return len(value)==len(original) and all(_same_json(a,b) for a,b in zip(value,original))
    if type(value) is dict:
        return (len(value)==len(original) and all(type(k) is str and k in original
            and _same_json(v,original[k]) for k,v in value.items()))
    return type(value) in (str,int,bool,type(None)) and value==original


@contextmanager
def verified_manifest_scope(fixture):
    """A successful canonical verification may be reused in one pricing grid.

    Every subsequent lookup compares the entire retained manifest payload
    against an independent structural copy. No mutable account, changed slot
    or rewritten checksum is silently accepted; no cross-fixture, process or
    audit reuse. Lazy initialization keeps invalid fixtures on the normal
    verification/error path.
    """
    token=_verified_scope.set({"fixture":fixture,"snapshot":None,"disabled":False})
    try:
        yield
    finally:
        _verified_scope.reset(token)

def digest(accounts,addresses,slot):
    if type(slot)is not int or slot<0 or not isinstance(accounts,dict) or not isinstance(addresses,list) or len(addresses)!=len(set(addresses)) or not addresses:
        raise ValueError("invalid contextual manifest inventory")
    if any(not isinstance(key,str) or not key or key not in accounts for key in addresses):
        raise ValueError("manifest source account missing")
    ordered={key:accounts[key] for key in sorted(addresses)}
    encoded=json.dumps({"slot":slot,"accounts":ordered},sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()
def verify(fixture):
    keys=fixture.get("state_account_addresses")
    slot=fixture.get("state_accounts_observed_slot")
    claimed=fixture.get("state_account_manifest_sha256")
    if type(fixture.get("state_account_count")) is not int or fixture["state_account_count"]!=len(keys or []):
        raise ValueError("source state inventory count mismatch")
    if not isinstance(keys,list) or set(keys)!={k for k in keys}:
        raise ValueError("source state inventory addresses invalid")
    if not isinstance(claimed,str) or len(claimed)!=64:
        raise ValueError("source state manifest checksum mismatch")
    accounts=fixture.get("accounts")
    scope=_verified_scope.get()
    if scope is not None and scope["fixture"] is fixture and not scope["disabled"]:
        if (type(accounts) is not dict or type(keys) is not list
                or type(slot) is not int or type(claimed) is not str
                or any(type(k) is not str or not k or k not in accounts for k in keys)):
            raise ValueError("source state manifest checksum mismatch")
        # Address ordering does not alter the canonical hash, but within a
        # pricing grid even an order mutation should be rejected.
        current={"slot":slot,"claimed":claimed,"addresses":keys,
                 "accounts":{k:accounts[k] for k in keys}}
        snapshot=scope["snapshot"]
        if snapshot is not None:
            if not _same_json(current,snapshot):
                raise ValueError("source state manifest checksum mismatch in pricing scope")
            return True
        if digest(accounts,keys,slot)!=claimed:
            raise ValueError("source state manifest checksum mismatch")
        if _plain_json(current):
            scope["snapshot"]=deepcopy(current)
        else:
            scope["disabled"]=True
        return True
    if digest(accounts,keys,slot)!=claimed:
        raise ValueError("source state manifest checksum mismatch")
    return True
