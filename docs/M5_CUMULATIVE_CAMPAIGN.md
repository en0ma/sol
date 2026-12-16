# M5 last independently audited cumulative economic campaign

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

## 2026-12-16 — Whirlpool zero-output crossing experiment (staging)

Promoted PR 1f49a2e exact-SHA five focused workflows green; primary 49730204191 pending behind 49712922465, whose initial 354 source attempts captured 334, all priced attempted, 238 complete, 220 costed, 96 unpriced, one modeled positive independently accepted. Continuation 1 running; not a terminal campaign. Official Orca whirlpools commit 044d08286c12eff1948b78f8cb692bb9e05ebdcd math/swap_math.rs and manager/swap_manager.rs independently accumulate consumed input+fee and output, then cross initialized ticks even if a step outputs zero. Implement explicit experimental scope for zero-output crossings and terminal dust after earlier output; retain positive total output, full input, authentic fixed-fee tick sequence, crossing bound and all existing liquidity validation. Memoization includes arithmetic policy. Full 3133-fixture experiment compares promoted DLMM+V6 baseline to combined policy, same-amount nonregression, uncached parity, new samples and positive ranks. No active primary policy change, no new recovered or signed acceptance claimed. Source liquidity gaps, adaptive fees, DAMM and PumpSwap remain. Batch below three-milestone scope; no live execution.

## 2026-12-16 — Correct replay ranking and add isolated DLMM order-fee experiment

Whirlpool experiment run 49736034024 failed all five windows at rank_positive after the pricing loop, because rows lacked net_profit_verified=False, original size grid and refinement metadata. Two dedicated arithmetic tests passed in each window and core 49736033761 passed 614 tests; no cumulative recovery result. Repair the row construction and validate rank inputs immediately per route; compare unchanged full positive ranks, not just new route IDs. Additional official DLMM SDK 1532e540db41ac405dbf4c5bb2ddfceaa1f98ff1 commons/src/quote.rs split_fee returns (0,0) if net input is zero, while swap_exact_in_quote_at_bin still accounts full trading fee in input consumption. Add separately scoped zero-net order fee policy with exact gross input and unchanged positive total-output gate, no fictitious fee allocation or order consumption, cache policy key and two adversarial tests. Replay both Orca and DLMM-order experiments independently versus promoted DLMM/V6 on all 3133 captured fixtures; rank metadata and positive rank strict; no combined recovery attribution, no new signed evidence or promotion until actual artifacts. Original 838 unpriced remains unchanged; fresh cumulative primary still in continuation 1. Below requested three-milestone scope; no live execution.

## 2026-12-16 — Retained dust experiments closed; DAMM official partial capacity sizing

Run 49738453521 all six jobs passed. Cumulative artifact 16972552645 extracted SHA256 dead22222331c128d20284778840c26186ae777f702a82ef727b38cf2b2f1474; both Whirlpool and DLMM order-fee experiments independently replayed 3133 fixtures, no lost/changed complete samples, unchanged four positive ranks, zero new complete samples/routes, 838 unpriced remains. No promotion or new signed evidence. Core 49738453383 614 tests. Separate primary 49712922465 now independently audited 1254/3235 attempted, 1164 captured/pricing attempted, 860 complete, 810 costed, 304 unpriced, 3/3 positive signed independently accepted, 1981 source remaining, zero unattempted captured pricing or positive signing. Window-1 evidence 16972816681 progress.json SHA256 350dfbf437f9cd4f9475b8ca0f9a8681d71ba5a42cb51cf498f41048bec0359e. Continuation 2 running, not terminal. New staged DAMM experiment calls official pinned SDK quote_partial_fill_in::get_quote, obtains gross consumed input (not gross minus fee-excluded amount_left), rechecks each size with exact-in SDK, forwards only verified full-input sizing targets to existing 2–6-hop range refinement. Partial outputs are explicitly ineligible for route quotes; original default unchanged. New uncredentialed SDK build reuses retained dependency lock; full retained replay checks all same-amount complete quotes, positive ranks, independent uncached parity. No new signed evidence until actual recovery, no live execution. Below requested three-milestone scope.

## 2026-12-16 — DAMM partial-capacity replay closed; authenticated Whirlpool sparse ranges

DAMM run 49743234386 all seven jobs passed, core 49743234302 614 tests. Cumulative artifact 16973971334 SHA256 76708344c7bb57af52483d7bb1d5e1f35780c360b216e5c077dffc0445e3768b: 3133 attempted, 2295 complete, 2157 costed, 838 unpriced, zero recovered or lost routes, no changed complete samples or positive ranks. No promotion. Fresh primary still continuation 2, previous independently audited prefix 1254/3235. Official Orca commit 044d08286c12eff1948b78f8cb692bb9e05ebdcd programs/whirlpool/src/util/sparse_swap.rs and state/zeroed_tick_array.rs use supplied absent canonical PDAs as zeroed tick ranges; current quote adapter previously stopped at first absent PDA. New scoped fallback revalidates original fixture, canonical ordered PDAs, present/absent partition and decoded present arrays, supplies model-only empty tick records (no fabricated account bytes), native fixed/adaptive arithmetic and bounded terminal price. Legacy successful results preserved by fallback only; cached native quote key includes scope. Full retained 3133 population comparison against promoted policy, same-amount native equality, uncached parity, strict rank checks and new complete samples. No new recovery or signing acceptance until evidence. No pool cap changes or live execution. Batch below mandatory three-milestone scope.

## 2026-12-16 — Separate fresh-context retry of the exact retained 838

Sparse Whirlpool run 49746073169 core 614 tests and two targeted tests passed; completed windows 0 and 4 cover 542 fixtures, 404 complete unchanged, zero new routes; other windows pending at inspection. Retained SDK full replay artifacts pin exact five window SHA256 values and 838 previously unpriced original candidate identities. New retry plan remaps original route IDs to local contiguous IDs, retains original source digests and slots, uses existing source prepare, official SDK pricing, isolated signed positive attempts and independent audit. Fresh source workflow is explicitly dispatch-gated to avoid parallel use of the active primary source RPC; automatic push validates the immutable backlog plan only. Require 838/838 source attempts, zero unattempted pricing/signing and distinct packets from original campaign; do not add refreshed outcomes to historical same-slot coverage. No new recovered routes or signatures claimed. Below milestone size; no live execution.

## 2026-12-16 — Whirlpool sparse recovery: two routes newly complete

Terminal 49746073169 all six jobs passed. Artifact 16974213396 SHA256 5c03d01b28f3cec255552f1e8f55a70af7372c17817fad1d6b5b3b66c8eeb1a8: 3133/3133 repriced, 2297 complete, 2159 costed, 836 experimental unpriced, zero lost/changed complete quotes, four unchanged positives. EC-00937 (2 hops, slot 481966808, 17 costed negative samples) and EC-02134 (3 hops, slot 482004792, nine costed negative samples). Pin window-1 and window-3 replay SHA256s and execute one-million-input nonpositive controls under both promoted DLMM and sparse Whirlpool scope. Independent source reprice, CPI/SPL/rollback and packet partition; no new signed success until actual artifacts. Fresh context retry still targets 838 promoted-baseline routes, distinct from experimental 836 pending signed parity. No active policy promotion, no live execution.
