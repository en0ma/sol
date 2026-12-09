# Development handoff — en0ma/sol

Compacted 2026-12-09. [PR #1](https://github.com/en0ma/sol/pull/1) is open, `feat/surfpool-ci-validation` → `main`; implementation snapshot `c0f1de136d63e1ed28ef2b8c68b92708aeba62d7` (also staging/m5-account-lock-331). No merge or code change in this compaction.

**Read first:** [AGENTS.md](../AGENTS.md) (binding user directives), [milestone ledger](MILESTONE_EXECUTION_LEDGER.md) (acceptance), [roadmap](ROADMAP_AND_ARCHITECTURE.md) (architecture/decisions). Fetch current PR HEAD, exact-SHA Actions jobs and actual artifacts before engineering; never inherit a prior SHA's evidence.

**Immutable history:** [complete superseded handoff at c0f1de13](https://github.com/en0ma/sol/blob/c0f1de136d63e1ed28ef2b8c68b92708aeba62d7/docs/DEVELOPMENT_HANDOFF.md) preserves every original checkpoint, pool/fixture identity, numeric vector, hash, artifact ID, failure investigation and decision from Nov 28–Dec 1. [Pre-Nov-28 full history at beb37290](https://github.com/en0ma/sol/blob/beb372901f5fe6fdf2d2c59fee7e872559f0f480/docs/DEVELOPMENT_HANDOFF.md). Historical instructions to fix, stage, wait or promote old SHAs are superseded; use history for evidence, not as the current task queue.

## 1. Mission, constraints and delivery contract

M5: repeatable **seven-venue arbitrage research**, unrestricted fresh mint-agnostic discovery → authenticated state → connected distinct-pool closed 2–6-hop cycles → venue-native amount-aware integer pricing → comparable start-mint prospective economics → signed isolated Surfpool execution → independent wire/CPI/SPL/rollback acceptance. Report candidate, zero-result, rejected, unattempted and coverage populations. All three workstreams remain open: native pricing; authenticated multihop economics (especially 4–6); independent signed evidence. All seven venues have historical signed evidence, not universal current native parity.

- Active: Orca Whirlpool; Raydium CPMM, CLMM, AMM v4; Meteora DLMM, DAMM v2; PumpSwap. DBC separate research (six source sets/24 quotes, 28 user-SPL trials across seven pools, eight trials/two pools vault-audited, none fully promoted); legacy Orca Token Swap v1 archived/optional.
- **Research only.** Read-only upstream source; stop/disconnect before hydration and signing on separate localhost Surfpool. Never broadcast/sendTransaction, sign mainnet swaps, use funded wallets, invent accounts/liquidity/fees/receipts, persist newly discovered primary inventory or authorize paid RPC upgrades. Keep `actionable=false`, `broadcast=false`, `live_execution_approved=false`. No production deployment or live-profit claim.
- Bind canonical pool/program/owner/layout/mint/vault/authority, original account bytes and manifest/digests, source slot/Clock, hydrated readback, exact positive u64 inputs/outputs, wire/signatures/account roles, CPI/SPL intermediate consumption and deliberate final failure/rollback. Reject malformed, zero/overflow, bool/int aliasing, wrong-direction or unsupported evidence. RPC ≤100 accounts/request, packet ≤1232 bytes, CU ≤1.4M; respect actual runtime locks. ALT compression does not reduce locks; temporary offline ALT is not mainnet state.
- Source context floor ≠ exact bank or consensus-root attestation. Retain separate source and execution Clock; bracketed timestamp ≠ exact instruction-clock proof. Prefer reachable retained Clock, explicitly label +1-slot or later fallback; no rewind/backdating or mixing snapshots. Retry whole contextual capture only on permitted drift, never relax validation.
- Message fee estimate (often 5000 lamports) is not paid fee. WSOL alone is 1:1; other mints require independently source-bound directional conversion or unknown cost. Compare/rank within same starting mint; never sum unlike raw units, zero-fill costs, or certify profit from gross. Priority, rent/funding, borrow, tips and failure costs need evidence; hypothetical scenarios are not upper bounds.
- Ordinary engineering: audit current code/callers/CI/artifacts first, then implement all three streams together, reuse existing engines and push one coherent batch. Target three meaningful milestone commits **≥1000 new/substantively rewritten production lines each**, excluding tests/docs/generated/copied/filler/comments; measure, never pad. Below target = incomplete. Report per-venue × milestone status, actual qualifying deltas, integration, exact SHA/jobs/artifacts, unresolved gaps; distinguish implemented/mocked/source-authenticated/quoted/signed/independently accepted. Explicit docs-only requests are exceptions, not milestone advancement.

## 2. Current verified checkpoint (implementation c0f1de13)

Checked GitHub on 2026-12-09. All **6 PR workflows and 14 staging push workflows** at this exact SHA succeeded, completed Dec 2. PR primary all 21 jobs green; no active primary at this snapshot. These are workflow/job metadata and selected actual audit-log outputs, not a new independent artifact-byte audit or SVM replay. This docs commit does not rerun code tests.

| PR workflow | Run | Evidence |
|---|---|---|
| Core | [46893003156](https://github.com/en0ma/sol/actions/runs/46893003156) | 550 tests / 55 invocations (summed job log) |
| Primary three-hop + separate economics + 4–6 controls | [46893003022](https://github.com/en0ma/sol/actions/runs/46893003022) | 21/21 jobs passed |
| Graph-native signed | [46893003290](https://github.com/en0ma/sol/actions/runs/46893003290) | green |
| DLMM Clock parity | [46893003176](https://github.com/en0ma/sol/actions/runs/46893003176) | green |
| Source bridge scout | [46893002973](https://github.com/en0ma/sol/actions/runs/46893002973) | green |
| Blockzilla | [46893003010](https://github.com/en0ma/sol/actions/runs/46893003010) | green, 9 jobs |

Primary latest actual logs: 2246 authenticated pools; 140 captures/156 attempts; 50 uncaptured starts (8 attempted, 42 unattempted); **130/140** independent signed+rollback, 124 complete native models and terminal matches, 122 complete source cost models, 125 converted estimates/5 unknown, one positive gross, **zero positive estimated net**. Pre-sign grid 420 samples/276 complete/271 costed, zero positive. Supplemental fee 117 modeled/19 native-blocked/4 Clock-unavailable (all 140).

Separate economics: 3232 candidates; 236 capture attempts/226 captured/2996 unattempted, 1804.68s, two workers; 3129 samples/1999 complete/1951 costed; 190 complete routes (36 without complete model), 183 costed; zero positive modeled candidates and zero economic signing attempts. Independent audit rechecked all 226 captured plans/journal. Separate fresh nonpositive 4/5/6-hop coverage accepted 3/3; six packets. Cross-campaign disjoint partition **342** = 260 primary accepted +4 rejected retry +1 final reject +71 rejected prefix +6 coverage. No live/net profit verification.

Current primary artifacts (IDs under run 46893003022; use GitHub artifact links while retained):

| Artifact | ID |
|---|---:|
| Original inventory / source fixtures | 15625321040 / 15625600086 |
| Primary economics / pre-sign sizes / supplemental fees | 15626012350 / 15623914980 / 15627405086 |
| Economic source / offline report / independent audit | 15625200301 / 15626540413 / 15625462009 |
| Fresh long-hop audit / cross-campaign partition | 15626271467 / 15624054928 |
| Start-mint gaps / isolated recent audit | 15626397050 / 15625731231 |

Latest staged integration at same SHA:
- [Shadow smoke 46802001628](https://github.com/en0ma/sol/actions/runs/46802001628): 2/2 scans, six distinct attempted routes/no repeats; per scan 3/3 within 16-slot budget at quote, 1/3 at publication; 33 and 25 complete samples. Selected nonpositive four-hop EC-00002 slot476417683, WSOL 100000→94047, estimated net −10953; separate signed audit accepted rollback. Source 15568160190, series audit 15566983190, signed audit 15567756399. Not proof of continuous production throughput or positive live opportunity.
- [Archived #332 range 46802001878](https://github.com/en0ma/sol/actions/runs/46802001878): 583 original blocked samples/91 routes (DLMM424/CLMM56/Orca56/DAMM47); 34 additional complete samples/16 routes, zero previously wholly unpriced routes recovered, 3/3 independent signed controls, zero positive estimated net. DLMM 273 insufficient captured capacity/151 funded-bin zero output. Plan 15565679532, independent audit 15566941767. No fresh capture.
- All other same-SHA push workflows green, including #327/#329/#332 positive replays, historical grid, #327 long-hop, #329 PumpSwap and capacity, #331 footprint/dust/timestamp/range. Verify their individual artifacts before making specific new claims. REST Actions runs with head_sha/event=push exposes staging runs that PR-only enumeration misses.

## 3. Evidence worth retaining in working context

Historical positive-estimated-net evidence is **source-bound research**, not live profit, independent new opportunities on replay, paid fees or guaranteed net. Original detailed vectors/addresses/hashes and local Ed25519 checks remain in immutable history.

| Campaign | Key observation | Evidence |
|---|---|---|
| #327 | First independently accepted positive modeled-net control EC-00131 (USD1→RAY→USDC→USD1), slot475804423, 10000000→10037424, estimated net37079; optimized 9234375→9272071 net37351, both native/signed parity on contextual replay | [46428596952](https://github.com/en0ma/sol/actions/runs/46428596952), [46462315398](https://github.com/en0ma/sol/actions/runs/46462315398) |
| #329 | EC-00105 PumpSwap→DLMM exact Clock, slot475915260, 995312500→1007148618, modeled net11345370, original/replay signatures verified | [46526072556](https://github.com/en0ma/sol/actions/runs/46526072556) |
| #331 | 2234 pools, 131/140 accepted; separate two positive economic controls EC-00032 (568750000→572504514 net2353529) and EC-00094 (880573583→949623621 net67413987); exact Clock replay 2/2. Six-hop EC-00034 originally rejected 68 resolved keys, 672 bytes; later fitting selection separately accepted | [46540030543](https://github.com/en0ma/sol/actions/runs/46540030543), [46746574925](https://github.com/en0ma/sol/actions/runs/46746574925) |
| #332 | 2223 pools, 132/140 primary, zero primary positive net. Sole economic positive EC-00102 originally preparation-blocked, later exact Clock signed+rollback and independent native parity; 3162→243282, fee142984, net97136 in start base units; 41 keys/115419 CU/490 bytes | [46761767448](https://github.com/en0ma/sol/actions/runs/46761767448), [46799079196](https://github.com/en0ma/sol/actions/runs/46799079196) |

#332 EC-00102 slot476364937/Clock476364938 unix1796171763; DLMM→Orca→DLMM→DAMM, inputs3162/8/6/13546; receipt SHA256 af459d6118b3d3c18296c88ea62f96abfbcba28f7839f48bed43a074926ee6c0, audit15566585563. Hypothetical 127000 CU priority rates 0/1000/10000/100000/1000000 μlamports/CU net97136/93591/60897/−263280/−3236415. Original preparation error lacked diagnostic; timestamp activation likely, not established cause.

Other baselines: historical 42/42 ordered seven-venue two-leg interoperability [40142851937](https://github.com/en0ma/sol/actions/runs/40142851937); first graph four-hop [41343993592](https://github.com/en0ma/sol/actions/runs/41343993592) native mismatch/gross loss; independent nonpositive 4–6 coverage all seven venues/15 distinct pools/15 native leg matches [46465295556](https://github.com/en0ma/sol/actions/runs/46465295556). Historical rejected-control recovery #318 14/29, #321 10/23, #325 0/8, #326 0/7, #329 0/10; don't count historical replays as new source results. #315 invalid canonical filename regex and older missing-receipt regression were historical repairs, not current red CI. Blockzilla separate historical 32/32 multihop, 144/144 execution-clock native outputs in sampled controls, 4/4 pairs; not universal fee/curve parity. See archive for exact jobs and limitations.

## 4. Active architecture and implementation state

**Discovery/graph.** User removed 768-registry, 48/venue, 200-graph and post-decode verification-count ceilings. No fixed primary pool cap without approval. Historical registry is address hints, not live truth. Authenticate all eligible identities; keep full admitted/rejected/unqueried/unselected population and deadlines. Raydium default10 pages, Meteora8/venue (up to20); all-seven public index20min (1–60), source job240min. Reserve half index time for starts missing distinct-pool ≤6-hop cycles, second neighbors and both directions; remaining broad discovery. Parallel-edge/multi-source BFS shortest cycle categories ≠ all-length counts. Graph work budgets and 140 signed controls are not pool caps. Prior #314 2171 pools but only195 of1446 mints shortest cycle≤6; count actual connectivity, not raw inventory. Never promote hints by index label or symbol; canonical mint pubkeys are identity.

**Native pricing status and next checks.**

| Venue | Implemented / evidence-backed scope | Unfinished |
|---|---|---|
| DLMM | Authenticated directional internal/extension bitmap, ≤8 initialized arrays, gap/fee-reference ordering; integer MM→processed→open order fills, dynamic fee and source Clock capacity sizing; contextual ordinary timestamp/slot activation, V2 dust/V3 range probes | Largest blocker: 6036/6037/6039/3005, zero/singleton output, insufficient retained bin capacity, order/fee and array roles at real signed inputs; no fabricated depth |
| DAMM v2 | Pinned official SDK native models, source/exec Clock slot+time and contextual fee conversion | Native scheduler/fee collection/curve breadth, 6002/6003, activation and range; verify source vs execution, not rounding tweaks |
| Orca | Canonical sparse/null directional arrays, static/adaptive tick crossings and bounded terminal step, independent ABI roles | 6038, cliffs/depleted range, adaptive rounding and real sparse/missing-array parity |
| Raydium CLMM | Directional default/extension bitmap, native Q64 tick math, source dynamic fee groups and limit-order-only ticks | Actual signed dynamic/order crossing parity, 6022 dust and range |
| Raydium CPMM | Source configuration/liabilities/creator-fee integer rounding, native dust inverse targets | Fee modes/reserves and dust verification at actual inputs |
| Raydium AMM v4 | OpenOrders/market authority/PnL/reserve reconciliation, ceiling fee model | Runtime error30, reserves and source-fee reconciliation |
| PumpSwap | Source-selected directional fees, canonical/noncanonical WSOL, experimental authenticated creator-free non-WSOL flat mode integrated with separate parity accounting; real fee-recipient ATA preflight | Dynamic tier/mode, liabilities, missing recipient ATA, special flags and unknown runtime account footprint; no generic exactness |

Native models fail closed on unsupported modes. DLMM bounded target probes and V2/V3 dust/range refinement use existing venue engines, actual retained fees/Clock and measured native prefix inputs; accept only full complete positive-u64 chains, preserve old grids/policies and independent recomputation. No interpolation or invented liquidity. Historical replay matches only pinned digests and original policies; preserve common samples, separate new evidence, no retroactive rank promotion.

**Economic campaign.** Full authenticated graph, closed distinct-pool 2–6-hop research, exclude exact primary controls; WSOL/novel starts and interleaved lengths/venue/direction. Two bounded source workers/shared pacing (~0.5s), 1800s default source budget, independent contiguous capture journal; worker-local preflight reuse, final contextual bytes always fresh. Independent pricing/signing budgets (inspect current defaults); eight base sizes 10k/30k/100k/300k/1M/3M/10M/30M plus source-vault/decimal and versioned native refinement, 1% captured-vault heuristic not executable capacity. Primary grid requested/10, requested (100000), requested×10: only positive estimated message-fee net may replace baseline; separate fallback acceptance and original selected-size success. Rank ordinary positive costed complete models only; separate nonpositive 4/5/6 coverage and uncosted/acquisition research. Preserve rejection/partial model evidence.

Fee conversion counts authenticated one/two-leg WSOL→start topology, deterministic alternate paths including external pool, same contextual ≤100-key quote-only supplemental inventory with original/fee/combined manifests and identical overlaps; never hydrate fee-only accounts or inflate signing footprint. On transport failure discard combined response and retry original route; unknown stays unknown. Independently rederive native conversion including priority scenarios, no reciprocal or zero-cost assumptions; further alternate path coverage and sequential fee acquisition effects remain open.

**Signed/audit.** Generic 2–6-leg compiler, offline hydration and independent raw wire/signature/ABI/floor/CPI/SPL/rollback gate; record accepted, rejected retry, final rejected, rejected-prefix and preparation-blocked separately. Negative control must genuinely fail at intended instruction and restore balances. Contextual Clock replay uses isolated paused Surfpool absoluteSlotAt, exact readback, never sysvar fabrication. Footprint-aware selection prefers known fitting, then unknown, then oversized; ≤64 heuristic, no override. Preserve all eligible candidates; source-authenticated stable PumpSwap account derivation where possible. Reject and retain actual account-lock failures; audit signature partition across all campaigns and replay reservations.

**Continuous bridge.** `continuous_source_scanner --shadow-economics`: opt-in explicit source-backed local endpoint, unrestricted supplied authenticated hints, all-length graph, route/time budgets not pool cap, per-route inline contextual pricing and final publication freshness recheck; distinct source inventory/journal/fixture hashes. Candidate rotation by cumulative attempted count and canonical manifest digest; restart/population changes may repeat. Separate independently repriced series audit, then source-disconnected isolated selected control and independent signed audit. Hypothetical priority sensitivity, no production streaming/indexer, persistent registry, paid RPC authorization or M6 deployment.

**Blockzilla.** Separate bounded historical address-hint research, not RPC replacement/primary admission. Public HTTP403 → pinned Compact V2 native fallback `c8265ad3e61a36e8f8f2dee49020f6bb0f01f220`, locked SDK, uncredentialed native AES/SSE2. Reconcile finalized tx/block slot/index/signature/program/status; archive program dump lacks wire; authenticate writable hints via same source gate. Same-window direct control0/8 unavailable, no proven RPC savings.

## 5. Restart priorities and code map

1. Re-read binding docs; inspect current PR/branch and exact implementation-SHA jobs, source/metric/economic/coverage/partition artifacts. Preserve ongoing expensive campaigns; don't reset, cancel, promote or merge blindly. Confirm actual code vs history and largest end-to-end gap.
2. **Native:** reopen latest actual failures/blocked samples and source bytes, prioritize DLMM captured capacity/zero-output and direction/Clock/activation, then cross-venue gaps above. Use official pinned SDK/layout, exact integer native model and signed leg comparisons; never fit formulas to unexplained execution differences.
3. **Economics:** improve genuine connectivity, source coverage/throughput and complete/costed all-length models without pool cap; extend directional supplemental valuation, meaningful long-hop sizing, freshness/continuous rotation and source-backed candidate ranking. Measure unattempted/rejected/uncosted counts and quote vs publication slot lag; no stale opportunities counted as fresh.
4. **Signed:** integrate existing exact-source isolated runner, independent packet and rollback gates, real account footprint and separate 4–6-hop control coverage; audit all acceptance/rejection signatures. Preserve historical pinned evidence, separate primary/recent/graph/Blockzilla/economic/shadow campaigns. No independent SVM replay, paid network-fee evidence or consensus-root attestation established.
5. Batch all three production milestones per AGENTS; add adversarial and real-source regressions, measure qualifying lines, inspect exact-head results and artifacts. Prior full local checkout/tests blocked by DNS/solders; recheck rather than assume. All three milestone acceptance gates and 3×1000 scope remain incomplete. Keep ledger/roadmap authoritative, handoff short: replace stale checkpoint, append only material new evidence; link immutable history.

| Area | Reuse existing entry points (inspect signatures/callers) |
|---|---|
| Discovery | `arb/market_state_registry.py`, `connected_pool_discovery.py`, `onchain_pool_discovery.py`, Raydium/Meteora/index bridges, `m5_registry_capacity.py`, `m5_connectivity_discovery.py` |
| Graph & capture | `arb/opportunity_graph.py`, `registry_multihop_cycles.py`, `m5_three_hop_atomic_inventory.py`, `m5_primary_source_identity.py`, `m5_four_to_six_source_capture.py`, `source_snapshot_manifest.py` |
| Quotes & costs | `arb/fixture_all_venue_signed_quotes.py`, `m5_source_indicative_route_chain.py`, `venue_quote_contract.py`, venue-owned decoders, `meteora_dlmm_bitmap_path.py`, `m5_fee_conversion_{paths,source,audit}.py` |
| Economics & shadow | `arb/m5_economic_campaign.py`, `m5_signed_start_mint_economics.py`, `signed_route_resource_audit.py`, `offline_atomic_economic_gate.py`, `continuous_source_scanner.py` |
| Signing & audit | `arb/atomic_graph_coordinator.py`, `next_ten_signed_atomic_offline.py`, `m5_four_to_six_signed_handoff.py`, `m5_four_to_six_source_signed_acceptance.py`, `m5_independent_signed_wire_verifier.py`, `blockzilla_pair_evidence.py` |
| CI | `.github/workflows/` core-arbitrage-regression, m5-three-hop-atomic-inventory, m5-graph-native-signed, m5-dlmm-clock-parity-experiment, m5-start-mint-bridge-scout, blockzilla-historical-discovery; focused pinned replay and shadow workflows |
