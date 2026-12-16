"""Use actual incomplete DLMM fill accounting to propose exact smaller inputs.

All inputs and outputs come from quote_bins, the existing source-native
arithmetic. A partial traversal is not a price, a route result, or proof of
global pool capacity. Only independently re-quoted complete positive
integers can become ordinary capacity targets.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from collections import Counter
from arb.meteora_dlmm_bin_quote import quote_bins,IncompleteBinFill

POLICY="SOURCE_CLOCK_DLMM_CONSUMED_INPUT_TARGETS_V1"
SAFE={"actionable":False,"broadcast":False,"live_execution_approved":False}
_scope=ContextVar("dlmm_consumed_input_targets",default=False)


def active_consumed_input_policy():
    return POLICY if _scope.get() else None


@contextmanager
def consumed_input_scope(enabled=True):
    if type(enabled) is not bool:
        raise ValueError("explicit consumed-input policy required")
    token=_scope.set(enabled)
    try:
        yield
    finally:
        _scope.reset(token)


def classify(e):
    if e["remaining_input"]:
        return "NO_DIRECTIONAL_INPUT_CONSUMED" if not e["consumed_input"] else "RETAINED_INVENTORY_EXHAUSTED"
    if not e["partial_output"]:
        return "FULL_INPUT_ZERO_OUTPUT"
    raise ValueError("incomplete trace describes positive complete quote")


def native_target_candidates(*,bins,rates,x_to_y,fee_on_input,limit_order_support,
                             bin_step,bin_range,protocol_share,observed_inputs):
    if (not isinstance(bins,list) or not bins or not isinstance(rates,list)
            or len(rates)!=len(bins) or not isinstance(observed_inputs,list)
            or not 1<=len(observed_inputs)<=40
            or any(type(n) is not int or not 0<n<2**64 for n in observed_inputs)
            or any(b["bin_id"]!=r["bin_id"] for b,r in zip(bins,rates))):
        raise ValueError("invalid consumed-input target source inventory")
    enriched=[{**b,"effective_fee_rate":r["effective_fee_rate"]} for b,r in zip(bins,rates)]
    options={"model_limit_orders":True,"protocol_share":protocol_share,
             "source_bin_step":bin_step,"source_bin_range":bin_range} if limit_order_support else {}
    ordered=sorted(set(observed_inputs))
    anchors=list(dict.fromkeys((ordered[0],ordered[len(ordered)//2],ordered[-1])))
    failures=[];targets=[];seen=set()
    def price(n):
        return quote_bins(amount_in=n,swap_x_for_y=x_to_y,bins=enriched,total_fee_rate=0,
            max_bins=len(enriched),fee_on_input=fee_on_input,limit_order_support=limit_order_support,
            retain_incomplete=True,**options)
    def target(n):
        if n in seen or not 0<n<2**64:
            return
        seen.add(n)
        try:
            q=price(n)
        except ValueError:
            return
        steps=q["bins_traversed"]
        if (not steps or q["exact_input_filled"] is not True
                or any(q.get(k) is not False for k in SAFE)
                or sum(s["gross_input_base_units"] for s in steps)!=n
                or sum(s["output_base_units"] for s in steps)!=q["amount_out"]
                or sum(s["fee_input_base_units"] for s in steps)!=q["fee_input_base_units"]
                or sum(s["fee_output_base_units"] for s in steps)!=q["fee_output_base_units"]):
            raise ValueError("consumed-input target accounting differs")
        targets.append({"input":n,"output":q["amount_out"],"last_bin_id":steps[-1]["bin_id"],
            "input_fee":q["fee_input_base_units"],"output_fee":q["fee_output_base_units"],
            "matching_orders_consumed":q.get("limit_order_liquidity_modeled") is True,**SAFE})
    proposals=[]
    for amount in anchors:
        try:
            price(amount)
        except IncompleteBinFill as exc:
            e=exc.evidence
            reason=classify(e)
            failures.append({"requested_input":amount,"consumed_input":e["consumed_input"],
                "remaining_input":e["remaining_input"],"partial_output":e["partial_output"],
                "input_fee":e["input_fee"],"output_fee":e["output_fee"],"reason":reason,
                "consumed_bins":len(e["bins_traversed"])})
            # For exhausted positive inventory, the consumed amount and
            # actual per-bin cumulative inputs are exact candidate integers.
            # A subsequent independent quote must still consume every unit.
            if reason=="RETAINED_INVENTORY_EXHAUSTED" and e["partial_output"]>0:
                consumed=e["consumed_input"]
                proposals.extend((consumed,consumed-1,consumed//2))
                cumulative=0
                for step in e["bins_traversed"]:
                    cumulative+=step["gross_input_base_units"]
                    if step["output_base_units"]>0:
                        proposals.append(cumulative)
                        break
            elif reason=="FULL_INPUT_ZERO_OUTPUT":
                proposals.extend(n for n in (amount+1,amount*2,amount*4) if n<2**64)
        except ValueError as exc:
            failures.append({"requested_input":amount,"reason":"NATIVE_ARITHMETIC_REJECTED",
                "error":str(exc)[:180]})
    for n in dict.fromkeys(proposals):
        target(n)
        if len(targets)>=6:
            break
    return {"policy":POLICY,"anchor_attempts":len(anchors),"failures":failures,
        "targets":targets,"requoted_amounts":sorted(seen),
        "retained_window_only":True,"protocol_exact_verified":False,**SAFE}


def combine_targets(ordinary,trace,*,maximum=6):
    """Prefer measured consumed-input targets without discarding baseline endpoints."""
    if type(maximum) is not int or not 1<=maximum<=6:
        raise ValueError("invalid consumed-input target count")
    result=[];seen=set()
    for row in (*trace,*ordinary):
        n=row["input"]
        if n not in seen:
            result.append(row)
            seen.add(n)
        if len(result)>=maximum:
            break
    return result


def summarize(rows):
    counts=Counter()
    for r in rows:
        for leg in r.get("consumed_input_legs",[]):
            for f in leg["trace"]["failures"]:
                counts[(leg["bitmap_path_stop_reason"],f["reason"])]+=1
    return [{"bitmap_stop":a,"fill_reason":b,"anchor_samples":n}
            for (a,b),n in sorted(counts.items())]
