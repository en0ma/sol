"""Pure integer traversal of authenticated DLMM internal and extension masks.

The caller authenticates account bytes and decodes the active array index.
This module selects initialized array indexes, not executable liquidity.
"""


from contextlib import contextmanager
from contextvars import ContextVar

_depth_scope=ContextVar("dlmm_research_quote_depth",default=None)


def active_research_array_cap():
    return _depth_scope.get()


@contextmanager
def research_array_cap_scope(cap=None):
    """Restrict quote inventory without changing authenticated source bytes."""
    if cap is not None and (type(cap) is not int or cap != 8):
        raise ValueError("only the eight-array research cap is supported")
    token=_depth_scope.set(cap)
    try:
        yield
    finally:
        _depth_scope.reset(token)


def research_array_limit(authenticated_limit):
    if not valid_bitmap_budget(authenticated_limit):
        raise ValueError("invalid authenticated array limit")
    cap=active_research_array_cap()
    return authenticated_limit if cap is None else min(authenticated_limit,cap)


DEFAULT_BITMAP_ARRAY_BUDGET=8
EXTENDED_BITMAP_ARRAY_BUDGET=12
MAX_BITMAP_BINS=70*EXTENDED_BITMAP_ARRAY_BUDGET
EXTENDED_BITMAP_POLICY="DLMM_AUTHENTICATED_TWELVE_ARRAY_FRESH_CAPTURE_V1"


def valid_bitmap_budget(value):
    return type(value) is int and (1<=value<=DEFAULT_BITMAP_ARRAY_BUDGET or value==EXTENDED_BITMAP_ARRAY_BUDGET)


def select_initialized_indexes(internal, positive, negative, *, active_index,
                               input_is_x, max_arrays=8):
    if (type(internal) is not int or not 0 <= internal < (1 << 1024)
            or (positive is None) != (negative is None)
            or any(type(mask) is not int or not 0 <= mask < (1 << 6144)
                   for mask in (positive, negative) if mask is not None)
            or type(active_index) is not int or type(input_is_x) is not bool
            or not valid_bitmap_budget(max_arrays)):
        raise ValueError("invalid DLMM bitmap path inputs")
    low, high = (-6656, 6655) if positive is not None else (-512, 511)
    if not low <= active_index <= high:
        raise ValueError("DLMM active index outside authenticated bitmap coverage")
    # The negative extension stores -513 at bit zero and -6656 at bit 6143.
    # Each region is traversed in signed-index order, independent of how the
    # protocol encodes its bit offsets.
    regions = [(-512, 511, internal, False)]
    if positive is not None:
        regions = [(-6656, -513, negative, True), *regions,
                   (512, 6655, positive, False)]
    if input_is_x:
        regions.reverse()
    indexes = []
    for first, last, mask, reversed_bits in regions:
        lo = first if input_is_x else max(first, active_index)
        hi = min(last, active_index) if input_is_x else last
        if lo > hi or not mask:
            continue
        if reversed_bits:
            bit_lo, bit_hi = last - hi, last - lo
        else:
            bit_lo, bit_hi = lo - first, hi - first
        mask &= ((1 << (bit_hi + 1)) - 1) ^ ((1 << bit_lo) - 1)
        # Select only set bits. Reading one extra bit establishes truncation
        # without scanning thousands of empty or unused positions.
        descending_bits = input_is_x != reversed_bits
        while mask:
            if len(indexes) == max_arrays:
                return indexes, [low, high], "ARRAY_ACCOUNT_BUDGET"
            bit = (mask.bit_length() - 1 if descending_bits
                   else (mask & -mask).bit_length() - 1)
            indexes.append(last - bit if reversed_bits else first + bit)
            mask ^= 1 << bit
    if not indexes:
        raise ValueError("no initialized DLMM array in authenticated direction")
    return indexes, [low, high], "BITMAP_COVERAGE_END"
