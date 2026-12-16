"""Meteora DLMM single-bin research quote using authenticated Q64 bin price.

The caller must decode active-bin reserves and fee from the same actual
fork state. This is a bounded one-bin model, NOT a complete DLMM swap.
"""
from contextlib import contextmanager
from contextvars import ContextVar

Q=1<<64
DEN=1000000000
SDK_ZERO_OUTPUT_STEP_POLICY="DLMM_SDK_EXACT_IN_ACCUMULATE_ZERO_OUTPUT_STEPS_V1"
_zero_output_steps=ContextVar("dlmm_sdk_zero_output_steps",default=False)
SDK_ORDER_FEE_POLICY="DLMM_SDK_LIMIT_ORDER_FEE_ONLY_AND_CHECKED_FILL_V1"
_order_fee_scope=ContextVar("dlmm_sdk_order_fee_scope",default=False)


def active_sdk_order_fee_policy():
    return SDK_ORDER_FEE_POLICY if _order_fee_scope.get() else None


@contextmanager
def sdk_order_fee_scope(enabled=True):
    """Retained research opt-in; never change an archived quote by default."""
    if type(enabled) is not bool:
        raise ValueError("explicit DLMM SDK order fee policy required")
    token=_order_fee_scope.set(enabled)
    try:
        yield
    finally:
        _order_fee_scope.reset(token)


def active_dlmm_bin_policy():
    return SDK_ZERO_OUTPUT_STEP_POLICY if _zero_output_steps.get() else None


@contextmanager
def sdk_zero_output_step_scope(enabled=True):
    """Experimental native replay only; historical model defaults are unchanged.

    MeteoraAg/dlmm-sdk 1532e540db41ac405dbf4c5bb2ddfceaa1f98ff1,
    commons/src/quote.rs quote_exact_in accumulates every positive consumed
    input, even when the individual bin yields zero net output.
    """
    if type(enabled) is not bool:
        raise ValueError("explicit DLMM bin arithmetic scope required")
    token=_zero_output_steps.set(enabled)
    try:
        yield
    finally:
        _zero_output_steps.reset(token)


def quote_one_bin(*,amount_in,swap_x_for_y,price_q64,bin_x,bin_y,total_fee_rate,
                  active_bin_id,observed_bin_id):
    fields=(amount_in,price_q64,bin_x,bin_y,total_fee_rate,active_bin_id,observed_bin_id)
    if any(type(v)is not int for v in fields) or not 0<amount_in<2**64:
        raise ValueError("invalid integer DLMM input")
    if not 0<price_q64<1<<128 or bin_x<0 or bin_y<0 or not 0<=total_fee_rate<DEN:
        raise ValueError("invalid bin price/reserves/fee")
    if type(swap_x_for_y)is not bool or active_bin_id!=observed_bin_id:
        raise ValueError("swap direction or active bin not authenticated")
    fee=(amount_in*total_fee_rate+DEN-1)//DEN
    effective=amount_in-fee
    if effective<=0:raise ValueError("fees exhaust DLMM input")
    output=effective*price_q64//Q if swap_x_for_y else effective*Q//price_q64
    capacity=bin_y if swap_x_for_y else bin_x
    if output<=0 or output>=2**64 or output>capacity:
        raise ValueError("DLMM multi-bin traversal required; refusing partial quote")
    return {"amount_out":output,"fee_input_base_units":fee,
            "one_bin_only":True,"dynamic_fee_source_required":True,
            "protocol_exact_verified":False,"actionable":False,
            "live_execution_approved":False,"broadcast":False}

LIMIT_ORDER_FEE_SHARE_BPS=5000
BPS=10000
MAX_U64=(1<<64)-1


def source_bin_price_from_id(bin_id,bin_step):
    """SDK Q64.64 get_price_from_id for a zero stored order price."""
    if (type(bin_id) is not int or not -443636<=bin_id<=443636
            or type(bin_step) is not int or not 0<bin_step<10000):
        raise ValueError("invalid DLMM native bin id or step")
    if bin_id==0:
        return Q
    maximum=(1<<128)-1
    factor=maximum//(Q+(bin_step*Q)//10000)
    result=Q
    power=abs(bin_id)
    for bit in range(19):
        if power&(1<<bit):
            product=result*factor
            if product>maximum:
                raise ValueError("DLMM fixed point multiplication overflow")
            result=product>>64
        if bit<18:
            square=factor*factor
            if square>maximum:
                raise ValueError("DLMM fixed point square overflow")
            factor=square>>64
    if result==0:
        raise ValueError("DLMM fixed point price underflow")
    price=maximum//result if bin_id>0 else result
    if not 0<price<=maximum:
        raise ValueError("DLMM derived bin price out of range")
    return price


def matching_order_layers(bin_record,swap_x_for_y):
    """Return only the direction-matching original open/processed inventory."""
    opened=bin_record.get("open_order_amount")
    processed=bin_record.get("processed_order_remaining_amount")
    side=bin_record.get("limit_order_ask_side")
    if (type(opened) is not int or not 0<=opened<=MAX_U64
            or type(processed) is not int or not 0<=processed<=MAX_U64
            or type(side) is not int or not 0<=side<=255):
        raise ValueError("DLMM limit-order inventory absent or malformed")
    return (processed,opened) if bool(side)!=swap_x_for_y else (0,0)


def exact_input_liquidity_layer(amount,capacity,price,swap_x_for_y):
    """SDK get_amount_in rounding up; get_amount_out rounding down per layer."""
    if (any(type(v) is not int for v in (amount,capacity,price))
            or not 0<=amount<=MAX_U64 or not 0<=capacity<=MAX_U64
            or not 0<price<1<<128 or type(swap_x_for_y) is not bool):
        raise ValueError("DLMM liquidity layer integer fields invalid")
    if not capacity:
        return 0,0
    maximum_in=((capacity*Q+price-1)//price if swap_x_for_y
                else (capacity*price+Q-1)//Q)
    if not 0<maximum_in<=MAX_U64:
        raise ValueError("DLMM layer maximum input overflows u64")
    if amount>=maximum_in:
        return maximum_in,capacity
    output=amount*price//Q if swap_x_for_y else amount*Q//price
    if not 0<=output<capacity:
        raise ValueError("DLMM layer partial fill rounding mismatch")
    return amount,output


def output_fee_amount(gross_output, rate):
    """Round output-denominated trading fees up once per funded bin."""
    if (type(gross_output) is not int or not 0<=gross_output<=MAX_U64
            or type(rate) is not int or not 0<=rate<DEN):
        raise ValueError("invalid DLMM output fee amount or rate")
    return (gross_output*rate+DEN-1)//DEN


def sdk_order_fee_partition(trading_fee,mm_in,net_in,protocol_share):
    """Mirror pinned SDK quote.rs split_fee, including its zero-input branch.

    Trading fee and the fee attributed to LP/protocol are separate values.
    SDK returns (0,0) when total net input is zero, even when the rounded
    included input fee is positive. Do not invent an LP or order recipient.
    """
    if (any(type(n) is not int for n in (trading_fee,mm_in,net_in,protocol_share))
            or not 0<=trading_fee<=MAX_U64 or not 0<=mm_in<=net_in<=MAX_U64
            or not 0<=protocol_share<=BPS):
        raise ValueError("invalid DLMM fee partition")
    if not net_in or not trading_fee:
        return {"market_maker_trading_fee":0,"limit_order_trading_fee":0,
                "order_placer_fee":0,"protocol_fee":0,"user_fee":0,
                "unallocated_trading_fee":trading_fee}
    mm_fee=(trading_fee*mm_in+net_in-1)//net_in
    order_fee=trading_fee-mm_fee
    placer_fee=order_fee*LIMIT_ORDER_FEE_SHARE_BPS//BPS
    protocol_fee=order_fee-placer_fee+mm_fee*protocol_share//BPS
    user_fee=trading_fee-protocol_fee
    if not 0<=placer_fee<=order_fee<=trading_fee or not 0<=protocol_fee<=trading_fee:
        raise ValueError("DLMM fee partition arithmetic mismatch")
    return {"market_maker_trading_fee":mm_fee,"limit_order_trading_fee":order_fee,
            "order_placer_fee":placer_fee,"protocol_fee":protocol_fee,
            "user_fee":user_fee,"unallocated_trading_fee":0}


def quote_order_layers(*,amount_in,bin_record,swap_x_for_y,rate,fee_on_input,protocol_share):
    """SDK exact-input order: MM, processed remainder, then open orders.

    Apply trading fee once per bin, not once per liquidity layer. When
    the bin exhausts, recompute the included fee from consumed net input.
    Split the fee using the SDK's rounded MM share and LO placer share.
    Price must be present in source bytes; never manufacture order prices.
    """
    if (type(amount_in) is not int or not 0<amount_in<=MAX_U64
            or type(rate) is not int or not 0<=rate<DEN
            or type(fee_on_input) is not bool or type(swap_x_for_y) is not bool
            or type(protocol_share) is not int or not 0<=protocol_share<=BPS):
        raise ValueError("invalid DLMM limit-order quote inputs")
    price=bin_record["price_q64"]
    mm=bin_record["amount_y"] if swap_x_for_y else bin_record["amount_x"]
    processed,opened=matching_order_layers(bin_record,swap_x_for_y)
    if not processed and not opened:
        raise ValueError("DLMM matching order layers required")
    if type(mm) is not int or not 0<=mm<=MAX_U64:
        raise ValueError("DLMM MM liquidity outside u64")
    # SDK get_max_amount_out_with_limit_orders saturates aggregate capacity.
    # Each actual fill and accumulated output is checked separately; a large
    # unconsumed aggregate is not itself an overflow in the exact-in quote.
    if mm+processed+opened>MAX_U64 and not _order_fee_scope.get():
        raise ValueError("DLMM combined liquidity overflows u64")
    fee=(amount_in*rate+DEN-1)//DEN if fee_on_input else 0
    available=amount_in-fee
    left=available
    gross_out=0
    fills=[]
    for name,capacity in (("MARKET_MAKER",mm),("PROCESSED_LIMIT_ORDER",processed),
                          ("OPEN_LIMIT_ORDER",opened)):
        if not left:
            break
        used,out=exact_input_liquidity_layer(left,capacity,price,swap_x_for_y)
        left-=used
        gross_out+=out
        if gross_out>MAX_U64:
            raise ValueError("DLMM actual order-layer output overflows u64")
        if used:
            fills.append({"layer":name,"capacity_output_base_units":capacity,
                          "net_input_base_units":used,"gross_output_base_units":out,
                          "remaining_capacity_base_units":capacity-out})
    net_in=available-left
    if left:
        fee=(net_in*rate+DEN-rate-1)//(DEN-rate) if fee_on_input else 0
        used=net_in+fee
    else:
        used=amount_in
    output_fee=output_fee_amount(gross_out,rate) if not fee_on_input else 0
    got=gross_out-output_fee
    if not 0<used<=amount_in or not 0<=got<=MAX_U64 or fee+output_fee>MAX_U64:
        raise ValueError("DLMM order-layer amount or fee invalid")
    trading_fee=fee+output_fee
    mm_in=sum(f["net_input_base_units"] for f in fills if f["layer"]=="MARKET_MAKER")
    if _order_fee_scope.get():
        partition=sdk_order_fee_partition(trading_fee,mm_in,net_in,protocol_share)
        # Ordinary nonzero fills retain their historical evidence shape.
        if partition["unallocated_trading_fee"]==0:
            partition.pop("unallocated_trading_fee")
    else:
        if net_in:
            mm_fee=(trading_fee*mm_in+net_in-1)//net_in
            order_fee=trading_fee-mm_fee
            placer_fee=order_fee*LIMIT_ORDER_FEE_SHARE_BPS//BPS
            protocol_fee=order_fee-placer_fee+mm_fee*protocol_share//BPS
        else:
            mm_fee=order_fee=placer_fee=protocol_fee=0
            if trading_fee:
                raise ValueError("DLMM fee-only order layer has no allocation")
        partition={"market_maker_trading_fee":mm_fee,"limit_order_trading_fee":order_fee,
                   "order_placer_fee":placer_fee,"protocol_fee":protocol_fee,
                   "user_fee":trading_fee-protocol_fee}
    if sum(f["net_input_base_units"] for f in fills)!=used-fee:
        raise ValueError("DLMM order-layer input continuity differs")
    return {"gross_input_base_units":used,"fee_input_base_units":fee,
        "gross_output_base_units":gross_out,"fee_output_base_units":output_fee,
        "output_base_units":got,"liquidity_layers":fills,
        "order_liquidity_consumed":any(f["layer"]!="MARKET_MAKER" for f in fills),
        "fee_split":{"denomination":"INPUT" if fee_on_input else "OUTPUT",
            **partition}}


class IncompleteBinFill(ValueError):
    """Actual integer trace from the authenticated walk; never a completed quote."""
    def __init__(self, *, requested, remaining, output, fees, output_fees, consumed, fee_on_input):
        super().__init__("DLMM bin inventory cannot fill bounded exact input/output")
        self.evidence={"requested_input":requested,"consumed_input":requested-remaining,
            "remaining_input":remaining,"partial_output":output,
            "input_fee":fees,"output_fee":output_fees,"fee_on_input":fee_on_input,
            "bins_traversed":consumed,"exact_input_filled":False,
            "protocol_exact_verified":False,"actionable":False,
            "broadcast":False,"live_execution_approved":False}
        if (not 0<=remaining<=requested or not 0<=output<2**64
                or not 0<=fees<2**64 or not 0<=output_fees<2**64
                or sum(s["gross_input_base_units"] for s in consumed)!=requested-remaining
                or sum(s["output_base_units"] for s in consumed)!=output
                or sum(s["fee_input_base_units"] for s in consumed)!=fees
                or sum(s["fee_output_base_units"] for s in consumed)!=output_fees):
            raise ValueError("DLMM incomplete fill trace arithmetic differs")


def quote_bins(*,amount_in,swap_x_for_y,bins,total_fee_rate,max_bins=32,fee_on_input=True,
               limit_order_support=False,model_limit_orders=False,protocol_share=None,
               source_bin_step=None,source_bin_range=None,retain_incomplete=False):
    """Price a bounded sequence of externally decoded DLMM bins.

    Bins MUST be provided in directional walk order by a source-authenticated
    bin-array decoder. Fee charged independently per consumed input per bin;
    output liquidity capacity is enforced at every step. Refuse partial fills,
    crossed unsupported fee regimes, or exhausted arrays.
    """
    if type(retain_incomplete) is not bool:
        raise ValueError("explicit DLMM incomplete trace policy required")
    if type(amount_in)is not int or not 0<amount_in<2**64:
        raise ValueError("DLMM positive integer input required")
    if type(swap_x_for_y)is not bool or type(total_fee_rate)is not int or not 0<=total_fee_rate<DEN:
        raise ValueError("DLMM direction or fee invalid")
    from arb.meteora_dlmm_bitmap_path import MAX_BITMAP_BINS
    if not isinstance(bins,list) or not 1<=len(bins)<=max_bins<=MAX_BITMAP_BINS:
        raise ValueError("DLMM bounded bins missing")
    if type(fee_on_input) is not bool or type(limit_order_support) is not bool:
        raise ValueError("explicit DLMM fee denomination required")
    if (type(model_limit_orders) is not bool or (model_limit_orders and
            (not limit_order_support or type(protocol_share) is not int or not 0<=protocol_share<=BPS))):
        raise ValueError("DLMM order-layer pricing requires authenticated mode and protocol share")
    if source_bin_step is not None:
        if (not model_limit_orders or type(source_bin_step) is not int or not 0<source_bin_step<10000
                or not isinstance(source_bin_range,(tuple,list)) or len(source_bin_range)!=2
                or any(type(v) is not int for v in source_bin_range)
                or not -443636<=source_bin_range[0]<=source_bin_range[1]<=443636):
            raise ValueError("DLMM derived order price requires authenticated source bin range")
    elif source_bin_range is not None:
        raise ValueError("DLMM source bin range requires explicit bin step")
    remaining=amount_in
    output=fees=output_fees=0
    order_liquidity_consumed=False
    consumed=[]
    prior=None
    for b in bins:
        if not isinstance(b,dict) or any(type(b.get(k))is not int for k in
                ("bin_id","price_q64","amount_x","amount_y")):
            raise ValueError("DLMM decoded bin missing integer fields")
        idx=b["bin_id"]
        if prior is not None and (idx>=prior if swap_x_for_y else idx<=prior):
            raise ValueError("DLMM bin walk direction invalid")
        prior=idx
        # Dynamic fees may evolve between bin crossings. When independently
        # decoded per-bin rates are available, use each rather than assuming
        # the initial active-bin fee remains valid throughout traversal.
        rate=b.get("effective_fee_rate",total_fee_rate)
        if type(rate)is not int or not 0<=rate<DEN:
            raise ValueError("DLMM invalid per-bin effective fee rate")
        capacity=b["amount_y"] if swap_x_for_y else b["amount_x"]
        price=b["price_q64"]
        if min(b["amount_x"],b["amount_y"])<0 or max(b["amount_x"],b["amount_y"])>=2**64:
            raise ValueError("invalid authenticated bin inventory")
        orders=0
        if limit_order_support:
            orders=sum(matching_order_layers(b,swap_x_for_y))
        derived_price=None
        if orders and model_limit_orders and price==0 and source_bin_step is not None:
            if b["amount_x"] or b["amount_y"] or not source_bin_range[0]<=idx<=source_bin_range[1]:
                raise ValueError("DLMM zero-price order bin contradicts source inventory or range")
            derived_price=source_bin_price_from_id(idx,source_bin_step)
            price=derived_price
            b={**b,"price_q64":price}
        if orders and model_limit_orders:
            # Preserve existing MM-only evidence when the input fits inside
            # that layer; otherwise use the SDK's per-layer rounding.
            if not 0<price<1<<128:
                raise ValueError("invalid funded DLMM order price")
            net=(remaining-(remaining*rate+DEN-1)//DEN if fee_on_input else remaining)
            mm_max=((capacity*Q+price-1)//price if swap_x_for_y
                    else (capacity*price+Q-1)//Q)
            gross_mm_max=mm_max+((mm_max*rate+DEN-rate-1)//(DEN-rate) if fee_on_input else 0)
            if not capacity or net>mm_max or remaining>gross_mm_max:
                step=quote_order_layers(amount_in=remaining,bin_record=b,
                    swap_x_for_y=swap_x_for_y,rate=rate,fee_on_input=fee_on_input,
                    protocol_share=protocol_share)
                used=step["gross_input_base_units"]
                remaining-=used
                output+=step["output_base_units"]
                fees+=step["fee_input_base_units"]
                output_fees+=step["fee_output_base_units"]
                uses_orders=step["order_liquidity_consumed"]
                order_liquidity_consumed|=uses_orders
                if not uses_orders:
                    # Fee-only steps consumed no order liquidity. Preserve
                    # the SDK's explicit nonallocation without labeling them
                    # as matching order fills.
                    keep_fee_only=(_order_fee_scope.get() and
                                   step["fee_split"].get("unallocated_trading_fee",0)>0)
                    step={k:v for k,v in step.items() if k not in
                          (("liquidity_layers","order_liquidity_consumed") if keep_fee_only else
                           ("liquidity_layers","fee_split","order_liquidity_consumed"))}
                consumed.append({"bin_id":idx,"effective_fee_rate":rate,**step,
                    **({"source_stored_price_q64":0,"derived_price_q64":derived_price,
                        "price_derivation":"SDK_BIN_ID_AND_SOURCE_BIN_STEP_Q64"}
                       if derived_price is not None else {})})
                if not remaining:
                    break
                continue
        if not capacity:
            if orders:
                raise ValueError("DLMM matching limit-order liquidity requires separate native model")
            continue
        if not 0<price<1<<128:
            raise ValueError("invalid funded DLMM bin price")
        # SDK Bin::get_amount_in(..., Rounding::Up), then compute_fee
        # on the net capacity using denominator DEN-rate. Floor-output
        # binary search is NOT equivalent: it can leave dust in a bin
        # or overconsume input on a price plateau.
        net_capacity=((capacity*Q+price-1)//price if swap_x_for_y
                      else (capacity*price+Q-1)//Q)
        # The current SDK OnlyY collection mode charges on gross Y output
        # for X->Y, not on X input. Drain MM capacity before deducting
        # output fee, and never add fees denominated in unlike tokens.
        if fee_on_input:
            capacity_fee=(net_capacity*rate+(DEN-rate)-1)//(DEN-rate)
            gross_capacity=net_capacity+capacity_fee
            if remaining>=gross_capacity:
                used=gross_capacity
                fee=capacity_fee
                gross_out=capacity
            else:
                used=remaining
                fee=(used*rate+DEN-1)//DEN
                net=used-fee
                gross_out=min(capacity,net*price//Q if swap_x_for_y else net*Q//price)
            output_fee=0
        else:
            used=min(remaining,net_capacity)
            fee=0
            gross_out=(capacity if used==net_capacity else
                min(capacity,used*price//Q if swap_x_for_y else used*Q//price))
            output_fee=output_fee_amount(gross_out,rate)
        got=gross_out-output_fee
        if (not 0<used<=remaining or not 0<=fee<=used
                or not 0<=output_fee<=gross_out<=capacity):
            raise ValueError("invalid DLMM capacity input or fee")
        if got<=0 and not _zero_output_steps.get():
            raise ValueError("DLMM input cannot produce positive output in funded bin")
        # The SDK exact-in loop consumes the bin's actual gross input and
        # accumulates output/fee independently. A fully fee-rounded bin
        # or final dust step may have zero net output. Do not skip its
        # input, fabricate output, or continue if all input was consumed.
        # The existing terminal positive-output/full-fill gate still applies.
        remaining-=used;output+=got;fees+=fee;output_fees+=output_fee
        consumed.append({"bin_id":idx,"gross_input_base_units":used,
                         "fee_input_base_units":fee,"output_base_units":got,
                         "gross_output_base_units":gross_out,
                         "fee_output_base_units":output_fee,
                         "effective_fee_rate":rate})
        if remaining==0:break
        if orders:
            raise ValueError("DLMM matching limit-order liquidity requires separate native model")
    if remaining or not 0<output<2**64 or not 0<=fees<2**64 or not 0<=output_fees<2**64:
        if retain_incomplete and 0<=output<2**64 and 0<=fees<2**64 and 0<=output_fees<2**64:
            raise IncompleteBinFill(requested=amount_in,remaining=remaining,output=output,
                fees=fees,output_fees=output_fees,consumed=consumed,fee_on_input=fee_on_input)
        raise ValueError("DLMM bin inventory cannot fill bounded exact input/output")
    return {"amount_out":output,"fee_input_base_units":fees,
            "fee_output_base_units":output_fees,"fee_on_input":fee_on_input,
            "liquidity_scope":"MARKET_MAKER_AND_MATCHING_LIMIT_ORDERS" if order_liquidity_consumed else "MARKET_MAKER_BINS_ONLY",
            **({"limit_order_liquidity_modeled":True} if order_liquidity_consumed else {}),
            "bins_traversed":consumed,"exact_input_filled":True,
            "protocol_exact_verified":False,"actionable":False,
            "live_execution_approved":False,"broadcast":False}
