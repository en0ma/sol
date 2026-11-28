"""Connectivity-first public index research; hints never substitute for source proof."""
from collections import Counter, defaultdict, deque
from time import monotonic

SAFE = {"actionable": False, "broadcast": False, "live_execution_approved": False}


def topology(entries):
    """Exact shortest distinct-pool cycle length up to six, ignoring direction liquidity."""
    adj = defaultdict(set)
    pairs = Counter()
    degree = Counter()
    seen = {}
    for p in entries:
        a, b = p["mints"]
        address, venue = p["address"], p["venue"]
        if not all(isinstance(k, str) and k for k in (a,b,address,venue)) or a == b:
            raise ValueError("invalid connectivity pool identity")
        identity = (venue, tuple(sorted((a,b))))
        if address in seen:
            if seen[address] != identity:
                raise ValueError("conflicting connectivity pool identity")
            continue
        seen[address] = identity
        pairs[identity[1]] += 1
        adj[a].add(b); adj[b].add(a)
        degree[a] += 1; degree[b] += 1
    lengths = {}
    for mint, neighbors in adj.items():
        if any(pairs[tuple(sorted((mint,n)))] > 1 for n in neighbors):
            lengths[mint] = 2
            continue
        if len(neighbors) < 2:
            continue
        # Multi-source BFS with the starting vertex removed. A collision
        # between distinct first-edge branches closes a simple cycle.
        roots = {n:n for n in neighbors}
        distance = {n:1 for n in neighbors}
        queue = deque(sorted(neighbors))
        best = 7
        while queue:
            u = queue.popleft()
            d = distance[u]
            for v in adj[u]:
                if v == mint:
                    continue
                if v in roots:
                    if roots[v] != roots[u]:
                        best = min(best, d + distance[v] + 1)
                elif d < 3:
                    roots[v] = roots[u]
                    distance[v] = d + 1
                    queue.append(v)
            if best == 3:
                break
        if best <= 6:
            lengths[mint] = best
    return adj, degree, lengths


def summarize(entries):
    adj, degree, lengths = topology(entries)
    return {"distinct_mints":len(adj), "single_pool_mints":sum(n==1 for n in degree.values()),
            "single_neighbor_mints":sum(len(n)==1 for n in adj.values()),
            "shortest_cycle_length_counts":{str(k):v for k,v in sorted(Counter(lengths.values()).items())},
            "cycle_start_mints":sorted(lengths), "no_cycle_within_six_mints":sorted(set(adj)-set(lengths)),
            "topology_only":True, **SAFE}


def target_order(entries):
    adj, degree, lengths = topology(entries)
    # A leaf connected to a hub has many existing two-edge paths; a new
    # peer can close one of them. Never infer that a proposed edge exists.
    return sorted(set(adj)-set(lengths), key=lambda m:(degree[m]!=1,
        -sum(len(adj[n])-1 for n in adj[m]), degree[m], m))


def campaign(entries, *, deadline, query, authenticate, now=monotonic):
    """Time-budgeted discovery for unconnected mints; verify every returned address attempted.

    Input registry entries are only topology hints until the later full probe.
    Query metadata may prioritize discovery but cannot determine source identity.
    A deadline may leave indexed addresses unattempted; retain those explicitly.
    """
    before = summarize(entries)
    targets = target_order(entries)
    known = {p["address"] for p in entries}
    known_mints = {m for p in entries for m in p["mints"]}
    seen = set(known)
    added, queries, errors, pending = [], [], [], []
    stop = "TARGETS_EXHAUSTED"
    for mint in targets:
        if now() >= deadline:
            stop = "TIME_BUDGET_REACHED"
            break
        record = {"mint":mint,"listed":0,"attempted":0,"verified":0}
        queries.append(record)
        try:
            candidates = query(mint, known_mints)
            if not isinstance(candidates,list):
                raise ValueError("invalid token index response")
            addresses = list(dict.fromkeys(c["address"] for c in candidates))
            if any(not isinstance(a,str) or not a for a in addresses):
                raise ValueError("invalid indexed pool address")
        except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
            errors.append({"mint":mint,"stage":"INDEX","error_class":type(exc).__name__})
            if getattr(exc,"code",None) in (401,403,429):
                stop = "INDEX_UNAVAILABLE_OR_RATE_LIMITED"
                break
            continue
        record["listed"] = len(addresses)
        for i,address in enumerate(addresses):
            if address in seen:
                continue
            if now() >= deadline:
                pending.extend(a for a in addresses[i:] if a not in seen)
                stop = "TIME_BUDGET_REACHED"
                break
            seen.add(address)
            record["attempted"] += 1
            try:
                p = authenticate(address)
                if p is None:
                    continue
                if (p.get("address")!=address or p.get("verified") is not True
                        or type(p.get("slot")) is not int or p["slot"]<0
                        or not isinstance(p.get("mints"),list) or len(p["mints"])!=2
                        or p["mints"][0]==p["mints"][1]):
                    raise ValueError("unverified connectivity pool response")
                # Keep every verified identity, even if the index mislabeled its
                # token or it does not close the intended cycle.
                added.append({"venue":p["venue"],"address":address,"mints":p["mints"],
                              "source_verified_slot":p["slot"],"source_verified_only":True})
                known_mints.update(p["mints"])
                record["verified"] += 1
            except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:
                errors.append({"mint":mint,"address":address,"stage":"SOURCE","error_class":type(exc).__name__})
                msg=str(exc).lower()
                if "429" in msg or "rate limit" in msg or "too many requests" in msg:
                    pending.extend(a for a in addresses[i+1:] if a not in seen)
                    stop="SOURCE_RATE_LIMITED"
                    break
        if stop!="TARGETS_EXHAUSTED":
            break
    after = summarize(entries+added)
    return {"status":"CONNECTIVITY_INDEX_RESEARCH_ONLY","stop_reason":stop,
            "target_mints":targets,"queried_mints":queries,"unqueried_mints":targets[len(queries):],
            "indexed_addresses_not_attempted":sorted(set(pending)),"errors":errors,
            "source_verified_new_pools":added,"before_hint_topology":before,"after_hint_topology":after,
            "additional_hint_cycle_starts":sorted(set(after["cycle_start_mints"])-set(before["cycle_start_mints"])),
            "pool_count_limit":None,"global_enumeration_exhaustive":False, **SAFE}
