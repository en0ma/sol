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

## 2026-12-16 — Signed Whirlpool sparse-range promotion

Retained run 49746073169 reproduced all 3133 captures with 2297 complete, 2159 costed, 836 unpriced, zero changed/lost complete quotes and four unchanged positive ranks. Signed run 49747688211 all five jobs passed, cumulative artifact 16976135046 SHA256 `cbc6a32ad780a6cc7928cedde62a5d3deec1e30ba8615d6327523cc277320508`: 2/2 accepted, 2/2 all-leg parity, four distinct packets, rollback and intermediate SPL accounting reconciled. EC-00937 slot 481966808, input 1000000 output 874675, modeled net -20792938, receipt SHA256 `65189f0de0fe8fb5cf31cd2581f45b1b1d6f9150e636ec3868afd57c4391cd38`; EC-02134 slot 482004792 input 1000000 output 969827, modeled net -70357, receipt SHA256 `a9abea0914b7dc81c5a5c70115c938e1d439c70e880be62afb4b2df83a73fb40`. No paid fees or live profit verified. Promote only sparse-range implementation and explicit policy binding through primary and all four continuations, independent audit and supplemental controls; terminal gate rejects mixed/missing sparse policy. Historical defaults unchanged; dust/DAMM experiments not promoted. Fresh 838 retry plan workflow 49747475564 passed plan only, capture remains gated; separate active primary 49712922465 continuation 2 running, audited prefix 1254/3235. New PR SHA regression pending. Batch below required milestone source-line scope; no live execution.

## 2026-12-16 — Opt-in deeper DLMM source capture for remaining 836

836 retry plan 49750190902 passed plan job only, artifact 16976421373; exact-SHA core 49750190888 passed. Promoted PR ea9d48a five focused workflows passed, primary 49749991631 queued. Earlier primary 49712922465 window 2 fresh-source 153233688777 completed 900/900 attempts, 823 captured, 77 blocked, 3740.587 sec, candidate exhausted. Cumulative raw source 2154/3235, 1081 unattempted; independently audited prefix remains 1254/3235 pending offline and independent audit. New experimental explicit twelve-array DLMM bitmap path retains 8 default, same-slot bitmap and PDA authentication, up to 840 bins, full input pricing only, exact ordered signed account audit. Retry uses only one-DLMM routes of 2–4 hops for widened preflight; original 100-key source limit and offline packet limits intact. Worker-local cache keys separate 8/12, no shared journal schema changes. No fresh RPC capture until dispatch, no recovered route or new signed parity claimed. Tests and plan CI pending. Below mandatory three-milestone scope.

## 2026-12-16 — Independent window two checkpoint; PumpSwap directional candidate recovery

Window 2 audit 153269628981 in primary 49712922465 passed. Artifact 16977911290 progress SHA256 c4c9dd9caf4bfaeccd75bc0069db74a29cf92d50073d7829926a00970e2b1dbe: cumulative 2154/3235 attempts, 1987 captured/pricing attempted, 167 capture blocked, 1496 complete, 1415 costed, 491 unpriced, four positive models all independently accepted; 1081 source remaining, zero unattempted pricing and positive signing. Window 3 source running. Separate 12-array staging 9c16e0b: 49753511727 four targeted tests and 836-route plan passed, core 49753511557 614 tests and retained queue regression 49753511498 passed. Actual extended fresh capture still not run. Pump official docs commit e244b35ba70864c029411e81ed1bbd4dee4d2926 FEE_PROGRAM_README calculateFeeTier returns first tier below floor; PUMP_SWAP_TRADE_V2 confirms unchanged directional pricing and quote-denominated fees. Scoped fallback only uses already selected/authenticated ordinary supported mode when unrelated input-deduction scenarios cannot fill, requires positive full-input directional model, no invented envelope bounds. Legacy successful models unchanged, cache policy distinct. Full 3133-retained replay against both promoted policies, 2297/2159 baseline and four positives, same-amount and uncached checks. No fresh source or signed recovery claimed. Below required three-milestone scope.

## 2026-12-16 — Fixed-fee Whirlpool zero-liquidity traversal experiment

PumpSwap directional run 49756672069 completed windows 0/2/4 (1398 captures, 1035 complete preserved, zero new or changed complete routes) at inspection; remaining windows and terminal gate pending. Core 49756672053 passed; three dedicated tests passed. Primary 49712922465 remains audited 2154/3235, 1987 captured/pricing attempted, 1496 complete, 1415 costed, 491 unpriced, four positive models independently accepted, zero unattempted pricing/signing, 1081 source remaining; window 3 fresh source running. Official Whirlpool commit 044d08286c12eff1948b78f8cb692bb9e05ebdcd swap_manager.rs and swap_math.rs compute zero input/output at zero liquidity and cross initialized ticks. New opt-in fixed-fee quote traversal permits zero active liquidity, crossing actual initialized ticks to restore liquidity, preserves crossing budget, rejects negative liquidity, missing range/terminal bound and nonpositive aggregate output, and keys quote cache by policy. Adaptive fee path unchanged. Full retained comparison against promoted DLMM and sparse policies, Pump fallback disabled in both arms, 2297 complete/2159 costed baseline and four unchanged positive ranks required. Actual route recovery and signed CPI/SPL/rollback parity unverified. Batch below required milestone scope. No live execution.
