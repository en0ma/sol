"""Directed candidate paths for source-context fee conversion, never quotes.

Every admitted pool contributes both topological directions. A direction
must subsequently pass its own account capture; no reverse price is inferred.
"""
from collections import defaultdict
from heapq import nsmallest
from hashlib import sha256
from itertools import zip_longest
import json

WSOL = "So11111111111111111111111111111111111111112"
VENUES = frozenset(("orca", "raydium_cpmm", "raydium_clmm", "raydium_amm_v4",
                    "meteora_dlmm", "meteora_damm_v2", "pumpswap"))
SAFE = {"actionable": False, "broadcast": False, "live_execution_approved": False}
LEGACY_DIVERSITY_POLICY = "DIRECT_EXTERNAL_TWO_LEG_DIVERSITY_V1"
TERMINAL_DIVERSITY_POLICY = "TERMINAL_ENTRY_DIRECTION_DIVERSITY_V2"
TERMINAL_PAGE_POLICY = "TERMINAL_DIRECTION_REPRESENTATIVE_PAGES_V1"
ENTRY_ROTATION_POLICY = "TERMINAL_PAGES_WITH_VENUE_BALANCED_ENTRY_ROTATION_V1"


def balanced_entries(edges,reused):
    """Interleave venues without excluding any authenticated pool direction."""
    groups=defaultdict(list)
    for edge in sorted(edges,key=lambda e:(e not in reused,e)):
        groups[edge[0]].append(edge)
    return tuple(edge for row in zip_longest(*(groups[v] for v in sorted(groups)))
                 for edge in row if edge is not None)


def validate_entry_rotation(plan):
    requested=plan.get("entry_rotation_requested")
    hubs=plan.get("entry_rotation_hubs")
    if (type(requested) is not int or requested<0 or not isinstance(hubs,list)
            or plan.get("sample_policy")!=ENTRY_ROTATION_POLICY):
        raise ValueError("invalid fee entry rotation metadata")
    expected={p["legs"][0]["output"] for p in plan["paths"] if len(p["legs"])==2}
    names=[]
    for hub in hubs:
        if not isinstance(hub,dict):
            raise ValueError("invalid fee entry rotation hub")
        count=hub.get("entry_direction_count")
        checksum=hub.get("ordered_entry_inventory_sha256")
        if (not isinstance(hub.get("mint"),str) or not hub["mint"]
                or type(count) is not int or count<1
                or type(hub.get("entry_venue_count")) is not int
                or not 1<=hub["entry_venue_count"]<=min(count,len(VENUES))
                or type(hub.get("rotation_offset")) is not int
                or hub["rotation_offset"]!=requested%count
                or not isinstance(checksum,str) or len(checksum)!=64
                or any(c not in "0123456789abcdef" for c in checksum)):
            raise ValueError("fee entry rotation hub coverage differs")
        names.append(hub["mint"])
    if names!=sorted(expected):
        raise ValueError("fee entry rotation hub partition differs")


def terminal_page_size(plan):
    """Validate bounded page coverage without claiming all path combinations."""
    keys=("candidate_count","candidate_sample_limit","candidate_terminal_direction_count",
          "terminal_page_requested","terminal_page_index","terminal_page_count",
          "terminal_schedule_path_count","terminal_page_start","terminal_page_stop")
    if any(type(plan.get(k)) is not int or plan[k]<0 for k in keys):
        raise ValueError("invalid terminal page metadata")
    limit=plan["candidate_sample_limit"]
    schedule=max(plan["candidate_terminal_direction_count"],min(limit,plan["candidate_count"]))
    if not 1<=limit<=16 or plan["candidate_terminal_direction_count"]>plan["candidate_count"]:
        raise ValueError("invalid terminal page size")
    count=max(1,(schedule+limit-1)//limit)
    index=plan["terminal_page_requested"]%count
    start=index*limit
    stop=min(start+limit,schedule)
    if (plan["terminal_schedule_path_count"]!=schedule or plan["terminal_page_count"]!=count
            or plan["terminal_page_index"]!=index or plan["terminal_page_start"]!=start
            or plan["terminal_page_stop"]!=stop):
        raise ValueError("terminal page coverage differs")
    return stop-start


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

    def candidates(self, start_mint, route_legs, *, limit=3, diverse=False, terminal_diverse=False,
                   terminal_page=None,entry_rotation=None):
        """Rank a bounded sample, retaining full direct/two-hop candidate counts."""
        if (not isinstance(start_mint, str) or not start_mint
                or type(limit) is not int or not 1 <= limit <= 16
                or not isinstance(route_legs, list) or type(diverse) is not bool
                or type(terminal_diverse) is not bool or (terminal_diverse and not diverse)):
            raise ValueError("invalid fee conversion candidate request")
        if terminal_page is not None and (type(terminal_page) is not int
                or terminal_page < 0 or not terminal_diverse):
            raise ValueError("fee terminal page requires explicit terminal diversity")
        if entry_rotation is not None and (type(entry_rotation) is not int or entry_rotation<0
                or terminal_page is None):
            raise ValueError("fee entry rotation requires explicit terminal paging")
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

        def select_diverse(best,length):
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
            while len(selected)<length and options:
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
            best=select_diverse(best,max(limit,len(terminal_best)) if terminal_page is not None else limit)
        elif diverse and best:
            selected=[best[0]]
            for candidate in (external,two_leg,*best):
                if len(selected)==limit:
                    break
                if candidate is not None and candidate not in selected:
                    selected.append(candidate)
            best=sorted(selected,key=rank)
        count = counts["direct"] + counts["two_leg"]
        page_metadata={}
        if terminal_page is not None:
            schedule_count=len(best)
            page_count=max(1,(schedule_count+limit-1)//limit)
            page=terminal_page%page_count
            start=page*limit
            best=best[start:start+limit]
            page_metadata={"terminal_page_requested":terminal_page,"terminal_page_index":page,
                "terminal_page_count":page_count,"terminal_schedule_path_count":schedule_count,
                "terminal_page_start":start,"terminal_page_stop":start+len(best)}
        if entry_rotation is not None:
            menus={hub:balanced_entries(self._pairs[(WSOL,hub)],reused)
                   for hub in sorted({path[0][3] for path in best if len(path)==2})}
            positions={hub:{edge:i for i,edge in enumerate(edges)} for hub,edges in menus.items()}
            best=[(menus[path[0][3]][(positions[path[0][3]][path[0]]+entry_rotation)
                    %len(menus[path[0][3]])],path[1]) if len(path)==2 else path for path in best]
            page_metadata.update(entry_rotation_requested=entry_rotation,entry_rotation_hubs=[{
                "mint":hub,"entry_direction_count":len(edges),
                "entry_venue_count":len({e[0] for e in edges}),
                "rotation_offset":entry_rotation%len(edges),
                "ordered_entry_inventory_sha256":sha256(json.dumps(edges,separators=(",",":")).encode()).hexdigest()}
                for hub,edges in menus.items()])
        return {"status": "FEE_CONVERSION_TOPOLOGY_ONLY", "start_mint": start_mint,
                "source_inventory_pool_count": self.pool_count,
                "direct_candidate_count": counts["direct"],
                "two_leg_candidate_count": counts["two_leg"],
                "candidate_count": count, "candidate_sample_limit": limit,
                "candidate_sample_truncated": count > len(best),
                **({"sample_policy":ENTRY_ROTATION_POLICY if entry_rotation is not None else
                    TERMINAL_PAGE_POLICY if terminal_page is not None else TERMINAL_DIVERSITY_POLICY,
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
                "net_profit_verified": False, **page_metadata, **SAFE}

