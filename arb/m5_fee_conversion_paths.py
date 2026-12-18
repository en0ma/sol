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
LEGACY_DIVERSITY_POLICY = "DIRECT_EXTERNAL_TWO_LEG_DIVERSITY_V1"
TERMINAL_DIVERSITY_POLICY = "TERMINAL_ENTRY_DIRECTION_DIVERSITY_V2"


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

    def candidates(self, start_mint, route_legs, *, limit=3, diverse=False, terminal_diverse=False):
        """Rank a bounded sample, retaining full direct/two-hop candidate counts."""
        if (not isinstance(start_mint, str) or not start_mint
                or type(limit) is not int or not 1 <= limit <= 16
                or not isinstance(route_legs, list) or type(diverse) is not bool
                or type(terminal_diverse) is not bool or (terminal_diverse and not diverse)):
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

        def rank(path):
            return (len(path),sum(edge not in reused for edge in path),path)

        def edge_rank(edge):
            return (edge not in reused,edge)

        route_pools={edge[1] for edge in reused}
        external=None
        two_leg=None
        terminal_best={}
        entry_best={}

        def keep_best(index,key,path):
            old=index.get(key)
            if old is None or rank(path)<rank(old):
                index[key]=path

        def select_diverse(best):
            # The representatives cover each reachable terminal and entry
            # direction without materializing the complete Cartesian product.
            options=set(best)|set(terminal_best.values())|set(entry_best.values())
            if not best:
                return []
            selected=[best[0]]
            options.discard(best[0])
            endings={best[0][-1]};entries={best[0][0]}
            venues={best[0][-1][0]}
            hubs={best[0][0][3]}
            used_pools={e[1] for e in best[0]}
            while len(selected)<limit and options:
                def diversity_rank(path):
                    return (int(path[-1] in endings),int(path[0] in entries),
                        int(path[-1][0] in venues),int(path[0][3] in hubs),
                        sum(e[1] in used_pools for e in path),rank(path))
                chosen=min(options,key=diversity_rank)
                selected.append(chosen);options.remove(chosen)
                endings.add(chosen[-1]);entries.add(chosen[0]);venues.add(chosen[-1][0])
                hubs.add(chosen[0][3]);used_pools.update(e[1] for e in chosen)
            return selected

        def scan():
            nonlocal external,two_leg
            if start_mint == WSOL:
                return
            direct=self._pairs.get((WSOL,start_mint),())
            counts["direct"]=len(direct)
            if terminal_diverse:
                for edge in direct:
                    keep_best(terminal_best,edge,(edge,))
                    keep_best(entry_best,edge,(edge,))
            # For direct edges and each distinct intermediate hub, only
            # the first k per-side edges can participate in a global top-k
            # path. A worse edge has k strictly better substitutions with
            # the other edge fixed. Pool identities make those substitutions
            # valid: WSOL, hub and start are three distinct tokens.
            for edge in nsmallest(limit,direct,key=edge_rank):
                yield (edge,)
            if diverse:
                ext=min((edge for edge in direct if edge[1] not in route_pools),
                        key=edge_rank,default=None)
                if ext is not None:
                    external=(ext,)
            for hub in self._wsol_hubs:
                if hub==start_mint:
                    continue
                left=self._pairs[(WSOL,hub)]
                right=self._pairs.get((hub,start_mint),())
                if not right:
                    continue
                counts["two_leg"]+=len(left)*len(right)
                first=nsmallest(limit,left,key=edge_rank)
                last=nsmallest(limit,right,key=edge_rank)
                if terminal_diverse:
                    # Each terminal edge needs just the best possible entry;
                    # each entry needs just the best possible terminal edge.
                    # This is exact under the separable rank above.
                    for b in right:
                        keep_best(terminal_best,b,(first[0],b))
                    for a in left:
                        keep_best(entry_best,a,(a,last[0]))
                for a in first:
                    for b in last:
                        if a[1]==b[1]:
                            raise ValueError("fee conversion pool reused across distinct token pairs")
                        yield (a,b)
                if diverse:
                    best_pair=(first[0],last[0])
                    if two_leg is None or rank(best_pair)<rank(two_leg):
                        two_leg=best_pair
                    # The best path containing an external pool must have
                    # an external left or an external right edge. Search
                    # both exact minima, even outside the ordinary top k.
                    ext_left=min((a for a in left if a[1] not in route_pools),
                                 key=edge_rank,default=None)
                    ext_right=min((b for b in right if b[1] not in route_pools),
                                  key=edge_rank,default=None)
                    for path in ((ext_left,last[0]) if ext_left is not None else None,
                                 (first[0],ext_right) if ext_right is not None else None):
                        if path is not None and (external is None or rank(path)<rank(external)):
                            external=path
        best=nsmallest(limit,scan(),key=rank)
        if terminal_diverse:
            best=select_diverse(best)
        elif diverse and best:
            selected=[best[0]]
            for candidate in (external,two_leg,*best):
                if len(selected)==limit:
                    break
                if candidate is not None and candidate not in selected:
                    selected.append(candidate)
            best=sorted(selected,key=rank)
        count = counts["direct"] + counts["two_leg"]
        return {"status": "FEE_CONVERSION_TOPOLOGY_ONLY", "start_mint": start_mint,
                "source_inventory_pool_count": self.pool_count,
                "direct_candidate_count": counts["direct"],
                "two_leg_candidate_count": counts["two_leg"],
                "candidate_count": count, "candidate_sample_limit": limit,
                "candidate_sample_truncated": count > len(best),
                **({"sample_policy":TERMINAL_DIVERSITY_POLICY,
                    "candidate_terminal_direction_count":len(terminal_best),
                    "candidate_entry_direction_count":len(entry_best),
                    "sample_terminal_direction_count":len({p[-1] for p in best}),
                    "sample_entry_direction_count":len({p[0] for p in best})}
                   if terminal_diverse else
                   {"sample_policy":LEGACY_DIVERSITY_POLICY} if diverse else {}),
                "paths": [{"legs": [dict(zip(("venue", "pool", "input", "output"), edge))
                                     for edge in path],
                           "reused_route_directions": sum(edge in reused for edge in path)}
                          for path in best],
                "source_context_captured": False, "conversion_quoted": False,
                "net_profit_verified": False, **SAFE}
