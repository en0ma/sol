"""Directed candidate paths for source-context fee conversion, never quotes.

Every admitted pool contributes both topological directions. A direction
must subsequently pass its own account capture; no reverse price is inferred.
"""
from collections import defaultdict
from heapq import nsmallest

WSOL = "So11111111111111111111111111111111111111112"
VENUES = frozenset(("orca", "raydium_cpmm", "raydium_clmm", "raydium_amm_v4",
                    "meteora_dlmm", "meteora_damm_v2", "pumpswap"))
SAFE = {"actionable": False, "broadcast": False, "live_execution_approved": False}


class FeeConversionIndex:
    def __init__(self, pools):
        if not isinstance(pools, list):
            raise ValueError("authenticated fee conversion pool inventory required")
        pairs = defaultdict(set)
        identities = {}
        for record in pools:
            if (not isinstance(record, dict) or record.get("verified") is not True
                    or record.get("venue") not in VENUES):
                raise ValueError("unverified fee conversion pool")
            venue, pool, mints = record["venue"], record.get("address"), record.get("mints")
            if (not isinstance(pool, str) or not pool or not isinstance(mints, list)
                    or len(mints) != 2 or any(not isinstance(m, str) or not m for m in mints)
                    or mints[0] == mints[1]):
                raise ValueError("invalid fee conversion pool identity")
            identity = (venue, tuple(sorted(mints)))
            if pool in identities and identities[pool] != identity:
                raise ValueError("conflicting authenticated fee conversion pool identity")
            identities[pool] = identity
            a, b = mints
            pairs[(a, b)].add((venue, pool, a, b))
            pairs[(b, a)].add((venue, pool, b, a))
        self._pairs = {pair: tuple(sorted(edges)) for pair, edges in pairs.items()}
        self._wsol_hubs = tuple(sorted(b for a, b in self._pairs if a == WSOL))
        self.pool_count = len(identities)

    def candidates(self, start_mint, route_legs, *, limit=3):
        """Rank a bounded sample, retaining full direct/two-hop candidate counts."""
        if (not isinstance(start_mint, str) or not start_mint
                or type(limit) is not int or not 1 <= limit <= 16
                or not isinstance(route_legs, list)):
            raise ValueError("invalid fee conversion candidate request")
        reused = set()
        for leg in route_legs:
            if not isinstance(leg, dict):
                raise ValueError("invalid signed-route direction")
            key = tuple(leg.get(k) for k in ("venue", "pool", "input", "output"))
            if (key[0] not in VENUES or any(not isinstance(k, str) or not k for k in key)
                    or key[2] == key[3] or key not in self._pairs.get(key[2:], ())):
                raise ValueError("signed-route direction absent from authenticated inventory")
            reused.add(key)
        counts = {"direct": 0, "two_leg": 0}

        def paths():
            if start_mint == WSOL:
                return
            for edge in self._pairs.get((WSOL, start_mint), ()):
                counts["direct"] += 1
                yield (edge,)
            for hub in self._wsol_hubs:
                if hub == start_mint:
                    continue
                for a in self._pairs[(WSOL, hub)]:
                    for b in self._pairs.get((hub, start_mint), ()):
                        if a[1] == b[1]:
                            continue
                        counts["two_leg"] += 1
                        yield (a, b)

        best = nsmallest(limit, paths(), key=lambda p: (len(p),
                          sum(edge not in reused for edge in p), p))
        count = counts["direct"] + counts["two_leg"]
        return {"status": "FEE_CONVERSION_TOPOLOGY_ONLY", "start_mint": start_mint,
                "source_inventory_pool_count": self.pool_count,
                "direct_candidate_count": counts["direct"],
                "two_leg_candidate_count": counts["two_leg"],
                "candidate_count": count, "candidate_sample_limit": limit,
                "candidate_sample_truncated": count > len(best),
                "paths": [{"legs": [dict(zip(("venue", "pool", "input", "output"), edge))
                                     for edge in path],
                           "reused_route_directions": sum(edge in reused for edge in path)}
                          for path in best],
                "source_context_captured": False, "conversion_quoted": False,
                "net_profit_verified": False, **SAFE}
