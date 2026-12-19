"""Opt-in multi-path contextual fee capture, not a new quote engine.

All candidate fee directions are independently preflighted. Admit only
paths whose account union fits the ordinary single contextual RPC limit.
No historical fixture schema changes when the policy is not enabled.
"""
from copy import deepcopy
from arb.m5_fee_conversion_paths import SAFE
from arb.m5_fee_conversion_source import prepare_fee_capture,bind_fee_capture,verify_fee_capture,validate_path

POLICY="SAME_CONTEXT_FEE_PATH_PORTFOLIO_V1"
MAX_PATHS=3


def prepare_portfolio(plan,start_mint,route_addresses,*,load_leg,optional_addresses,
                      prefer_external=False,allow_canonical_orca_sparse=False,max_accounts=100,
                      batch_offset=None):
    if (not isinstance(plan,dict) or not isinstance(plan.get("paths"),list)
            or len(plan["paths"])>16 or any(plan.get(k) is not False for k in SAFE)):
        raise ValueError("invalid fee portfolio topology")
    candidates=[(i,p,validate_path(p["legs"],start_mint))
                for i,p in enumerate(plan["paths"])]
    if prefer_external:
        candidates.sort(key=lambda row:all(p in route_addresses for p in row[2][1]))
    if batch_offset is not None:
        if type(batch_offset) is not int or batch_offset < 0:
            raise ValueError("invalid fee portfolio batch offset")
        offset = batch_offset % len(candidates) if candidates else 0
        candidates = candidates[offset:] + candidates[:offset]
    union=list(route_addresses);prepared=[];attempts=[]
    for i,path,_ in candidates:
        if len(prepared)>=MAX_PATHS:
            attempts.append({"candidate_index":i,"status":"PORTFOLIO_PATH_LIMIT",**SAFE})
            continue
        # Reuse the standard path preflight, with prior admitted keys counting
        # against the very same RPC budget. No partial account inventories.
        result=prepare_fee_capture({**plan,"paths":[path]},start_mint,union,
            load_leg=load_leg,optional_addresses=optional_addresses,max_accounts=max_accounts,
            allow_canonical_orca_sparse=allow_canonical_orca_sparse)
        if result["status"]!="FEE_ONLY_PATH_PREPARED":
            attempts.append({"candidate_index":i,"status":"PREFLIGHT_BLOCKED",
                "diagnostics":[f["diagnostic"] for f in result["preflight_failures"]],**SAFE})
            continue
        result["candidate_index"]=i
        result["preflight_failures"]=[]
        union=result["combined_addresses"]
        prepared.append(deepcopy(result))
        attempts.append({"candidate_index":i,"status":"ADMITTED","account_union_size":len(union),**SAFE})
    if not prepared:
        return {"status":"FEE_ONLY_PATH_UNAVAILABLE","preflight_failures":[
            {"candidate_index":r["candidate_index"],"diagnostic":"; ".join(r.get("diagnostics",[]))[:240]}
            for r in attempts if r["status"]=="PREFLIGHT_BLOCKED"],**SAFE}
    for path in prepared:
        path["combined_addresses"]=list(union)
    return {**prepared[0],"portfolio_policy":POLICY,
        "portfolio_paths":prepared,"portfolio_preflight":attempts,
        **({"batch_offset":batch_offset} if batch_offset is not None else {})}


def bind_portfolio(parent,prepared,contextual_accounts,*,validate_fixture):
    if prepared.get("portfolio_policy")!=POLICY:
        raise ValueError("explicit fee portfolio required")
    paths=prepared["portfolio_paths"];attempts=prepared["portfolio_preflight"]
    union=prepared["combined_addresses"]
    if (not 1<=len(paths)<=MAX_PATHS or len(union)>100
            or len(union)!=len(set(union))
            or any(p["combined_addresses"]!=union for p in paths)):
        raise ValueError("fee portfolio contextual request differs")
    admitted=[r["candidate_index"] for r in attempts if r["status"]=="ADMITTED"]
    if admitted!=[p["candidate_index"] for p in paths] or len(admitted)!=len(set(admitted)):
        raise ValueError("fee portfolio preflight partition differs")
    rows=[];captured=[]
    for path in paths:
        index=path["candidate_index"]
        try:
            envelope=bind_fee_capture(parent,deepcopy(path),contextual_accounts,
                validate_fixture=validate_fixture)
        except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
            rows.append({"candidate_index":index,"status":"FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED",
                "diagnostic":str(exc)[:300],**SAFE})
            continue
        captured.append(envelope)
        rows.append({"candidate_index":index,"status":"FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED",
            "fee_manifest_sha256":envelope["fixture"]["state_account_manifest_sha256"],**SAFE})
    portfolio={"policy":POLICY,"parent_manifest_sha256":parent["state_account_manifest_sha256"],
        "source_slot":parent["state_accounts_observed_slot"],"combined_requested_addresses":union,
        "preflight":attempts,"contextual_outcomes":rows,"captured":captured,
        "conversion_quoted":False,**SAFE}
    if "batch_offset" in prepared:
        portfolio["batch_offset"] = prepared["batch_offset"]
    selected=captured[0] if captured else {"status":"FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED",
        "candidate_index":paths[0]["candidate_index"],"diagnostic":"all admitted portfolio paths blocked",
        "conversion_quoted":False,**SAFE}
    return selected,portfolio


def verify_portfolio(parent,portfolio,*,candidate_plan=None):
    """Reopen every path and check identical shared account bytes/Clock."""
    if (not isinstance(portfolio,dict) or portfolio.get("policy")!=POLICY
            or any(portfolio.get(k) is not False for k in SAFE)
            or portfolio.get("conversion_quoted") is not False
            or portfolio.get("parent_manifest_sha256")!=parent["state_account_manifest_sha256"]
            or portfolio.get("source_slot")!=parent["state_accounts_observed_slot"]):
        raise ValueError("fee portfolio parent identity differs")
    union=portfolio["combined_requested_addresses"]
    if (not isinstance(union,list) or not 1<=len(union)<=100 or len(union)!=len(set(union))
            or not set(parent["state_account_addresses"])<=set(union)):
        raise ValueError("fee portfolio account union differs")
    preflight=portfolio["preflight"];outcomes=portfolio["contextual_outcomes"];captured=portfolio["captured"]
    indices=[r["candidate_index"] for r in preflight]
    if "batch_offset" in portfolio and (type(portfolio["batch_offset"]) is not int
            or portfolio["batch_offset"] < 0):
        raise ValueError("invalid captured fee batch offset")
    if (len(indices)!=len(set(indices)) or any(type(i) is not int or i<0 for i in indices)
            or any(r["status"] not in ("ADMITTED","PREFLIGHT_BLOCKED","PORTFOLIO_PATH_LIMIT")
                   or any(r.get(k) is not False for k in SAFE) for r in preflight)):
        raise ValueError("fee portfolio preflight outcomes differ")
    admitted=[r["candidate_index"] for r in preflight if r["status"]=="ADMITTED"]
    if (not 1<=len(admitted)<=MAX_PATHS or admitted!=[r["candidate_index"] for r in outcomes]
            or any(r["status"] not in ("FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED","FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED")
                   or any(r.get(k) is not False for k in SAFE) for r in outcomes)):
        raise ValueError("fee portfolio contextual outcomes differ")
    success=[r for r in outcomes if r["status"]=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED"]
    if [r["candidate_index"] for r in success]!=[r["candidate_index"] for r in captured]:
        raise ValueError("fee portfolio captured partition differs")
    if candidate_plan is not None and sorted(indices)!=list(range(len(candidate_plan["paths"]))):
        raise ValueError("fee portfolio did not classify every sampled path")
    common={k:parent["accounts"][k] for k in parent["state_account_addresses"]}
    for envelope,row in zip(captured,success):
        fee=verify_fee_capture(parent,envelope)
        if (envelope["combined_requested_addresses"]!=union
                or fee["state_account_manifest_sha256"]!=row["fee_manifest_sha256"]):
            raise ValueError("fee portfolio contextual manifest differs")
        if candidate_plan is not None:
            expected=validate_path(candidate_plan["paths"][row["candidate_index"]]["legs"],parent["route_mints"][0])
            if expected!=(fee["route_mints"],fee["route_pool_addresses"],fee["route_venues"]):
                raise ValueError("fee portfolio candidate topology differs")
        for k in fee["state_account_addresses"]:
            if k in common and common[k]!=fee["accounts"][k]:
                raise ValueError("fee portfolio shared account bytes differ")
            common[k]=fee["accounts"][k]
    selected=parent.get("fee_conversion_source")
    if captured and selected!=captured[0]:
        raise ValueError("fee portfolio default envelope differs")
    if not captured and (not isinstance(selected,dict) or selected.get("status")!="FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED"):
        raise ValueError("empty fee portfolio selected a path")
    return captured


def isolated_parent(parent,envelope):
    """Retain original parent bytes; disable recursive portfolio lookup."""
    result={k:v for k,v in parent.items() if k!="fee_conversion_portfolio"}
    result["fee_conversion_source"]=envelope
    return result


def path_coverage(parent,plan):
    """Count verified captures separately from retained rejection diagnostics."""
    paths=plan["paths"]
    mint=parent["route_mints"][0]
    if (plan.get("start_mint")!=mint or not isinstance(paths,list) or len(paths)>16
            or any(plan.get(k) is not False for k in SAFE)):
        raise ValueError("invalid fee coverage plan")
    identities=[validate_path(p["legs"],mint) for p in paths]
    keys=[tuple(zip(venues,pools,mints[:-1],mints[1:])) for mints,pools,venues in identities]
    if len(keys)!=len(set(keys)):
        raise ValueError("duplicate fee coverage path")
    observed={}
    def record(index,status,diagnostics=()):
        if type(index) is not int or not 0<=index<len(paths) or index in observed:
            raise ValueError("fee coverage index differs")
        if status!="CAPTURED" and (not isinstance(diagnostics,(list,tuple)) or not diagnostics
                or any(not isinstance(d,str) or not d.strip() for d in diagnostics)):
            raise ValueError("fee rejection diagnostic is missing")
        observed[index]=(status,list(diagnostics))
    portfolio=parent.get("fee_conversion_portfolio")
    if portfolio is not None:
        captured=verify_portfolio(parent,portfolio,candidate_plan=plan)
        for envelope in captured:
            record(envelope["candidate_index"],"CAPTURED")
        for row in portfolio["preflight"]:
            if row["status"]=="PREFLIGHT_BLOCKED":
                record(row["candidate_index"],"PREFLIGHT_REJECTED",row.get("diagnostics"))
        for row in portfolio["contextual_outcomes"]:
            if row["status"]=="FEE_ONLY_CONTEXTUAL_SOURCE_BLOCKED":
                record(row["candidate_index"],"CONTEXTUAL_REJECTED",[row.get("diagnostic")])
    else:
        selected=parent.get("fee_conversion_source",{})
        if selected.get("status")=="FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED":
            fee=verify_fee_capture(parent,selected)
            index=selected["candidate_index"]
            if type(index) is not int or not 0<=index<len(paths) or identities[index]!=(
                    fee["route_mints"],fee["route_pool_addresses"],fee["route_venues"]):
                raise ValueError("standalone fee coverage topology differs")
            record(index,"CAPTURED")
        elif selected.get("status")=="FEE_ONLY_PATH_UNAVAILABLE":
            for failure in selected.get("preflight_failures",[]):
                record(failure["candidate_index"],"PREFLIGHT_REJECTED",[failure.get("diagnostic")])
    return [{"legs":deepcopy(paths[i]["legs"]),
        "status":observed.get(i,("UNATTEMPTED",[]))[0],
        "diagnostics":observed.get(i,("UNATTEMPTED",[]))[1],
        "source_context_verified":observed.get(i,(None,))[0]=="CAPTURED",
        "rejection_diagnostics_independently_source_verified":False,**SAFE}
        for i in range(len(paths))]

