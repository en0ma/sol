# M5 independently audited cumulative economic campaigns

## Fresh audited cost recovery — 2026-12-20

[Run 50598630651](https://github.com/en0ma/sol/actions/runs/50598630651), production
SHA `15f3650f01af0e319021006d687ccd2a252555b4`, rechecked sixteen original costed
watch variants and attempted eight separate native recovery variants. Recovery
captured seven, produced 68 complete native / 41 costed samples, and added four
unique start variants in four genuinely new directed cycles. Three captured
variants remained uncosted and one was capture-blocked; 169 original recovery
variants remain unattempted. The expanded catalog is **2,576 variants / 2,454
cycles**, not 2,580 or eight new cycles. Baseline campaign observations below
are unchanged; refreshing or repricing a route is not new topology.

Excluding newly costed cycles from the original native priority queue leaves
172 variants / 167 cycles. One unattempted starting rotation shares a newly
costed cycle; that variant has not gained its own cost evidence. It moves out
of the no-costed-representative priority group without inflating costed counts.

Source artifacts: 17355380741; isolated 17355093001; independent 17355033292;
expanded catalog 17354789378. All were downloaded and reaudited locally. The
sixteen watch captures met the unchanged quote-time freshness limit; fifteen
currently yielded complete costed models (161 samples), one retained a DLMM
dynamic-fee/parity guard. Three separate nonpositive 4/5/6-hop controls passed
signed CPI/SPL/rollback and exact native leg parity with six current-run packets.
No positive model, positive signing or paid profit was established; all safety
flags remain false. Whole-population refresh remains incomplete.

## Topology uniqueness correction — 2026-12-19

Campaign row hashes include metadata and cannot establish route uniqueness
across campaigns. The previously reported non-overlapping union was incorrect.
Reconciliation of the actual ordered venue/pool/input/output legs gives:

| Capability | Raw campaign observations | Unique start variants | Unique directed cycles |
|---|---:|---:|---:|
| Complete native model | 2,765 | 2,762 | 2,621 |
| Costed model, baseline | 2,572 | 2,570 | 2,450 |

Cyclic rotations share one cycle identity while preserving separate start-asset
variants and denominations. Reverse directions and changed pools remain distinct.
Repeated captures, amounts and IDs never create new variants or cycles.

Reopening source artifact 17283375237 from run 50423404968 through the existing
independent native audit yields nine costed route observations of two start
variants previously lacking cost evidence. Both cycles were already represented.
The built catalog therefore has **2,572 costed start variants / 2,450 cycles**;
unique-cycle growth is **zero**, not two. The separate recovery queue contains
177 native variants in 171 cycles with no costed variant and is not admitted
as costed growth. Retained evidence is historical and all current-cost/trading
approval flags remain false.

## Latest verified populations — checked 2026-12-19

These are historical source/model observations suitable for standing-watchlist
admission, not a claim that their old prices remain fresh or profitable.

| Campaign | Attempted | Captured | Complete native routes | Costed routes | Independent signed acceptance |
|---|---:|---:|---:|---:|---:|
| Primary 49845862508 | 3,305 | 3,044 | 2,255 | 2,100 | 14 |
| Replacement 49967516033 | 656 | 617 | 510 | 472 | 0 |
| Summed observations | 3,961 | 3,661 | **2,765** | **2,572** | 14 |

Primary terminal [artifact 17075229605](https://github.com/en0ma/sol/actions/runs/49845862508/artifacts/17075229605)
has extracted JSON SHA-256
`1aff369cba99e196bf5b9e4f12aa4aef83715c182bd77e5d771237dd499f2b26`.
Replacement independent [artifact 17079788617](https://github.com/en0ma/sol/actions/runs/49967516033/artifacts/17079788617)
contains replacement-terminal.json with SHA-256
`0b8a778398448d2ec89978aaa3ba455b409e198536dbce57fa407d2cda3c8c46`.
These are campaign row counts. Topology-based uniqueness is corrected above;
row digests alone do not prove cross-campaign uniqueness.
Both campaigns exhausted source, captured pricing and eligible positive signing
work. The primary's 28 audited packets belong to 14 candidate attempts.

At campaign-row level, 193 complete modeled observations lacked modeled costs.
The baseline topology union has 192 native start variants without cost evidence;
two have since gained cost evidence through the retained targeted epochs. Another 896
captured observations lacked a complete native model at the sampled sizes, and 300
failed source capture. All can retain explicit capability/retry status, but those
failure categories must not be counted as complete working models. Historical
complete models still require fresh source, supported sizes, fee valuation and
candidate-specific isolated execution checks before action. A negative current
quote does not remove a route from the standing watchlist.

## Earlier retained baseline

**Historical baseline — completed 2026-12-16.** This is not the current workflow's fresh result. The original 30-minute source window and four continuation windows used one immutable candidate queue. Use the current workflow's `economic-terminal-coverage` job and its `m5-economic-queue-terminal-coverage` artifact for new campaign results.

| Metric | Count |
|---|---:|
| Sampled / attempted candidates | 3,254 / 3,254 |
| Captured / capture blocked | 3,133 / 121 |
| Pricing attempted | 3,133 |
| Complete native / costed | 2,291 / 2,153 |
| Captured without complete native model | **842** |
| Positive modeled / signing attempted / independently accepted | 4 / 4 / 3 |
| Unattempted source / pricing / positive signing | **0 / 0 / 0** |

| Window | Attempted | Captured | Remaining |
|---|---:|---:|---:|
| Initial | 231 | 222 | 3,023 |
| 1 | 900 | 872 | 2,123 |
| 2 | 900 | 856 | 1,223 |
| 3 | 900 | 863 | 323 |
| 4 | 323 | 320 | 0 |

| Hops | Sampled | Captured | Complete | Costed | Unpriced |
|---|---:|---:|---:|---:|---:|
| 2 | 506 | 487 | 391 | 339 | 96 |
| 3 | 673 | 643 | 512 | 482 | 131 |
| 4 | 812 | 783 | 599 | 573 | 184 |
| 5 | 798 | 769 | 526 | 514 | 243 |
| 6 | 465 | 451 | 263 | 245 | 188 |

Evidence: [original primary run](https://github.com/en0ma/sol/actions/runs/49576845841), [continuation run](https://github.com/en0ma/sol/actions/runs/49647340786), [terminal audit job](https://github.com/en0ma/sol/actions/runs/49647340786/job/153095692639), [terminal artifact](https://github.com/en0ma/sol/actions/runs/49647340786/artifacts/16955142338).

Extracted terminal JSON SHA-256: `2359e4be06407f360aeb2e119c81551b1259796922d5c1d24cc40f08c8e50813`.

Next priority: recover entirely unpriced routes, especially DLMM directional liquidity and dynamic fees; 9,505 blocked DLMM size samples were recorded (samples, not distinct routes). Preserve zero unattempted candidates across the cumulative queue. No live execution, paid fees, exhaustive graph coverage or verified live profitability is claimed.

### Retained recovery results

[Run 49713488219](https://github.com/en0ma/sol/actions/runs/49713488219) independently recomputed all 842 historical unpriced routes: V6 recovered 0, V7 recovered 0, 842 remain. 775 exhausted the V7 probe budget and 67 lacked usable prefix/bound. [Cumulative artifact](https://github.com/en0ma/sol/actions/runs/49713488219/artifacts/16959759390). These are historical replay results, not a new source campaign. Do not promote V7 based on green CI alone.

## 2026-12-16 — SDK zero-net-bin replay: four recovered routes

Run 49715637118 all six jobs success, artifact16962760320 extracted JSON SHA2560ca26447f6ce118d37de956bff48afafe80ac84def13aeed1db1940925fa6972. 842/842 attempted; V6/V7 zero, scoped SDK correction four complete/costed, 838 remain, 34 complete sizes all negative modeled net. EC-01705 (3 DLMM legs, slot481989896, input6 output1 net-1073), EC-03047 (3 hops slot482029542), EC-03219 (4 hops slot482033310), EC-03234 (5 hops slot482033508); last three each 11 complete sizes. No positive or signed acceptance yet. Original 2291/3133 immutable; incremental retained 2295/3133 modeled only, not full population nonregression. Added digest-bound offline signed replay of all four recovered controls using separate forks and existing independent CPI/SPL/rollback/parity auditor; original queue packets excluded. Preserve V7 negative evidence, do not promote until signed/native parity and full-population nonregression verified. Current PR primary source still running. Batch incomplete against 3x1000 mandate; no new venue formula or live execution.

## 2026-12-16 — Four independently accepted SDK recovery controls and full retained gate

Run 49717045095 all five jobs succeeded, cumulative artifact 16962852440 extracted SHA256 9228d86b2a6d1db2f45ffbf21b30fb945e63c145ef88a8335d17d04d04e4f2fd; 4/4 accepted, 4/4 all-leg native parity, eight new packets distinct from original six. Independent audits 16962551922 and 16961757049; EC-01705 input6→1 net-1073 receipt a66c79c39f9b4a298649445b1e0b7b7ae8e9a3236a45c8f9c564d69bb1b95b30; EC-03047 input100000→76851 net-35847 receipt 7a305c5f063219409ab47d7b7e38699a729c156d8420936e1bbd81a8e6138aa6; EC-03219 input100000→96128 net-16570 receipt 9186863c21f7956930e71a3c5a95808c100c142966ccdfb34b6f961e493d5703; EC-03234 input100000→93262 net-19436 receipt 4b031a3bfdca8d8e5186bc7d204d97ec53e299097268077b2e4cac9056032144. Raw units per route start mint, not cross-mint comparisons. Repeat 842-route replay 49717045000 again four recovered, core 49717045006 612 tests. New explicit dlmm_bin_policy parameter scopes offline pricing/signing and independent audit, persisted and checked by continuation, memoization key includes policy, historical default unchanged. Full 3133 fixture gate reopens original window policy (initial V3, continuation V6), compares corrected V6 with historical and V6 complete samples, checks cache-independent results, identifies new positive models requiring separate signing and preserves original 3254/3254 queue; no promotion if nonregression or positive signing coverage fails. Current primary PR source job still running; stage only until gate completes. This is integration and regression work, not new fee-model arithmetic, below 3x1000 source lines. No live execution.

## 2026-12-16 — Full SDK replay: no lost routes, adaptive grid gate failed

Run 49722965867 reattempted all 3133 captured fixtures, reproduced every historical plan, 2295 complete and 2157 costed, zero lost routes/costed/positive routes, four recovered controls preserved, no new positive. Cumulative artifact 16965905039 SHA256 782f45fa97debeb70391f7282246acb6a19fcaefbf359ea12e20bce9d1e3d20e. Gate failed for EC-00559, EC-00921, EC-01425, EC-02158 because V6 complete sample equality compared adaptive grids directly; all historical complete amounts were already independently repriced with zero losses or changes. Nine V6 amount differences (4375;73750000;4750000,5477225,6500000,8250000,9781250,1253906250;6659440) require explicit same-amount comparison. Correct gate to reprice omitted V6 complete amounts rather than treating omitted probe as changed quote, retain separate adaptive omission evidence, fail on actual changes/losses and unattempted new positives. No promotion before new exact-SHA gate. No new native formula or signing result.

## 2026-12-16 — SDK DLMM policy promotion

Corrected full gate run 49726390021 at d55d426 passed all six jobs, core 49726390061 614 tests. Cumulative artifact 16967086261 extracted SHA256 bebd9d5ed6f818e5552299d6ecae8b2d79614c6c4b052e74e45776e0bc564af9. 3133/3133 replayed, 2295 complete (73.25%), 2157 costed, 838 unpriced, zero lost or changed complete amounts or costed routes, all historical plans reproduced, 28 omitted historical amounts and nine omitted V6 amounts explicitly repriced, four unchanged positives, zero new positives. Four recovered controls independently accepted with exact all-leg parity and eight distinct packets (49717045095). Promote explicit SDK zero-output-step arithmetic to initial offline pricing/signing and all four fresh continuation windows; supplemental signed controls and independent audits inherit parent report policy. Terminal audit checks expected policy uniformly across all completed windows and preserves old schema for historical replay. Legacy resume remains opt-in absent policy. No V7 sizing activation. Primary concurrency cancel-in-progress false; previous run 49712922465 continues at old SHA, new run queued independently. No fresh cumulative outcome yet. Next work target 838 remaining, particularly actual source directional liquidity, DAMM and PumpSwap fee models. No live execution. Integration batch below three-milestone scope.

## 2026-12-16 — Signed Whirlpool sparse-range promotion

Retained run 49746073169 reproduced all 3133 captures with 2297 complete, 2159 costed, 836 unpriced, zero changed/lost complete quotes and four unchanged positive ranks. Signed run 49747688211 all five jobs passed, cumulative artifact 16976135046 SHA256 `cbc6a32ad780a6cc7928cedde62a5d3deec1e30ba8615d6327523cc277320508`: 2/2 accepted, 2/2 all-leg parity, four distinct packets, rollback and intermediate SPL accounting reconciled. EC-00937 slot 481966808, input 1000000 output 874675, modeled net -20792938, receipt SHA256 `65189f0de0fe8fb5cf31cd2581f45b1b1d6f9150e636ec3868afd57c4391cd38`; EC-02134 slot 482004792 input 1000000 output 969827, modeled net -70357, receipt SHA256 `a9abea0914b7dc81c5a5c70115c938e1d439c70e880be62afb4b2df83a73fb40`. No paid fees or live profit verified. Promote only sparse-range implementation and explicit policy binding through primary and all four continuations, independent audit and supplemental controls; terminal gate rejects mixed/missing sparse policy. Historical defaults unchanged; dust/DAMM experiments not promoted. Fresh 838 retry plan workflow 49747475564 passed plan only, capture remains gated; separate active primary 49712922465 continuation 2 running, audited prefix 1254/3235. New PR SHA regression pending. Batch below required milestone source-line scope; no live execution.

## 2026-12-16 — Opt-in deeper DLMM source capture for remaining 836

836 retry plan 49750190902 passed plan job only, artifact 16976421373; exact-SHA core 49750190888 passed. Promoted PR ea9d48a five focused workflows passed, primary 49749991631 queued. Earlier primary 49712922465 window 2 fresh-source 153233688777 completed 900/900 attempts, 823 captured, 77 blocked, 3740.587 sec, candidate exhausted. Cumulative raw source 2154/3235, 1081 unattempted; independently audited prefix remains 1254/3235 pending offline and independent audit. New experimental explicit twelve-array DLMM bitmap path retains 8 default, same-slot bitmap and PDA authentication, up to 840 bins, full input pricing only, exact ordered signed account audit. Retry uses only one-DLMM routes of 2–4 hops for widened preflight; original 100-key source limit and offline packet limits intact. Worker-local cache keys separate 8/12, no shared journal schema changes. No fresh RPC capture until dispatch, no recovered route or new signed parity claimed. Tests and plan CI pending. Below mandatory three-milestone scope.

## 2026-12-16 — Primary terminal coverage complete; independent fresh retry activation

Primary 49712922465 at 6dc470e all 35 jobs passed, terminal job 153327188539 artifact 16985900079 SHA256 `757e20f96e0885a93d96590c4408b00483489a775037894fc147e3cbb11079a2`: 3235/3235 attempts, 2965 captures, 270 capture blocked (268 DLMM directional bitmap empty, 2 CLMM), 2965 pricing attempted, 2220 complete, 2118 costed, 745 unpriced; 7 positive models, 7 attempted and independently accepted, 14 distinct packets. All three unattempted counts zero. By hop 2/3/4/5/6: complete 391/498/593/493/245; unpriced 101/131/169/215/129; accepted 3/2/2/0/0. Fresh campaign at older SHA; does not attest newer promoted pricing. Queued 49730204191 and 49749991631 canceled before jobs (not canceled by agent); promoted focused checks pass. Pump fallback 49756672069 artifact 16979893239 SHA b80f959061192dc0ae412ae6566f9ee364c8a551f655fa0a33e8fe77fb07280a and fixed-fee Whirlpool zero liquidity 49758414565 artifact 16981245648 SHA fabf7e4d67efb11c0bb53c235a4510c9f8ed6a1abb0aaa8425f057946ba080a2 both full 3133/3133, 2297 complete, 2159 costed, 836 unpriced, zero recovered/lost/changed, four identical positive ranks. Not promoted. Shared preflight fresh 49753511485 audit artifact 16986435199: 24 attempted, 21 captured, 14 complete native, cached/uncached parity; not extended array proof. Actual retained 836 fresh recapture now explicitly enabled on active retry branch after pinned terminal digest and active-run API gate; use only two promoted native policies and opt-in 12-array capture, preserve original source/packet partitions, reject collision against new primary packets too. New context outcomes do not overwrite either historical campaign. No new retry outcome or signed acceptance claimed.

## 2026-12-16 — Latest primary same-slot promoted policy replay

836-route fresh recapture 49775784000 at e3a0bc7: plan job 153345911948 and source-gate step passed, fresh contextual capture 153346123364 in progress; core 49775783928 passed. No new source outcome claimed. Separate offline replay applies only the two promoted signed-validated native pricing policies to all 2965 latest primary captures from 49712922465, preserving 3235-candidate terminal proof 16985900079, including 745 originally unpriced captures. Bind initial report/audit SHA256 and all four continuation terminal window digests, exact source journal, route ID, slot, manifest and size grid. Reproduce original V6 economics, compare cached/uncached models and every old complete amount (including omitted adaptive sizes), preserve 7 original positive ranks. New recovered candidates retain exact source identity and sample amounts for subsequent independent signed verification; no automatic increase of original terminal signed counts. No fresh RPC usage in this replay. Source recapture and latest primary remain distinct. Implementation scope below required three-milestone threshold.


## 2026-12-16 — Initial fresh primary window and refreshed replacement topology hints

Primary 49845862508 at 97a6881 source-preparation 153591552458 passed: 2206 authenticated pools, 3305 immutable economic candidates, 342 attempted, 307 captured, 35 blocked, 2963 unattempted in initial window. Queue artifact 17033388036, source inventory raw SHA256 3f2ba6b6adeae943432a35fe4d91b62651e5ee46cfbd95505877a0a271e7fd2a; initial offline work active, no terminal coverage claim. Separate 656 replacement queue 49869162000 independently rebuilt; fee portfolio 49871757937 156 tests passed, fresh capture still blocked by primary terminal. DAMM official boundary replay 49870126469 799/799 attempted, 646 exact-input targets, no new recoveries. New union of 2202 older and 2206 current authenticated pool identities: 2087 shared, 119 current-only, 115 historical-only, 2321 total topology hints, no identity conflicts or overlapping slot regression. Three replacement routes overlap new primary sampled queue, 65 contain historical-only legs. Neither queue is filtered; each replacement requires new contextual capture. Union is not a single source snapshot, pricing/fee paths remain subject to original reauthentication and 100-key budget. Staged exact-SHA validation pending. No live trade or broadcast.

