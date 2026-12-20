"""Capture genuine authenticated 2–6-hop source routes, without signing.

Reuses the existing per-venue account exporter and upstream-backed local fork.
One contextual RPC call binds all legs to a shared source slot. This is source
evidence only, NOT signed execution or a protocol-exact quote.
"""
import base64,json
from contextlib import contextmanager
from pathlib import Path
from arb.next_ten_pair_fixture_export import venue_accounts,program_data_accounts
from arb.next_ten_fork_pool_probe import PROGRAMS,DECODERS,MINT_KEYS,snapshot
from arb.pumpswap_local_simulation import local_rpc_only
from arb.rpc import call
from arb.source_snapshot_manifest import digest,verify
from arb.m5_shared_direction_preflight import DirectionalPreflightSession
SAFE={"actionable":False,"live_execution_approved":False,"broadcast":False}


def prefetch_route_accounts(rpc,graph,route,venue_cache):
    """Batch uncached pool headers and their decoded public account references.

    This is preliminary selection only. Venue-owned authenticators consume
    these responses normally; final route, fee and Clock bytes are read later.
    Unknown directional PDAs and changed layouts still use ordinary RPC reads.
    """
    from solders.pubkey import Pubkey
    from arb.rpc import forget_preliminary_accounts
    legs=[l for l in route["legs"] if venue_cache is None
        or source_direction_cache_key(graph,l) not in venue_cache]
    pools=list(dict.fromkeys(l["pool"] for l in legs))
    if not pools:return
    headers=call(rpc,"getMultipleAccounts",[pools,{"encoding":"base64","commitment":"confirmed"}])
    values=headers.get("value") if isinstance(headers,dict) else None
    if not isinstance(values,list) or len(values)!=len(pools):
        raise ValueError("batched preliminary pool header inventory differs")
    by_pool=dict(zip(pools,values));bundles=[]
    for leg in legs:
        account=by_pool[leg["pool"]]
        if not isinstance(account,dict) or account.get("owner")!=PROGRAMS[leg["venue"]]:continue
        encoded=account.get("data")
        if not isinstance(encoded,list) or len(encoded)!=2 or encoded[1]!="base64":
            raise ValueError("batched preliminary pool header encoding differs")
        state=DECODERS[leg["venue"]](base64.b64decode(encoded[0],validate=True))
        # Decoders supply actual public references. Do not copy protocol
        # layouts or invent vault/config/PDA derivation rules here.
        companions={leg["pool"]}
        for value in state.values():
            if not isinstance(value,str) or not 32<=len(value)<=44:continue
            try:Pubkey.from_string(value)
            except ValueError:continue
            companions.add(value)
        if leg["venue"]=="pumpswap":
            from arb.pumpswap_global_config import ADDRESS
            from arb.pumpswap_fee_account import authenticated_address
            companions.update((ADDRESS,authenticated_address()[0]))
        # Oversized preliminary reference sets fall back to the ordinary
        # venue reads. They do not create a new pool-admission ceiling.
        if len(companions)<=100:bundles.append(companions)
    forget_preliminary_accounts(pools)
    groups=[];pending=set()
    for bundle in bundles:
        if pending and len(pending|bundle)>100:
            groups.append(sorted(pending));pending=set()
        pending.update(bundle)
    if pending:groups.append(sorted(pending))
    for group in groups:
        call(rpc,"getMultipleAccounts",[group,
            {"encoding":"base64","commitment":"confirmed"}])


@contextmanager
def source_preliminary_reads(rpc,graph,route,venue_cache):
    from arb.rpc import source_preflight_batching_enabled,preliminary_account_reads
    if not source_preflight_batching_enabled():
        yield
        return
    with preliminary_account_reads(rpc):
        prefetch_route_accounts(rpc,graph,route,venue_cache)
        yield

def source_direction_cache_key(graph,leg):
    venue=leg["venue"]
    key=(venue,leg["pool"],leg["input"],leg["output"])
    if venue=="orca" and graph.get("canonical_orca_tick_arrays") is True:
        return (*key,"canonical_orca_tick_arrays")
    full=graph.get("full_pool_discovery")
    if (venue=="meteora_dlmm" and isinstance(full,dict)
            and "pool_count_limit" in full and full["pool_count_limit"] is None):
        budget=graph.get("dlmm_bitmap_array_budget",8)
        return (*key,"initialized_bitmap_path" if budget==8 else "initialized_bitmap_path_12")
    return key


# Only explicit context drift errors can trigger a fresh read. Malformed
# bytes, wrong owners, missing required accounts, unsafe flags and RPC
# transport errors remain ordinary failed captures.
CACHE_CONTEXT_DRIFT=frozenset((
    "DLMM active bin shifted across source snapshot",
    "DLMM initialized bitmap path changed across source snapshot",
    "DLMM linked oracle changed across source snapshot",
    "DLMM linked oracle changed during bitmap preflight",
    "DLMM contextual bin array path diverged from preflight",
    "CLMM contextual directional traversal changed",
    "CLMM contextual extension traversal changed",
    "sparse Whirlpool canonical array sequence changed",
    "Whirlpool oracle mode changed across source snapshot",
    "Whirlpool oracle presence changed across source snapshot",
))


def capture_with_context_refresh(capture_fn,rpc,graph,route_index,output,
                                 *,venue_cache,refresh_evidence,**options):
    """Retry once with fresh source reads after a cached-context mismatch.

    Never change route identity, the source account budget or authentication.
    The complete second contextual read must satisfy the ordinary capture
    verifier. No stale bytes are accepted or mixed into the new fixture.
    """
    if not isinstance(venue_cache,dict) or not isinstance(refresh_evidence,dict):
        raise ValueError("invalid source capture cache refresh inventory")
    keys=[source_direction_cache_key(graph,leg)
          for leg in graph["routes"][route_index]["legs"]]
    shared=isinstance(venue_cache,DirectionalPreflightSession)
    cached_before=[key for key in keys if (venue_cache.available(key) if shared else key in venue_cache)]
    refresh_evidence.update({"status":"NO_CONTEXT_REFRESH",
        "cached_route_directions_before_capture":len(cached_before),
        "fresh_capture_attempted":False,"fresh_capture_succeeded":False,
        "invalidated_route_directions":0,**SAFE})
    try:
        return capture_fn(rpc,graph,route_index,output,
                          venue_cache=venue_cache,**options)
    except ValueError as exc:
        if (not cached_before and not (shared and venue_cache.had_reuse())) or str(exc) not in CACHE_CONTEXT_DRIFT:
            if shared:venue_cache.discard_used()
            raise
        # Refresh every cached direction in this route, including entries
        # populated by the failed attempt. Other routes and reverse
        # directions retain their independent cache entries.
        if shared:
            removed=venue_cache.retry_fresh()
        else:
            removed=0
            for key in keys:
                if key in venue_cache:
                    del venue_cache[key]
                    removed+=1
        refresh_evidence.update(status="FRESH_CONTEXT_CAPTURE_ATTEMPTED",
            initial_diagnostic=str(exc),fresh_capture_attempted=True,
            invalidated_route_directions=removed)
    try:
        result=capture_fn(rpc,graph,route_index,output,
                          venue_cache=venue_cache,**options)
    except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
        # Do not leave evidence from the second rejected read available
        # to subsequent routes.
        if shared:venue_cache.discard_used()
        else:
            for key in keys:
                venue_cache.pop(key,None)
        refresh_evidence.update(status="FRESH_CONTEXT_CAPTURE_BLOCKED",
            fresh_diagnostic=str(exc)[:400])
        raise
    refresh_evidence.update(status="FRESH_CONTEXT_CAPTURE_SUCCEEDED",
        fresh_capture_succeeded=True)
    return result


def source_leg_preflight(rpc,graph,leg):
    """One fresh companion authentication per newly loaded route direction.

    The ordinary exporter has already performed snapshot() before deriving
    directional accounts. Reuse that exact proof, not a graph hint or an
    account from another route. Legacy exporters lacking the proof still
    require their own independent snapshot. Final contextual capture remains
    mandatory and may reject drift in the preliminary account selection.
    """
    venue,pool=leg["venue"],leg["pool"]
    mints=[leg["input"],leg["output"]]
    options={"directional_only":True}
    if graph.get("reuse_authenticated_preliminary_headers") is True:
        options["reuse_authenticated_header"]=True
    key=source_direction_cache_key(graph,leg)
    if len(key)==5 and venue=="meteora_dlmm":
        options["bitmap_dlmm"]=True
        if key[-1]=="initialized_bitmap_path_12":
            options["dlmm_bitmap_array_budget"]=12
    if len(key)==5 and venue=="orca":
        options["canonical_orca_tick_arrays"]=True
    extras,aux=venue_accounts(rpc,venue,pool,mints,**options)
    if not isinstance(aux,dict) or not isinstance(extras,(list,tuple)):
        raise ValueError("invalid source leg preliminary account inventory")
    aux=dict(aux)
    if "preliminary_pool_authentication" in aux:
        proof=aux.pop("preliminary_pool_authentication")
        if (not isinstance(proof,dict) or proof.get("venue")!=venue
                or proof.get("pool")!=pool
                or any(proof.get(k) is not False for k in SAFE)):
            raise ValueError("preliminary pool authentication identity mismatch")
    else:
        proof=snapshot(rpc,pool,venue)
    if (not isinstance(proof,dict) or proof.get("authenticated") is not True
            or set(proof.get("mints",[]))!=set(mints)
            or type(proof.get("slot")) is not int or proof["slot"]<0
            or not {pool,*mints}<=set(extras)):
        raise ValueError("source pool reauthentication failed")
    return proof,tuple(extras),aux


def load_direction_preflight(rpc,graph,leg,venue_cache):
    key=source_direction_cache_key(graph,leg)
    if isinstance(venue_cache,DirectionalPreflightSession):
        return venue_cache.acquire(key,lambda:source_leg_preflight(rpc,graph,leg))
    cached=venue_cache.get(key) if venue_cache is not None else None
    if cached is not None:
        return cached
    value=source_leg_preflight(rpc,graph,leg)
    if venue_cache is not None:
        venue_cache[key]=value
    return value


def read_pricing_context(route_addresses,prepared,*,required_addresses,read_accounts,max_recaptures=1):
    """Retry a divergent Clock using bounded entirely new contextual reads.

    Preserve the existing route-only fallback, 100-key maximum and pricing
    tolerance. Never borrow Clock bytes from a later RPC or replace a
    subset of the original accounts. A second failed read is not a new
    pricing observation; retain the first complete response unchanged.
    """
    from arb.m5_fee_conversion_source import read_contextual_accounts
    from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR,decode_source_clock_account
    if type(max_recaptures) is not int or not 1<=max_recaptures<=3:
        raise ValueError("invalid source Clock recapture budget")
    first=read_contextual_accounts(route_addresses,prepared,read_accounts=read_accounts)
    keys,response,selected=first
    def clock_delta(keys,response):
        if CLOCK_SYSVAR not in keys:
            return None
        info=response["value"][keys.index(CLOCK_SYSVAR)]
        if info is None:
            return None
        return decode_source_clock_account(info)["slot"]-response["context"]["slot"]
    def intact(keys,response):
        values=dict(zip(keys,response["value"]))
        return all(isinstance(values.get(k),dict) for k in required_addresses)
    delta=clock_delta(keys,response)
    evidence={"status":"SOURCE_CONTEXT_CLOCK_NO_RECAPTURE","initial_slot":response["context"]["slot"],
        "initial_clock_slot_delta":delta,"selected_slot":response["context"]["slot"],
        "selected_clock_slot_delta":delta,"recapture_attempted":False,"recapture_selected":False,
        "mixed_context_bytes":False,**SAFE}
    if delta is None or delta in (0,1) or not intact(keys,response):
        return (*first,evidence)
    evidence.update(status="SOURCE_CONTEXT_CLOCK_RECAPTURE_BLOCKED",recapture_attempted=True)
    observations=[]
    next_prepared=selected
    prior_slot=response["context"]["slot"]
    for _ in range(max_recaptures):
        try:
            # Once fee-only accounts have been discarded, never reintroduce
            # them on a later recapture. Every candidate is a whole read.
            second=read_contextual_accounts(route_addresses,next_prepared,read_accounts=read_accounts)
            new_keys,new_response,new_selected=second
            new_delta=clock_delta(new_keys,new_response)
        except (ValueError,RuntimeError,OSError,KeyError,TypeError) as exc:
            evidence["recapture_diagnostic"]=str(exc)[:240]
            observations.append({"status":"READ_FAILED","error_class":type(exc).__name__})
            break
        new_slot=new_response["context"]["slot"]
        complete=intact(new_keys,new_response)
        evidence.update(recapture_slot=new_slot,recapture_clock_slot_delta=new_delta)
        observations.append({"status":"READ_COMPLETE" if complete else "REQUIRED_ACCOUNTS_MISSING",
            "slot":new_slot,"clock_slot_delta":new_delta})
        if new_slot<prior_slot or not complete or new_delta is None:
            break
        if new_delta in (0,1):
            evidence.update(status="SOURCE_CONTEXT_CLOCK_RECAPTURE_SELECTED",recapture_selected=True,
                selected_slot=new_slot,selected_clock_slot_delta=new_delta)
            if max_recaptures>1:
                evidence["recapture_observations"]=observations
            return (*second,evidence)
        next_prepared=new_selected
        prior_slot=new_slot
    if max_recaptures>1:
        evidence["recapture_observations"]=observations
    return (*first,evidence)


def capture(rpc,graph,route_index,output,*,venue_cache=None,allow_hint_graph=False,
            capture_context_clock=False,allow_sparse_orca=False,program_size_hints=None):
    local_rpc_only(rpc)
    if type(capture_context_clock) is not bool or type(allow_sparse_orca) is not bool:
        raise ValueError("explicit contextual Clock capture option required")
    if (not isinstance(graph,dict) or
            (graph.get("status")!="SOURCE_AUTHENTICATED_ROUTE_DISCOVERY_ONLY" and not
             (allow_hint_graph is True and graph.get("status")=="BLOCKZILLA_HINT_GRAPH_ONLY"))
            or any(graph.get(k)is not False for k in SAFE)
            or type(route_index)is not int or route_index<0):
        raise ValueError("safe authenticated graph and index required")
    routes=graph.get("routes")
    if not isinstance(routes,list) or route_index>=len(routes):
        raise ValueError("source graph route absent")
    route=routes[route_index]
    legs=route.get("legs")
    if not isinstance(legs,list) or not 2<=len(legs)<=6 or route.get("hops")!=len(legs):
        raise ValueError("two to six source hops required")
    if venue_cache is not None and not isinstance(venue_cache,dict):
        raise ValueError("source venue cache must be a per-fork mapping")
    if (all(isinstance(l,dict) and isinstance(l.get("pool"),str) for l in legs)
            and len({l["pool"] for l in legs})!=len(legs)):
        raise ValueError("source route must be closed with distinct pools")
    from arb.m5_economic_campaign import candidate_manifest
    candidate_manifest([{**SAFE,**route}])
    programs={PROGRAMS[l["venue"]] for l in legs}
    if any(l["venue"]=="pumpswap" for l in legs):
        from arb.pumpswap_fee_account import PROGRAM as FEE
        programs.add(FEE)
    program_read_evidence=None
    if program_size_hints is None:
        executable_accounts=program_data_accounts(rpc,programs)
    else:
        program_read_evidence={}
        executable_accounts=program_data_accounts(rpc,programs,size_hints=program_size_hints,
            read_evidence=program_read_evidence)
    with source_preliminary_reads(rpc,graph,route,venue_cache):
        current=route.get("start_mint")
        mints=[current]
        addresses=[]
        evidence=[]
        sparse_candidates=set();non_tick_required=set()
        for leg in legs:
            venue,pool=leg.get("venue"),leg.get("pool")
            if (venue not in PROGRAMS or not isinstance(pool,str) or not pool or
                    leg.get("input")!=current or not isinstance(leg.get("output"),str)):
                raise ValueError("source graph mint/venue continuity absent")
            # Account evidence can be direction-specific (notably Orca tick arrays).
            # Never reuse a pool's forward evidence for its reverse swap.
            proof,extra,aux=load_direction_preflight(rpc,graph,leg,venue_cache)
            if (proof.get("authenticated") is not True or
                    set(proof.get("mints",[]))!={current,leg["output"]}):
                raise ValueError("source pool reauthentication failed")
            addresses.extend(extra)
            if allow_sparse_orca and venue=="orca":
                ticks=set(aux["tick_arrays"])
                sparse_candidates.update(ticks)
                non_tick_required.update(set(extra)-ticks)
            else:
                non_tick_required.update(extra)
            evidence.append({"venue":venue,"pool":pool,"source_slot":proof["slot"],"auxiliary":aux})
            current=leg["output"]
            mints.append(current)
        if current!=mints[0] or len({leg["pool"] for leg in legs})!=len(legs):
            raise ValueError("source route must be closed with distinct pools")
        addresses=list(dict.fromkeys(addresses))
        sparse_candidates-=non_tick_required|set(mints)|{l['pool'] for l in legs}
        required_addresses=set(addresses)-sparse_candidates
        from arb.meteora_dlmm_bin_preflight import bitmap_extension_pda,contextual_bitmap_extension
        optional_bitmap_addresses={bitmap_extension_pda(l["pool"])
            for l in legs if l["venue"]=="meteora_dlmm"}
        addresses.extend(sorted(optional_bitmap_addresses-required_addresses))
        from arb.next_ten_fork_pool_probe import CLOCK_SYSVAR,decode_source_clock_account
        if CLOCK_SYSVAR in addresses:
            raise ValueError("Clock sysvar cannot be a hydratable route account")
        clock_requested=capture_context_clock and len(addresses)<100
        if clock_requested:
            addresses.append(CLOCK_SYSVAR)
        addresses=list(dict.fromkeys(addresses))
        if not addresses or len(addresses)>100:
            raise ValueError("source auxiliary inventory exceeds getMultipleAccounts 100-key limit")
        route_addresses=list(addresses)
        fee_prepared=None
        from arb.m5_fee_conversion_paths import WSOL
        from arb.m5_fee_conversion_source import (prepare_fee_capture,bind_fee_capture,
            read_contextual_accounts)
        # Capture an optional alternate fee path even when WSOL is an intermediate
        # mint. Native forward conversion retains precedence during pricing; the
        # separately audited path may help if the forward native quote is blocked.
        # Preserve the signed route and Clock request even if no fee path fits.
        if clock_requested and mints[0]!=WSOL and "fee_conversion_path_candidates" in route:
            def load_fee_leg(leg):
                proof,extra,aux=load_direction_preflight(rpc,graph,leg,venue_cache)
                if (proof.get("authenticated") is not True or
                        set(proof.get("mints",[]))!={leg["input"],leg["output"]}):
                    raise ValueError("fee-only source pool reauthentication failed")
                return extra,{"venue":leg["venue"],"pool":leg["pool"],
                    "source_slot":proof["slot"],"auxiliary":dict(aux)}
            prepare_fee=prepare_fee_capture
            if graph.get("fee_path_portfolio") is True:
                from arb.m5_fee_path_portfolio import prepare_portfolio
                prepare_fee=prepare_portfolio
            fee_prepared=prepare_fee(route["fee_conversion_path_candidates"],mints[0],
                route_addresses,load_leg=load_fee_leg,
                **({"batch_offset":graph["fee_portfolio_batch_offset"]}
                    if "fee_portfolio_batch_offset" in graph else {}),
                prefer_external=WSOL in mints,
                allow_canonical_orca_sparse=graph.get("canonical_orca_tick_arrays") is True,
                optional_addresses=lambda leg:[bitmap_extension_pda(leg["pool"])]
                    if leg["venue"]=="meteora_dlmm" else [])
    from arb.rpc import upstream_context_floor
    floor=upstream_context_floor()
    addresses,response,fee_prepared,clock_recapture=read_pricing_context(
        route_addresses,fee_prepared,required_addresses=required_addresses,
        max_recaptures=3 if capture_context_clock else 1,
        read_accounts=lambda keys:call(rpc,"getMultipleAccounts",
            [keys,{"encoding":"base64","commitment":"confirmed",
                **({"minContextSlot":floor} if floor is not None else {})}]))
    slot=response.get("context",{}).get("slot")
    values=response.get("value")
    if (type(slot)is not int or slot<0 or not isinstance(values,list) or
            len(values)!=len(addresses)):
        raise ValueError("single-slot multi-hop source response malformed")
    if floor is not None and slot<floor:
        raise ValueError("source context regressed behind executable reads")
    missing=[address for address,value in zip(addresses,values)
             if value is None and address in required_addresses]
    if missing:
        # Replan only when a missing directional DLMM PDA is actually no
        # longer part of the independently derived contextual bitmap path.
        # The outer cache refresh discards the complete failed snapshot.
        from arb.meteora_dlmm_bin_preflight import BITMAP_PATH_MODE,initialized_bitmap_path
        available={a:v for a,v in zip(addresses,values) if isinstance(v,dict)}
        for leg,proof in zip(legs,evidence):
            direction=proof["auxiliary"].get("directional_bin_source")
            if (leg["venue"]!="meteora_dlmm" or not isinstance(direction,dict)
                    or direction.get("mode")!=BITMAP_PATH_MODE
                    or not set(missing)&set(direction.get("bin_arrays",[]))
                    or leg["pool"] not in available):
                continue
            plan=initialized_bitmap_path(leg["pool"],available,
                input_is_x=direction["input_is_x"],max_arrays=direction["max_arrays_checked"])
            if any(direction.get(k)!=v for k,v in plan.items()):
                raise ValueError("DLMM initialized bitmap path changed across source snapshot")
        # An absent source account is not an offline permission to fabricate
        # it. Preserve bounded identities and roles for reproducible triage.
        roles={}
        for leg,proof in zip(legs,evidence):
            identity=(leg["venue"],leg["pool"])
            roles.setdefault(leg["pool"],[]).append(identity+("pool",))
            aux=proof["auxiliary"]
            for key in ("tick_arrays","bin_arrays"):
                for address in aux.get(key,[]) if isinstance(aux,dict) else []:
                    roles.setdefault(address,[]).append(identity+(key,))
        detail=[{"address":address,"roles":roles.get(address,[])[:3]}
                for address in missing[:6]]
        raise ValueError("single-slot missing required source accounts: "+
                         json.dumps({"total":len(missing),"first":detail},
                                    separators=(",",":")))
    if any(value is not None and not isinstance(value,dict) for value in values):
        raise ValueError("single-slot multi-hop source account data invalid")
    contextual_accounts={address:value for address,value in zip(addresses,values) if value is not None}
    accounts={key:contextual_accounts[key] for key in route_addresses if key in contextual_accounts}
    clock_account=accounts.pop(CLOCK_SYSVAR,None)
    clock_proof=None
    if capture_context_clock:
        clock_proof={"address":CLOCK_SYSVAR,"context_slot":slot,
            "account":clock_account,"status":"SOURCE_CONTEXT_CLOCK_UNAVAILABLE",**SAFE}
        if clock_account is not None:
            decoded_clock=decode_source_clock_account(clock_account)
            clock_proof.update(decoded=decoded_clock,status=(
                "SOURCE_CONTEXT_CLOCK_MATCHED" if decoded_clock["slot"]==slot
                else "SOURCE_CONTEXT_CLOCK_SLOT_DIVERGED"))
    addresses=[address for address in addresses if address in accounts]
    for i,leg in enumerate(legs):
        account=accounts[leg["pool"]]
        venue=leg["venue"]
        if account.get("owner")!=PROGRAMS[venue] or account.get("executable") is not False:
            raise ValueError("source pool changed owner within contextual capture")
        raw=account.get("data")
        if not isinstance(raw,list) or len(raw)!=2 or raw[1]!="base64":
            raise ValueError("source pool bytes unavailable")
        state=DECODERS[venue](base64.b64decode(raw[0],validate=True))
        if set(state[k] for k in MINT_KEYS[venue])!={mints[i],mints[i+1]}:
            raise ValueError("source pool changed mint identity")
        if venue=="orca" and allow_sparse_orca:
            aux=evidence[i]["auxiliary"]
            oracle_proof=aux.get("single_read_oracle_preflight")
            if oracle_proof is not None:
                from arb.whirlpool_preflight import oracle_address,validate_oracle_account
                oracle=oracle_address(leg["pool"])
                adaptive=state["tick_spacing"]!=state["fee_tier_index_seed"]
                if (oracle_proof["oracle"]!=oracle or aux["oracle"]!=oracle
                        or oracle_proof["adaptive_fee"] is not adaptive):
                    raise ValueError("Whirlpool oracle mode changed across source snapshot")
                present=validate_oracle_account(accounts.get(oracle),adaptive_fee=adaptive)
                if present is not oracle_proof["present"]:
                    raise ValueError("Whirlpool oracle presence changed across source snapshot")
            if (aux.get("orca_tick_array_policy") is not None
                    or any(a not in accounts for a in aux["tick_arrays"])):
                from arb.whirlpool_ticks import contextual_sparse_tick_proof
                sparse=contextual_sparse_tick_proof(leg["pool"],state,mints[i],aux,accounts,slot)
                if not set(sparse["absent_arrays"])<=sparse_candidates:
                    raise ValueError("missing required Whirlpool source account")
                evidence[i]["auxiliary"]={**aux,"sparse_tick_source":sparse}
        if venue=="meteora_dlmm":
            evidence[i]["auxiliary"]={**evidence[i]["auxiliary"],
                "bitmap_extension_source":contextual_bitmap_extension(leg["pool"],accounts)}
            directional=evidence[i]["auxiliary"].get("directional_bin_source")
            if directional is not None:
                from arb.meteora_dlmm_bin_preflight import (
                    active_bin_array_index,verify_directional_bin_snapshot)
                # Reject clock drift between the preliminary authenticated
                # pool bytes and this ONE-SLOT account snapshot, even if the
                # PDA at the old index still exists.
                if (active_bin_array_index(state["active_id"])!=
                        directional["active_bin_array_index"]):
                    raise ValueError("DLMM active bin shifted across source snapshot")
                if directional.get("input_is_x") is not (mints[i]==state["token_x_mint"]):
                    raise ValueError("DLMM contextual source direction changed")
                verify_directional_bin_snapshot(leg["pool"],directional,accounts)
    accounts.update(executable_accounts)
    result={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL",
            "fixture_kind":"AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_ROUTE",
            "route_venues":[l["venue"] for l in legs],
            "route_pool_addresses":[l["pool"] for l in legs],
            "route_mints":mints,"leg_evidence_by_index":evidence,
            "state_accounts_observed_slot":slot,
            "state_account_count":len(addresses),"state_account_addresses":addresses,
            "state_account_manifest_sha256":digest(accounts,addresses,slot),
            "accounts":accounts,"signed_atomic_simulation_verified":False,
            "rollback_failure_case_verified":False,**SAFE}
    if program_read_evidence is not None:
        result["programdata_fresh_read_evidence"]=program_read_evidence
    if clock_proof is not None:
        result["contextual_source_clock"]=clock_proof
        result["contextual_clock_recapture"]=clock_recapture
    verify(result)
    if allow_sparse_orca:
        from arb.whirlpool_ticks import verify_sparse_tick_fixture
        verify_sparse_tick_fixture(result)
    from arb.raydium_clmm_ticks import verify_captured_direction
    for i,proof in enumerate(evidence):
        if proof["venue"]=="raydium_clmm":
            verify_captured_direction(proof["pool"],mints[i],proof["auxiliary"],result)
    if fee_prepared is not None:
        if fee_prepared["status"]=="FEE_ONLY_PATH_PREPARED":
            def validate_fee_fixture(fee):
                from arb.fixture_quote_execution_pipeline import extract_pool_states
                rows=extract_pool_states(fee)
                from arb.fixture_pool_fundamentals import extract
                extract(fee)
                from arb.meteora_dlmm_bin_preflight import (
                    verify_directional_bin_snapshot,active_bin_array_index)
                for i,(row,proof) in enumerate(zip(rows,fee["leg_evidence_by_index"])):
                    aux=proof["auxiliary"]
                    pool=row["address"]
                    if row["venue"]=="meteora_dlmm":
                        aux["bitmap_extension_source"]=contextual_bitmap_extension(
                            pool,fee["accounts"])
                        direction=aux.get("directional_bin_source")
                        state=row["decoded_pool_state"]
                        if (not isinstance(direction,dict)
                                or direction.get("input_is_x") is not
                                    (fee["route_mints"][i]==state["token_x_mint"])
                                or direction.get("active_bin_array_index")!=
                                    active_bin_array_index(state["active_id"])):
                            raise ValueError("fee-only DLMM source direction changed")
                        verify_directional_bin_snapshot(pool,direction,fee["accounts"])
                    elif row["venue"]=="raydium_clmm":
                        verify_captured_direction(pool,fee["route_mints"][i],aux,fee)
                    elif row["venue"]=="orca" and aux.get("orca_tick_array_policy") is not None:
                        from arb.whirlpool_ticks import contextual_sparse_tick_proof
                        aux["sparse_tick_source"]=contextual_sparse_tick_proof(
                            pool,row["decoded_pool_state"],fee["route_mints"][i],
                            aux,fee["accounts"],fee["state_accounts_observed_slot"])
            try:
                if fee_prepared.get("portfolio_policy") is not None:
                    from arb.m5_fee_path_portfolio import bind_portfolio,verify_portfolio
                    selected,portfolio=bind_portfolio(result,fee_prepared,contextual_accounts,
                        validate_fixture=validate_fee_fixture)
                    result["fee_conversion_source"]=selected
                    result["fee_conversion_portfolio"]=portfolio
                    verify_portfolio(result,portfolio,candidate_plan=route["fee_conversion_path_candidates"])
                else:
                    result["fee_conversion_source"]=bind_fee_capture(result,fee_prepared,
                        contextual_accounts,validate_fixture=validate_fee_fixture)
            except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
                result.pop("fee_conversion_portfolio",None)
                result["fee_conversion_source"]={"status":"FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED",
                    "candidate_index":fee_prepared["candidate_index"],
                    "diagnostic":str(exc)[:300],"conversion_quoted":False,**SAFE}
        else:
            result["fee_conversion_source"]=fee_prepared
    Path(output).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    return {"status":"AUTHENTICATED_FOUR_TO_SIX_HOP_SOURCE_FIXTURE",
            "hops":len(legs),"source_slot":slot,"state_account_count":len(addresses),**SAFE}

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--rpc",default="http://127.0.0.1:8899")
    p.add_argument("--graph",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--report",required=True)
    args=p.parse_args()
    graph=json.loads(Path(args.graph).read_text())
    targets=[i for i,r in enumerate(graph.get("routes",[]))
             if 3<=r.get("hops",0)<=6]
    result={"status":"NO_AUTHENTICATED_FOUR_TO_SIX_CYCLE",**SAFE}
    failures=[]
    # A candidate graph is not an authenticated fixture. If the first
    # candidate has an unavailable pool, continue to the next independent
    # candidate rather than denying the signer a real multi-hop source.
    for index in targets[:8]:
        try:
            captured=capture(args.rpc,graph,index,args.output)
            result={**captured,"graph_route_index":index,
                    "candidate_capture_attempts":len(failures)+1,
                    "previous_candidate_failures":failures}
            break
        except (ValueError,TypeError,KeyError,RuntimeError) as exc:
            failures.append({"graph_route_index":index,
                             "reason":str(exc)[:240]})
    else:
        if targets:
            result={"status":"SOURCE_CAPTURE_BLOCKED",
                    "candidate_capture_attempts":len(failures),
                    "remaining_candidates_untried":max(0,len(targets)-len(failures)),
                    "candidate_failures":failures,**SAFE}
    Path(args.report).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
if __name__=="__main__":main()

