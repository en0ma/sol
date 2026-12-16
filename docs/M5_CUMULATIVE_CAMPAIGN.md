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
