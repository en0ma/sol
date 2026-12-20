# Sol — Agreed architecture, acceptance criteria and milestone roadmap

## Freshness window and genuine costed-cycle admission — 2026-12-20

Verified in run 50598630651 at production SHA `15f3650`: all sixteen watch
captures met the existing quote budget (max/median lag 9/4 slots versus 20/12
before), and four native recovery variants gained genuine cost evidence in
four new directed cycles. Expanded historical capability is 2,576 start variants /
2,454 cycles. Three current nonpositive 4/5/6-hop controls passed independent
signed CPI/SPL, native leg parity and rollback; zero positive opportunities or
recovery signing attempts were found. See the ledger for receipts and artifacts.
The full population was not refreshed; one watch variant remained native-model
blocked, three recovery captures remained uncosted and one recovery capture failed.
All remain eligible for future observations rather than being silently removed.

Slow full executable capture now precedes preliminary account selection and the
final route/fee/Clock read. Final state cannot regress behind the observed slots
of preceding upstream reads. Full program bytes remain freshly fetched; neither
program-slot consensus attestation nor code/state same-bank identity is claimed.
Existing native decoders and amount-aware quote arithmetic are reused unchanged.

Preliminary cofetching now includes each pool header with its decoded companion
set, preserving the synchronized account response required by venue-owned vault
authentication. Discovery headers are invalidated before those bundles load.
Groups preserve complete reference sets within 100 accounts. Unsupported oversized
sets use ordinary venue reads; there is no new discovered-pool ceiling. Final
route state is still one new contextual response, never a stitched cache result.

`m5_refresh_epoch refresh --read-upstream` applies the existing restricted HTTPS
read scope and native scanner to an explicit target queue. The 177 native recovery
variants remain uncosted admission targets. `m5_costed_watchlist extend` and
`audit-extension` independently reopen their epochs, validate source bindings and
integer fee/net arithmetic, and publish a topology-deduplicated expanded catalog.
Failed/unknown current costs cannot borrow historical estimates. Cyclic starting
rotations can add variants without adding cycles. Negative costed results remain
eligible. The standing session's immutable original catalog is not overwritten;
the expanded artifact is input to a subsequent watch session.

Recovery simulation reuses the existing isolated epoch runner. Independent audit
requires every captured recovery source to be repriced and checks packet uniqueness
against watch positives and separate 4/5/6-hop nonpositive controls. Source quotes,
offline positive selection and accepted signed receipts remain distinct counts.
An expanded catalog is historical capability, never a current execution quote.

Acceptance run: sixteen canonical costed variants over two invocations plus eight
native recovery variants, with unchanged slot/age limits and independent source,
catalog and signed checks. Zero genuine growth is a valid observed outcome; queue
construction or an attempted refresh must not inflate route counts. The remaining
2,556 original costed variants and 169 original native recovery variants remain
unattempted by this bounded run. Whole-population final-state sharing, steady operation and
fresh profitable-candidate acceptance remain open. Simulation only.

## Staged wider batched-watch prefix and immutable refresh contract — 2026-12-20

The next batched workflow run is configured for two eight-epoch invocations with
two catalog variants per epoch: a bounded 32-variant prefix. This is a staged CI
contract, not an observed source, pricing, signing, profitability or throughput
result. The independent job derives the expected attempted and unattempted counts
from that same contract and continues to require source provenance, current native
model evidence and all existing isolated checks.

Each persistent watch directory records its capture/pricing/freshness and batch
configuration. A later invocation must use the identical contract, and the audit
rejects any epoch whose recorded configuration differs. This prevents a cursor
from combining incomparable one- and two-variant epochs while retaining legacy
evidence that pre-dates the binding. It does not share final route state: every
route still requires its own complete contextual route/fee/Clock response.

## Preliminary account batching and separate offline watch controls — 2026-12-19

Watch capture now batches fresh pool headers and native-decoded public companion
references before existing venue authentication. A route-local preliminary scope
serves only ordered subsets of a single upstream response with compatible base64,
confirmed and minimum-slot options. Nulls and response context remain intact.
Unknown accounts use ordinary upstream reads. No stale fork cache is a fallback.
Separate responses are never assembled into one claimed contextual response.

The preliminary scope closes before the full route, fee and Clock capture.
ProgramData is fetched in full as before. Thus this optimizes account selection
and companion authentication, not final state coherence or venue arithmetic.
The source proof records network reads/reuse and independently validates their
response partitions. Cross-route/epoch final-state sharing remains unimplemented.
Compare actual method counts and durations, not an assumed percentage speedup.

Nonpositive 4/5/6-hop native-costed routes can be selected as separate signed
research controls using the existing campaign selector. They are never positive
handoffs and cannot inflate the costed catalog. `simulate-watch-controls` requires
an explicitly offline environment and blank upstream, uses a fresh disposable
fork per control, and delegates compilation/simulation/rollback to existing code.
`audit-watch-controls` rederives selection and native amounts, reopens receipts,
checks packet/fork uniqueness and verifies retry acknowledgements. Controls may
be blocked; only actual independent receipts establish acceptance/parity.

The validation prefix is sixteen canonical catalog variants in two invocations,
covering all seven venues by topology before source reads. The full 2,572-variant
catalog remains admitted and negative observations remain eligible. If sixteen
variants are attempted, 2,556 remain unattempted. Real capture/quote coverage,
signed CPI/SPL/rollback results and exact native parity remain pending artifacts.
This is an integrated increment; full-population throughput, shared final-state
refresh and genuinely new costed cycles from fee recovery remain open.

## Recurrent costed watch operation — 2026-12-19

The existing epoch engine now exposes a bounded or operator-stopped `watch`
loop over the entire validated catalog. Inputs are immutable per session;
discovery hints may combine retained inventories but every selected direction
is reauthenticated. Catalog membership survives negative or unknown-cost current
observations. Only newly evidenced current costs enter profitability checks.
Route and fee cursors survive restarts, failed uncommitted captures are retained
and retried, and repeated source failures stop the loop without discarding routes.
Independent watch audits count distinct cycles/variants and remaining workload.

Watch capture RPC calls run in an explicit read-only upstream scope. A warm
Surfpool's cached accounts cannot establish mainnet refresh. The scope reads
directly from the configured HTTPS upstream through existing throttled transport,
rejects non-read methods/unexpected targets, and has no cached-fork fallback.
Capture evidence binds method/context-slot provenance before cursor commit.
Default historical capture paths are unchanged. This is not a source signature
or same-bank guarantee for unrelated preliminary/program reads; the existing
single-context pool partition, Clock and native quote guards remain authoritative.

Current native-audited positive publications queue immutable source/model-bound
requests to the existing isolated signed runner. The consumer requires explicit
offline mode and a blank upstream, independently reopens receipts on retries,
and records completion only after audit. Requests authorize historical isolated
research replay, never live execution or a claim of continuing profitability.
An absent positive means zero new signed attempts, not failed route capability.

```sh
python3 -m arb.m5_refresh_epoch watch --directory costed-watch \
  --catalog costed-watchlist.json --readiness full-authenticated-pool-inventory.json \
  --historical-readiness prior-full-authenticated-pool-inventory.json \
  --capture-limit 1 --until-stopped
python3 -m arb.m5_refresh_epoch audit-watch --directory costed-watch
```

The source environment must already provide its HTTPS upstream. Signing uses a
separate explicitly offline environment via `simulate-handoffs`. The six-epoch
CI experiment starts at the full catalog's canonical cursor, reports 2,566
unattempted variants if six are attempted, and does not validate a full pass.
Shared-state incremental refresh, full-population throughput, fresh positive
signed acceptance and recovery-queue costed-cycle growth remain acceptance gaps.

## Unique costed watchlist and growth queue — 2026-12-19

Costed routes are the primary recurring profitability watchlist. Route identity
is topology-based and independent of IDs, amount, slot and current profit. A
canonical directed-cycle ID groups cyclic starting-point rotations; start-mint
variants retain separate quotes/cost denominations. Reverse directions and
different pools stay distinct. Counters must expose cycles and variants separately.

The earlier campaign row-hash comparison included metadata and missed three
native/two costed topology duplicates. The baseline union contains 2,762 unique
native start variants across 2,621 cycles, and 2,570 costed start variants across
2,450 cycles. Retained audited targeted refreshes add two costed start variants
inside existing cycles. The resulting standing costed catalog has 2,572 variants
and 2,450 unique cycles, with no claim of two new cycles or fresh profitability.

`arb.m5_costed_watchlist` validates canonical campaign/progress bindings, groups
topology identities, retains source evidence references and admits costed epochs
only after the existing independent native audit. Negative costed samples remain
eligible. The catalog exports canonical `candidate_routes` directly consumable
by `m5_refresh_epoch --targets costed-watchlist.json`; the CLI validates its cycle
partition before fresh source capture. Historical costs cannot authorize action.

The separate cost-recovery artifact contains 177 native start variants across
171 cycles without any costed variant. It is a concrete growth queue, excluded
from costed counts until new native/cost evidence exists. New discovery is also
admitted through genuine cost evidence and the same topology deduplication.

The catalog build/audit CI reopens retained source evidence without new source
RPC or signing. This advances unique watchlist admission and recovery selection;
efficient continuous refresh of the whole population remains unverified. No
new protocol formula, current price, or signed acceptance is claimed.

## Standing working-route population — user clarification, 2026-12-19

The operating target is a persistent population of working routes whose state
is refreshed repeatedly. Profitability is a changing observation. Negative
gross/net never removes a route from this population by itself; the same route
can become positive after later pool changes. New discovery is additive.

Historical observation totals contain 2,255 complete native-modeled primary
routes, including 2,100 costed routes, plus 510 complete/472 costed replacement
routes. Their summed 2,765 native and 2,572 costed rows are observation totals;
the corrected topology union is recorded above. A complete route has at
least one complete sampled amount, not guaranteed support for every size or
future state. Fourteen primary positive candidates had independent signed
acceptance; that does not upgrade the remaining modeled routes to execution
acceptance. The narrow recent target experiments do not replace this population.

The target-manifest admission ceiling of 200 routes is removed. A full standing
watchlist can pass through the existing canonical route/topology guard and
restart-safe circular cursor. Each epoch still captures at most 200 routes;
the 100-account contextual read and transaction limits remain unchanged.
Regression coverage admits all 2,255 primary modeled routes, including 2,086
costed nonpositive routes, and checks large-watchlist rotation without starvation.
Negative-to-positive observation changes leave route identity unchanged.

Next delivery acceptance is repeated coverage of the full working watchlist:
retain route identities and capability history; refresh shared pool dependencies
with per-route context/freshness checks; reprice affected routes through existing
native adapters; evaluate current net costs; and hand eligible positives to the
existing isolated signed runner and independent auditor. Shared-state refresh
efficiency and continuous operation across the full population remain unverified.
No new discovery, fresh route capture, or signed acceptance is claimed by this
watchlist admission correction.

## Alternate fee-entry rotation — 2026-12-19

`--fee-entry-rotation <nonnegative offset>` optionally permutes the WSOL entry
direction of each selected two-leg fee path. It requires an explicit terminal
page. The existing terminal sequence, hub mints, path count, and global topology
counts remain unchanged. Direct paths remain unchanged. Each hub's inventory
is interleaved by venue, with existing route-reuse priority within each venue.
Offsets wrap modulo that hub's complete entry inventory, and every entry pool
remains reachable. Rotation zero preserves the old page's paths. A bijection
avoids collapsing pages that have repeated terminals with different entries.

This is selection, not price evidence. Every rotated path must pass the existing
contextual account capture and native integer quote adapters. No previous quote
or account bytes are carried into another epoch. Hub inventory digests, counts,
and rotation offsets bind the source policy. The independent epoch audit rebuilds
that selection from retained hints before native auditing and isolated signing.
Unknown fee conversion continues to block net-positive selection.

```sh
python3 -m arb.m5_refresh_epoch refresh --directory alternate-entry-session \
  --readiness full-authenticated-pool-inventory.json \
  --targets economic-source-inventory.json --candidate-id EC-02711 \
  --fee-terminal-page 1 --fee-entry-rotation 2
python3 -m arb.m5_refresh_epoch audit-series --directory alternate-entry-session
```

The six-epoch workflow captures the nine page-1 representatives at entry rotations
2 and 4, retaining fresh per-epoch sources and separate isolated/independent jobs.
It requires classified capture/rejection coverage with zero unattempted fee paths
and a genuine fee capture in each epoch. Rejections never become authenticated
captures. The optional historical page-source replay mode retains its previous
three-epoch/eight-capture minimum. Results remain pending exact-SHA artifacts;
new native fee models, profitability, and signed acceptance are not assumed.

## Distinct fee capture and attempt coverage — 2026-12-19

The first page-1 experiment at run 50462133630 captured eight distinct paths
and rejected one in preflight. Its all-nine-captured gate failed; retain that
failure as evidence. The retained preflight diagnostic does not independently
prove the DLMM pool's liquidity or account state. The original 16 terminal
directions and these eight captured additional directions cover 24 of the
25 terminal representatives across separate source epochs, not one combined
quote context. All nine new representatives were attempted or captured.

`audit-series` now counts authenticated fee envelopes, explicit rejected paths,
and unattempted directions separately. Portfolio path limits are deferrals,
not attempts. A captured path supersedes its older rejection observations.
Partial source capture stays explicit even when all sampled directions have
been attempted. Native fee conversion and eligible signing requirements remain
unchanged. EC-02711 still lacks a usable cost conversion.

The workflow offers `replay_page_source` to revalidate source artifact 17298784771
from run 50462133630 without another source-RPC campaign. Correction branches
containing `-coverage-audit-` select that mode automatically. Other branches
retain the fresh capture path. Replays record the historical source run,
artifact and SHA, and never present retained slots as fresh market state.

## Fee-path representative pages — 2026-12-19

Targeted refresh now accepts `--fee-terminal-page <nonnegative index>`. The
existing fee index first selects a deterministic schedule covering every reachable
terminal direction. Each page contains at most 16 representative paths. Page 0
preserves the previous terminal-diverse sample; later pages cover omitted terminal
directions. Page indices wrap through that schedule. If fewer than 16 terminal
directions exist, the first page retains additional entry alternatives where
available. This covers terminal representatives, not all path combinations.

The original pool inventory stays unrestricted. The page limit bounds the workload
inside one refresh epoch; the existing fee-batch cursor rotates three admitted
paths per contextual read. Every epoch retains its own route/fee account bytes and
Clock. The independent epoch audit reconstructs the page from the immutable hint
inventory and route directions before reusing the existing native audit and signed
simulation runner. Page metadata and source/report policy mismatches fail closed.

The preceding six-epoch run 50423404968 costed two of the three selected original
targets, with negative modeled nets, and left EC-02711 uncosted. That target has
25 reachable terminal directions in the retained hints; its remaining nine form
page 1. The new three-epoch workflow requires their genuine contextual capture
and independently recomputed native outcomes. It does not assume conversion or
profitability will succeed. No new quote formula or execution acceptance is claimed.

```sh
python3 -m arb.m5_refresh_epoch refresh --directory terminal-page-session \
  --readiness full-authenticated-pool-inventory.json \
  --targets economic-source-inventory.json --candidate-id EC-02711 \
  --fee-terminal-page 1
python3 -m arb.m5_refresh_epoch audit-series --directory terminal-page-session
```

Repeat the same page option for each refresh in this session. Current-candidate
publication still requires an independent audit, current slot, and wall-time
freshness. Later isolated replay cannot restore freshness. This integration is
below the required three-milestone source-line target; M5 remains incomplete.

## Refresh epoch integration — 2026-12-19

Targeted refresh sessions now accept `--targets <source-inventory.json>` and
repeated `--candidate-id` options. The existing canonical route manifest and
pool-topology checks validate the selected cycles. Their complete route set
is rebound to each fresh source inventory. Changing a session's target set
requires a new session directory. Selected targets bypass graph resampling,
while route and fee cursors remain explicit and independently checked.

`audit-series` recomputes each epoch, rejects repeated target captures whose
source slots fail to advance, and counts distinct fee path identities from
the actual contextual envelopes. It preserves per-epoch economics and records
failed source attempts. A series never pools quotes or account bytes across
source slots. The six-epoch CI run revisits EC-01069, EC-01982, and EC-02711
and requires captured fee-path coverage beyond the first three candidates.
Fresh cost conversion and new signed acceptance depend on the resulting
evidence. This integration remains below the three-milestone source-line target.

```sh
python3 -m arb.m5_refresh_epoch refresh --directory targeted-session \
  --readiness full-authenticated-pool-inventory.json \
  --targets economic-source-inventory.json \
  --candidate-id EC-01069 --candidate-id EC-01982 --candidate-id EC-02711
python3 -m arb.m5_refresh_epoch audit-series --directory targeted-session
```

The refresh entry point uses the existing continuous scanner's inline source
capture and native economic evaluation. `arb.m5_refresh_epoch` adds exclusive
operation locks, atomic epoch journals, restart-safe session cursors, exact
artifact bindings, and independent native audits. `refresh` takes a seven-venue
readiness artifact as topology hints and reauthenticates the selected route
directions through the existing capture engine. The pool inventory remains
unrestricted. Candidate sampling and the 100-account contextual limit remain
explicit workload and RPC constraints.

Fee portfolios rotate their priority by three candidates per epoch within the
16-path terminal-diverse sample. Every epoch captures its route and admitted
fee paths in its own contextual response. Quotes from different epochs are
never combined into one source fixture. Current-model publication requires
an independent native audit, a supplied current source slot, and both wall-time
and slot-lag bounds. Expiry does not prohibit historical offline simulation.

The `simulate` command reuses the campaign's isolated candidate forks and
independent CPI/SPL/rollback audit. Each retry owns a new attempt directory.
`audit-simulation` recomputes receipt acceptance in a separate process. The
integration workflow verifies retained three-route economics and attempts two
fresh bounded epochs. Fresh outcomes remain unverified until its artifacts
are inspected. Live execution remains disabled. This integration is below
the three-milestone production-line target and does not complete M5.

With a source-backed local fork and the pinned native SDK installed:

```sh
python3 -m arb.m5_refresh_epoch refresh --directory refresh-session --readiness full-authenticated-pool-inventory.json
```

Repeat this command to advance the route and fee cursors. Use `--route-offset 0`
to revisit the same candidate subset while advancing the fee cursor. Each
epoch directory supports `audit`, `report --current-slot <observed_slot>`,
`simulate`, and `audit-simulation`. Simulation requires the existing explicit
offline environment and a source-disconnected simulator.

**Status:** design intent and engineering targets, not a claim of production readiness.  
**Last consolidated:** 2026-10-25.  
**Applies to:** all subsequent contributors, coding agents and conversations. Read with root [AGENTS.md](../AGENTS.md).

## Active overriding M5 delivery priority — 2026-10-26

**M5 — Working Seven-Venue Arbitrage Opportunity Discovery and Offline Verification.** This is the user's primary next outcome, above incremental C01/C02 fee-perfecting tasks or additional reporting-only work. Keep the existing seven-venue architecture and all established acceptance/safety checks. Audit the complete codebase and latest CI before selecting implementation tasks. Join the existing discovery, source-state registry, token/pool graph, venue-owned quoting, opportunity ranking, and independent signed isolated Surfpool verification into one repeatable end-to-end research run. Emit concrete candidate/rejection counts and source-backed signed evidence, including an honest empty result. Do not label opportunities as executable or profitable merely from quotes; SOL fee payer remains separate. No broadcast/live execution.

**Delivery discipline:** batch broad, meaningful vertical-slice changes with tests; normally at least three substantive commits per engineering push rather than narrow single-fix pushes. Existing modules must be audited and reused, not recreated. Update the ledger for evidence and missing integrations. CI-green or more model diagnostics alone does not complete M5.

## Three-milestone delivery discipline and active engineering targets — 2026-10-27

The user explicitly requires each engineering batch to advance three independent M5 targets in parallel: **(1) real seven-venue amount-aware source-native quote evidence**, **(2) authenticated four-to-six-hop capture and common-start-mint economics**, and **(3) isolated signed Surfpool execution with independent CPI/SPL/rollback audit**. Three commits addressing one narrow defect do **not** satisfy this standard. Use the existing discovery, adapters, compiler, signer, and independent auditor; preserve nonbroadcast safety flags.

New work connects real four-to-six-hop graph leads to single-context source-fixture capture and existing manifest decoding, introduces three-leg source-native indicative amount propagation, and records why four-to-six-hop signed execution is not independently verified. These are **partial integrations**, not completed milestone acceptance. The signed auditor and full effective quote models remain outstanding; report partial / blocked / verified states for each of the three targets with current-HEAD CI and artifact evidence.

## Current engineering checklist — 2026-10-25

**Primary active work tracking:** [MILESTONE_EXECUTION_LEDGER.md](MILESTONE_EXECUTION_LEDGER.md). This ledger audits completed venue adapters, atomic execution, historical 42/42 evidence and generic compiler; it tracks outstanding adaptive multi-leg coordination, per-venue effective pricing, observed costs, and CI acceptance. Do not redo completed infrastructure. This section supersedes any older roadmap phrasing suggesting the primary adapters or atomic engine are still missing.

## Scope decision — 2026-10-23 (supersedes earlier eight-venue requirements)

**User-approved active scope: seven venues.** Orca deprecated its original Token Swap v1/standard pools and migrated its supported liquidity focus to Whirlpools. Retire `orca_token_swap_v1` from mandatory discovery, fork authentication, standalone signed execution, and atomic pair acceptance. Preserve its existing adapter and optional legacy tests for reference, but **do not count it as an active eighth venue** or spend active CI/API budget seeking v1 pools. Deprecation does not establish that no old onchain pools exist.

**Active set:** `orca` (Whirlpool), `raydium_cpmm`, `raydium_clmm`, `meteora_dlmm`, `meteora_damm_v2`, `pumpswap`, `raydium_amm_v4`.

**Revised acceptance:** 7 pool decoder and builder implementations, seven onchain-authenticated venue snapshots, seven signed standalone local-fork swap proofs, and **42 ordered cross-venue atomic directions** (21 unordered pairs), each subject to shared-token route feasibility, successful X→Y→Z evidence, and negative rollback tests. Missing compatible routes must be reported distinctly from broken adapters. Do not upgrade historical success or mocked unit-test gates.

Earlier sections below describing **eight** venues, **56** ordered pairs, or Orca v1 mandatory discovery are **historical superseded requirements**. The source of truth for active targets is `arb/execution_target_matrix.py`. All work stays simulation-only with `actionable=false`, `live_execution_approved=false`, `broadcast=false`.

## Milestone transition — 2026-10-25

**M4 completed:** Signed, isolated Surfpool execution and independent rollback evidence
were accepted for all 42 active ordered venue pairs in a single CI run
([strict full regression #40147853880](https://github.com/en0ma/sol/actions/runs/40147853880)).
This is simulation-only and not live profitability evidence.

**M5 now active — opportunity research, not execution.**
Build fresh mint-agnostic pool candidate coverage, amount-aware quotes per venue,
common-start-mint fee/compute/slippage cost conversion, stale quote rejection,
depth/price-impact checks, and compare quoted outcomes with fresh atomic simulation
before accepting *research candidates*. The initial `arb/opportunity_research.py`
is a conservative, pure boundary checker: it cannot originate real quotes,
does not prove profitability, and refuses incomplete or mismatched cost units.
A positive declared-cost estimate is NOT execution approval.
No mainnet transaction broadcasts or funded execution wallets.

**M6 remains deferred:** stronger RPC and production indexing must follow M5
evidence and an explicit budget/authorization decision.

## Agreed operating pipeline — 2026-10-25

Maintain these **distinct**, cooperating engines in this order:
1. Pool discovery engine (all seven active venue feeds, bounded and mint-agnostic).
2. Live pool-state registry (source-authenticated pools, token mints, liquidity, fees, reserves, prices, ticks/bins, slots and freshness).
3. Graph and route builder (tokens as vertices, specific pools as directed edges, connected cycles).
4. Atomic swap engine (venue-specific instruction builders; shared legacy/v0 transaction packing).
5. Signed simulation and independent verification (SPL balances, fees, compute, slippage, ordered top-level invocation and rollback).
6. Execution decision (deliberately **disabled** under current simulation-only authorization).
7. Continuous discovery, refresh and research evaluation (later monitored service).

**Pre-atomic research stage:** amount-aware venue quotes and conservative common-mint
net-cost screening rank candidates *before* invoking the expensive signed
simulation stage. Quote ranking is not execution authorization.

**Separate market-state and quote boundaries:** `arb/market_state_registry.py`
rejects stale, unauthenticated, duplicated or cross-slot-skewed snapshots.
`arb/venue_quote_contract.py` enforces exact-input quotes with same-slot
provenance, fee, depth and price-impact fields. These are validation boundaries,
not yet connected to real venue-wide feed collectors or quote mathematics.

**Current implementation boundary:** `arb/research_engine_pipeline.py` is
an offline dependency-injected integration skeleton over authenticated snapshots,
`arb.opportunity_graph`, quote screening and the existing independent receipt
assessor. It does not claim real-time feeds, persistent registry, all-venue
quotes, continuous monitoring, or profitable opportunities. Do not promote
mocked providers into production evidence. Full venue integration and data
freshness remain the active M5 work.

## M5 seven-venue quote dispatch — October 25, 2026

Seven active venue branches now support indicative exact-input snapshot quote screening. Newly added: DLMM authenticated single-bin, DAMM v2 authenticated fixed-liquidity price segment, and AMM v4 OpenBook/PnL-adjusted net-reserve CPMM. These are strictly bounded models, not verified protocol-exact pricing or live authenticated refresh. All three fail closed without independently authenticated state, fees and directional limits. Actual cross-venue accuracy and profitability remain unverified until signed simulation reconciliation.

## M5 quote-to-simulation accuracy gate — October 25, 2026

`arb/quote_simulation_reconciliation.py` checks indicative exact-input route quotes against an independently accepted signed Surfpool atomic/rollback receipt. It requires exact venue/pool/mint identities, same source snapshot slot and actual SPL input and output deltas. Missing source-bound pool identities in older 42/42 receipts are **not** silently promoted into quote accuracy evidence. The current tests exercise synthetic but strict receipts only; real source-bound quote-vs-swap accuracy is still pending. Indicative screening does not imply profitability or live execution.

## M5 signed-receipt source binding — October 25, 2026

The offline signed atomic runner now preserves the two exact pool addresses
in each signed receipt, making route identity inspectable alongside independently
verified SPL deltas and rollback. The existing source fixture exporter does
**not yet** retain a cryptographically or RPC-context authenticated common
source snapshot slot; receipts explicitly set `source_snapshot_slot:null` and
`quote_accuracy_verified:false`. Consequently the strict M5 quote-to-swap
reconciler **must reject** these receipts until synchronized source account
capture and authentic quote derivation are implemented. Historical 42/42 proof
remains valid *for atomicity*, never quote accuracy. No broadcast.

## M5 source account contextual checks — October 25, 2026

The source fixture exporter now additionally reads both selected pool accounts
in one read-only `getMultipleAccounts` response, checks its context slot,
and verifies both account replies match the existing authenticated account
inventory. It records `paired_pool_observed_slot`; this is **not** a
complete same-slot quote snapshot because companion accounts and program data
were fetched independently. Signed receipts carry the pool-pair observation,
but `source_snapshot_slot` remains null, so the independent quote-to-simulation
checker still refuses an unsupported full provenance claim.

## M5 companion account state context — October 25, 2026

The source exporter now cross-checks **all selected non-program pool,
vault, oracle, tick/bin and market accounts** in a single contextual
`getMultipleAccounts` response (up to the bounded 64-address inventory).
Every returned account must exactly match the independently preflighted
exported bytes. `state_accounts_observed_slot` and
`state_account_count` are recorded in source fixtures and signed receipts.

Upgradeable program-data accounts are still separately fetched, and the
complete source-state quote input is not yet independently generated and
bound to a quote. Therefore `source_snapshot_slot` remains null and
quote reconciliation still fails closed. This is source consistency
hardening, not measured quote-vs-execution accuracy.

## M5 source-state manifest integrity — October 25, 2026

A deterministic SHA-256 digest now binds the exported source-state account inventory and observed contextual slot. Offline hydration verifies the manifest before applying any source accounts. This checks fixture integrity, **not** the upstream RPC's authenticity or the missing protocol-exact quote accuracy. Older pre-manifest fixtures remain usable only as historical atomic evidence. Signed receipts carry the manifest checksum; no mainnet transaction is sent.

## M5 manifest-bound indicative quote identity — October 25, 2026

\`arb/fixture_quote_binding.py\` now demands that each indicative quote's directional venue, pool, mint identities and snapshot slot match the manifest-verified source fixture exactly, including quote amount continuity. This is a **binding/checking interface**; source account bytes have not yet been decoded into the shared seven-venue quote models here. Neither authenticated chain provenance nor signed swap-output accuracy follows from the check alone.

## M5 source fixture -> quote -> signed output orchestration — October 25, 2026

New \`arb/fixture_quote_execution_pipeline.py\` verifies source manifest, decodes native pool layouts for each of seven venues, requires independent fee/liquidity/tick/bin derivation from captured accounts, runs the seven-venue shared indicative quote dispatcher, binds both legs to the fixture, and invokes independent signed Surfpool SPL-delta reconciliation. Because raw seven-venue auxiliary pricing decoders and observed quote-vs-signed executions are not yet complete, the decoder is required as an explicit injected dependency and output disclaims full pricing-source verification. Legacy signed receipts without matching source snapshot provenance are rejected; this change does NOT establish seven-venue measured price accuracy.

## M5 native source-account reserve extraction — October 25, 2026

\`arb/fixture_pool_fundamentals.py\` now decodes both native classic SPL vaults for **all seven venue types** from the contextual manifest-verified account inventory, verifies mint, owner, authority and positive reserves, and extracts existing pool-native fee/price/liquidity fundamentals for Orca, CLMM, DAMM v2, DLMM, PumpSwap and AMM v4. This does **not** authenticate complete effective fees from separate configuration accounts, DLMM active bin contents, DAMM dynamic fee, PumpSwap fee program, AMM v4 OpenBook balances or exact seven-venue swap math. Until those account-specific decoders and signed reconciliation run, quote accuracy remains unverified. No mainnet broadcast.

## M5 seven-venue auxiliary pricing checklist — October 25, 2026

New \`arb/seven_venue_aux_pricing_requirements.py\` explicitly records missing authenticated fee, tick/bin, virtual-reserve, and OpenBook/PnL extraction prerequisites for **each of seven** quote models. This is a typed coverage and research safety integration, **not** those still-unimplemented auxiliary decoders. Every venue remains blocked for full account-derived quote accuracy until its prerequisites are independently decoded from manifest-captured accounts and signed Surfpool output parity is measured.

## M5 captured config-account fee decoding — October 25, 2026

\`arb/fixture_aux_fee_decoder.py\` now decodes Raydium CPMM AmmConfig and Raydium CLMM AmmConfig from already context-captured accounts, checks owner, pool-linked config address, protocol discriminator, trading fee bounds, and CLMM tick spacing. A nonzero CPMM creator fee blocks complete effective-fee claims because fee placement is not independently verified. These are account-backed components, not full seven-venue auxiliary decoding or swap accuracy proof. Five venue auxiliary fee decoders and all signed quote comparisons remain pending.

## M5 Raydium AMM v4 OpenOrders reserve derivation — October 25, 2026

\`arb/raydium_amm_v4_open_orders_reserves.py\` extracts Serum/OpenBook v3 OpenOrders free and total base/quote balances from manifest-captured bytes, validates the linked market and authority, and derives net CPMM reserves as vault + OpenOrders totals - AMM pending PnL. This is bounded to legacy v3 layout; OpenOrders authority is independently derived from the pool nonce and fixed AMM program PDA rather than accepted from a caller, as must market-role account correctness. It is not validated swap-price parity nor broad live state ingestion.

## M5 pricing decoding vs source-derived quote validation — October 25, 2026

The seven **pool decoders** were completed earlier: these parse pool-account identity and native fields, not all referenced tick arrays, bin arrays, fee configuration or OpenOrders accounts. The new \`arb/fixture_concentrated_ticks.py\` reuses existing Orca fixed tick and Raydium CLMM tick-array parsers against a manifest-bound captured fixture and cross-checks pool identities and array starts, without asserting complete directional coverage or swap accuracy. Priority 1 is signed exact-amount quote parity; Priority 2 is missing auxiliary-account pricing extraction. Both proceed in parallel. Neither constitutes live-trading approval.

## Parallel M5 validation workstreams — October 25, 2026

Priority 1: \`arb/signed_quote_parity_portfolio.py\` batches observed two-leg quote deviations against signed isolated receipts, groups distinct source manifests and includes mandatory common-mint cost budgets for indicative risk screening. It reports zero validated quote-accuracy samples until state/source attestation exists. Priority 2: \`arb/fixture_tick_coverage.py\` audits contiguous captured Orca and Raydium CLMM arrays and records missing array starts, never inferring nonexistent liquidity. Priority 3: risk-cost modeling is re-used through \`arb/opportunity_research.py\`; no profitability certification or mainnet broadcasting.

## Three-priority integrated research — October 25, 2026

Priority 1: signed offline quote diagnostic portfolio is correlated with per-route observed SPL deltas. Priority 2: \`fixture_missing_tick_arrays\` enumerates bounded missing Orca/CLMM tick-array starts, **not** fabricated bins or decoded liquidity. Priority 3: \`observed_signed_risk\` and \`signed_parity_risk_report\` calculate offline gross return and net of mandatory user-supplied same-start-mint costs; they do not verify actual compute charges, execution probability, profitable trading or source RPC authenticity. All approval/broadcast gates remain false.

## M5 three priorities and current CI regression — October 25, 2026

CI run 40189091912 failed **independent-amm-v4-audit** at 11/12; \`meteora_dlmm__raydium_amm_v4\` reported POSITIVE_SIGNED_ATOMIC_FAILED while the other four jobs passed. This is a **real regression**, not successful 12/12 evidence; investigate the signed receipt's original error and logs before claiming coverage restored. Newly persisted \`positive_units_consumed\` and \`positive_failure_diagnostic\` aid next-run triage. Priority 2 parses captured PumpSwap FeeConfig via the existing parser, without guessing its effective mode/PDA. Priority 3 computes observed-PnL sensitivity to additional adverse output slippage. Priority 1 remains signed source-consistent quote parity, not demonstrated. Safety gates stay false.

## M5 focused signed regression recovery, parity and risk gates — October 25, 2026

Run 40189576841 **passed all five jobs**, including 12/12 independent AMM v4 signed atomic acceptance; this recovers the preceding run's 11/12 flake but does not imply full 42/42 freshly repeated nor quote parity. The risk report now rejects PnL inferred solely from unsigned or unverified before/after balances; tick coverage enumerates **every** missing intermediate array start rather than only one per gap. Source-authenticated quote parity, full bin/dynamic-fee coverage and real profitability remain outstanding.

## M5 consolidated signed experiment assessment — October 25, 2026

\`arb/m5_experiment_acceptance.py\` combines existing signed amount-parity diagnostics, captured concentrated-liquidity coverage and downside risk on the **same experiment**. It blocks risk output on failed signed evidence, incomplete cost declarations or missing SPL balances. Even apparently matching reports do not validate independent source/receipt provenance or permit trading. CI run 40190968965 passed all five jobs (12/12 focused route audit). The next validation milestone is a genuinely generated fixture-to-signed-quote matched dataset, not more scaffolding.

## M5 actual account-derived two-leg pricing experiment — October 25, 2026

\`arb/cpmm_ammv4_signed_experiment.py\` now invokes existing source-captured native CPMM and AMM-v4 quote adapters for a complete **CPMM↔AMM v4** closed two-leg cycle. The second leg uses exactly the first quote's integer output. It compares to an independently supplied signed Surfpool receipt and optionally computes declared-cost offline PnL only when signed evidence passes. No runtime fixture/receipt dataset was generated in this commit; raw source authentication, signed quote accuracy and live profitability remain unverified. CI run 40191710198 passed all five jobs at prior HEAD.

## 1. Mission and non-goals

Build a Solana **simulation-only** research and verification system capable of discovering pools across seven active DEX venue implementations, authenticating their on-chain state, decoding them, constructing valid swap instructions, verifying each venue's signed standalone swap simulation, and proving **atomic, ordered, two-venue swaps** on a local Surfpool mainnet fork. Eventually use fresh pool coverage to study arbitrage opportunities, but **profitable discovery, trade execution, and live broadcasting are not acceptance criteria for the current implementation phase**.

Do not broadcast real transactions, use funded execution wallets, or treat simulated profitability as live-trading approval. All output defaults: `actionable=false`, `live_execution_approved=false`, `broadcast=false`. Explicit future authorization and a separate risk/security review would be required to change that boundary.

## 2. Original eight-venue scope (historical; superseded by seven-venue decision above)

The seven required active protocol adapters are:

1. `orca` — Orca Whirlpool
2. `raydium_cpmm` — Raydium CPMM
3. `raydium_clmm` — Raydium CLMM
4. `meteora_dlmm` — Meteora DLMM
5. `meteora_damm_v2` — Meteora DAMM v2
6. `pumpswap` — PumpSwap
7. `raydium_amm_v4` — Raydium legacy AMM v4
**Archived optional adapter:** `orca_token_swap_v1` — Orca legacy Token Swap v1 (deprecated in 2023; excluded from mandatory discovery and execution).

Do not conflate a venue family with an instruction format; protocol-specific accounts, authority derivation, fee models, token-program handling and instruction builders differ. `arb/execution_target_matrix.py` defines the ordered target list. Raydium AMM v4 remains required; deprecated Orca Token Swap v1 does not expand the active target or block completion.

**Updated scope, October 23, 2026:** User confirmed **seven active venues; 21 unordered and 42 ordered atomic venue pair tests**. Orca legacy Token Swap v1 is archived optional support. Existing source/tests remain available but its public API discovery and onchain owner screening are removed from mandatory CI. The original historical 8-venue observations below are retained as background only and must not be treated as current acceptance targets. Bundle substantial, coherent work before each CI push rather than committing narrow changes that repeatedly restart expensive forks. Signed standalone execution with real token deltas and ordered atomic execution/rollback remain incomplete and mandatory for the seven active venues.

## 3. Pool discovery: venue-wide, fresh and token-agnostic

**Agreed direction:** never restrict discovery to hardcoded SOL/USDC, other predetermined mint pairs, or a static pool registry. New tokens and pools should become discoverable as they launch.

- Enumerate available pools **per venue** using the venue's public API or a reputable index that supports **venue-wide listing**, preferably sorted by liquidity or recent creation; paginate with bounded requests, rate limiting, timeouts, retry/backoff and deduplication. Do not silently substitute a mint-pair lookup for venue-wide enumeration. Some APIs are incomplete or delayed: record source, fetch time, pagination coverage and truncation.
- Filter for expected program ID/venue, structurally valid distinct mint keys, nonzero liquidity, and a **configurable USD liquidity floor**; rank by liquidity and/or recency. A $10,000 default is an initial testing heuristic, **not** a universal token-legitimacy rule. Preserve discoverability of new low-liquidity pools through a separate recent-pool queue or configurable lower threshold, rather than permanently excluding launches.
- Check pool activity, initialized status, token-program compatibility, vault mints and authorities, reserves, protocol-specific configuration, account owners and (where relevant) OpenBook market state and PDAs. Treat public metadata, USD TVL, price and fee estimates as **untrusted hints** until reconciled with local-fork on-chain data.
- Use discovered pool IDs to fetch **specific on-chain accounts** through Surfpool, avoiding expensive unrestricted `getProgramAccounts` scans under the current free-tier RPC. On-chain account authentication is still required for execution verification; only **exhaustive on-chain pool discovery** is deferred.
- Build independent discovery adapters for **all seven active** venues, or explicitly document missing/limited public API support and use a bounded third-party index/fallback. Normalize into a common candidate schema: venue, program ID, pool ID, token mints, liquidity estimate, source, discovered/fetched timestamp, validation status and reason codes. Deduplicate by (venue, pool ID), persist candidate provenance, and periodically refresh.
- API list endpoints may not provide immediate full coverage of launches; eventually combine listing, recently-created pool feeds, incremental cursors and on-chain program events. Never promise exhaustive or real-time coverage without measured evidence.
- **RPC upgrade later:** after implementation and credible opportunity research, upgrade to stronger RPC and add program-specific on-chain discovery, subscriptions/indexing and backfill. Reconcile API vs chain coverage and preserve the same verification gates. Do not block implementation waiting for that upgrade.

**Current implementation:** `arb/raydium_public_pool_discovery.py` lists Raydium AMM v4 pools without mint restrictions, with bounded pagination, liquidity filtering and program/mint checks; `arb/raydium_public_pool_candidates.py` supplies candidate IDs to `arb/eight_venue_onchain_probe.py`. The existing registry may contain manually curated **unverified candidates**, never a fixed discovery universe. The equivalent venue-wide API/index adapters for the other six active venues are future work; do not mark them complete. The read-only eight-venue probe can additionally ingest an untrusted Orca Token Swap v1 candidate-address JSON file (`--public-orca-legacy-candidates`) from a suitable index. The venue-wide GeckoTerminal adapter (`arb/orca_legacy_public_index.py`) can enumerate a selected Solana DEX's pools without token filters, with USD-reserve screening. **GeckoTerminal DEX labels are not a protocol-v1 guarantee**: CI now defaults to GeckoTerminal's observed Solana DEX catalog ID `orca` (confirmed in Surfpool CI #1836), with optional `ORCA_LEGACY_GECKO_DEX_ID` override. This enumerates **Orca-labeled** pools across tokens; the label does **not** establish Token Swap v1 ownership and results may predominantly be Whirlpool pools. The local-fork owner check against `DjVE6JNiYqPL2QXyCUUh8rNjHrbz9hXHNYt99MQ59qw1` is mandatory before counting a candidate. A configured index feed improves discovery but cannot guarantee v1 pools exist or are included. CI #1842 subsequently confirmed the indexed Orca cohort returned **16 untrusted candidates** and **all 16 had non-v1 on-chain program owners** (0 missing, 0 matching v1); read-only decoder verification remained **7/8**. The index adapter now supports a configurable broader cohort (up to 64 by default, up to eight index pages), and owner preflight reads accounts in batches of at most 16 before the full legacy verifier; these broader settings are not yet confirmed by a CI artifact. The subsequent `arb/orca_legacy_owner_preflight.py` batches account-owner reads against the **local Surfpool fork** and passes only exact Token Swap v1-owned accounts onward to the full decoder/vault verifier. Its JSON artifact distinguishes missing accounts, mismatched owners, and matching program owners. Program ownership alone is **not** a verified pool decoder or signed execution. Any selected pool still must match the **Orca Token Swap v1 program owner** on the local fork. An authenticated v1 pool is **not yet available**. Orca's archived legacy SDK is a potentially useful historical hint, **not** evidence of fresh/live pool listings. Do not conflate Orca Whirlpool listings with Orca Token Swap v1. No fresh Orca v1 pool is verified by this input capability alone.

## 4. Standalone venue acceptance gates (each of 8)

For every venue, separately demonstrate and retain evidence for:

1. **Decoder implemented:** decode authentic pool bytes with strict length, discriminator/layout, owner, version and protocol-specific invariant checks; unit tests include malformed accounts.
2. **On-chain pool authenticated:** real program-owned pool, valid mints, vaults, authorities, token-program variants, reserves and required companion accounts verified from Surfpool-fork RPC at a documented slot. Public API listing alone is insufficient.
3. **Swap builder implemented:** construct the correct program ID, ordered accounts, writable/signer flags, direction, amount mode, slippage/min-output constraints and remaining accounts. Unit-test serialized instruction bytes.
4. **Signed standalone execution verified:** build a transaction, sign **for local simulation only**, call `simulateTransaction` on Surfpool, prove expected program invocation and successful transaction, inspect pre/post token account balances and verify input decrease and output increase in correct token mints. Require nonzero meaningful deltas, proper account ownership, expected fees and failure diagnostics.
5. **Negative controls:** wrong owner, wrong mint, invalid authority, insufficient balance, malformed account/amount, missing required tick/bin/market accounts, slippage failure or similar applicable conditions fail closed. Never infer success from a builder importing or a transaction merely compiling.

Historical isolated evidence must be labeled historical and cannot be silently promoted to **current CI run** execution proof. Retain a per-venue JSON evidence record with status and reasons, artifact name, pool/slot, program, signed simulation success/error, token deltas and safety flags.

## 5. Cross-venue atomic acceptance (56 ordered combinations)

An atomic test is **two swap instructions in one signed transaction**: venue A swaps X→Y, then venue B consumes **that same intermediate Y** and swaps Y→Z. X and Z may be different. **Do not require a closed cycle** (X=Z) to pass the atomic execution test; cycles and profitability are separate later studies.

For all 8 venues, there are **28 unordered pairs and 56 ordered A→B combinations**. Each order is a separate gate: success for A→B does not prove B→A. Start testing ready venue pairs immediately; no need to wait for all eight.

For each order:
- Select authenticated pools with a genuinely shared intermediate mint Y and compatible token programs/accounts; do not assume every pair has a suitable route at a given time. Record **NO_ROUTE** separately from implementation failure.
- Build both instructions with compatible intermediate token account, amounts, min-outs and required signers/compute budget, preserving instruction order and atomic transaction boundaries.
- Run **one signed local-fork simulation**, verify transaction success, invocation traces, instruction order, X input and Z output deltas, and **intra-transaction continuity**: the first swap actually produces Y that the second consumes. Merely observing the two programs in logs or net-zero Y after simulation does not establish that continuity; use instruction-level token balance traces or another defensible proof.
- Test a forced failure of the second leg and verify **transaction rollback** (no first-leg state committed). A failed transaction alone does not prove rollback without appropriate state/balance evidence.
- Report route, two program IDs, pool IDs, mints X/Y/Z, slot, signed transaction simulation result, ordered instructions, token deltas, continuity proof, rollback evidence and artifact link.
- Distinguish **not tested**, **no compatible route**, **simulation failed**, and **verified**. Do not count an unordered historical pairing as proof of both orders.

`arb/cross_venue_atomic_simulation.py` currently has explicit false flags for intermediate consumption, order and rollback; these must remain false until independently demonstrated. `arb/execution_target_matrix.py` must continue to report the 56-order target honestly.

## 6. Evidence, CI and truthful status

CI must test decoder/builder units, discovery pagination and filters, API failure modes, wrong-owner/wrong-mint negative controls, local-fork authentication, signed standalone swaps, ordered atomic success, and second-leg rollback as these become implemented. Upload JSON artifacts **even when RPC errors prevent verification**; the eight-venue probe, JSON schema/safety-flag validation and evidence upload must be mandatory so green CI cannot mask failed generation or a missing artifact. Distinguish an infrastructure/rate-limit failure from a protocol failure.

As of 2026-10-23, Surfpool CI run **#1819** (commit `5ccd848`) produced an inspected artifact showing **7/8 on-chain decoder validations**, **8/8 builder modules detected**, and **0 newly signed-builder executions verified by that read-only probe**. Raydium AMM v4 was authenticated using API-discovered candidates; Orca Token Swap v1 was the single pending on-chain decoder (0 candidate pools in the artifact). Historical signed-swap and pairwise evidence exists but is not interchangeable with current-run proof. This snapshot is not live status; inspect the latest workflow, step logs and artifacts before updating it.

Capability registries such as `arb/venue_capabilities.py` and `arb/onchain_pool_discovery.py` may not yet enumerate all eight implemented adapters; reconcile registries and actual modules with explicit evidence levels rather than silently inflating readiness counts. The execution target matrix now independently inventories all eight decoder and builder modules (8/8 each) while keeping historical signed evidence separate and **current-run signed execution 0** until proved; the older `SWAP_BUILDERS` capability set intentionally remains scoped to historically integrated runners. CI #1846 indexed **19 Orca-labeled pools**, all 19 had owners other than Orca Token Swap v1; widening the same catalog is not guaranteed to resolve the legacy protocol gap. The owner-preflight artifact now includes per-program ownership counts to identify which programs dominate the public index.

**Builder validation improvement (2026-10-23):** the pairwise capability audit now installs `solders==0.26.0` so real instruction serialization tests are not silently skipped due to missing runtime dependencies. PumpSwap's local signed simulation post-state verifier also requires received output to meet the exact minimum-output threshold passed to the builder, in addition to signature verification, invocation and positive token deltas. These are **test and verification harness improvements**, not new successful standalone signed swap execution evidence. Confirm the latest CI run before treating its tests as passed.

**Signed-runner wiring regression (2026-10-23):** `tests/test_pumpswap_signed_runner.py` now exercises real `solders` transaction signing/serialization with mocked pool preflight, instruction construction and RPC simulation, checks forwarding of the minimum-output threshold to the post-state verifier, and asserts that unverified pools fail before signing. CI now runs this test. This is **unit-level wiring evidence only**: mocked simulation must never be counted as a successfully simulated real PumpSwap swap. The runner explicitly returns `actionable=false`, `live_execution_approved=false`, and `broadcast=false`.

**Signed atomic instruction preflight (2026-10-23):** `arb/signed_atomic_instruction_preflight.py` now inspects the actual serialized, signed legacy Solana transaction to prove the two specified venue program instructions occur in order, exactly once, and both reference the same candidate intermediate token account. Its isolated tests include reversed order, duplicate venue instructions, absent shared account, malformed bytes, and wrong program. This is **structural transaction evidence only**, not proof the first leg produces intermediate tokens, the second leg consumes them, either leg executes on Surfpool, or failed second-leg rollback. It is now wired into `verify_signed_atomic`, which calls `Transaction.verify()` on the serialized legacy signed bytes and requires the two venue instructions to share the supplied intermediate account. The verifier may mark **only** `instruction_order_verified=true` after structural validation and successful simulation logs/post-state, while `signed_atomic_simulation_verified`, `intermediate_intra_transaction_consumption_verified`, and `rollback_failure_case_verified` remain false. Unit tests include a tampered-signature rejection and a mocked RPC success response; **mocked responses never establish real fork execution**. Any address-lookup-table v0 transaction requires separate resolved-key handling before it can be trusted.

**DAMM v2 pre-signing reauthentication:** The runner now calls `arb/damm_v2_signed_preflight.authenticate_pool` against the local Surfpool fork immediately before signing. It rejects caller-supplied evidence that lacks a pool identity/slot/mint match, checks the current pool account's program owner and decoded state against the builder input, re-verifies synchronized vaults and checks non-stale evidence slots. A successful unit test of this guard is **not** proof of actual signed swap execution. The post-state simulator remains the authoritative signed-execution gate.

**DAMM v2 standalone signed runner (2026-10-23):** `arb/meteora_damm_v2_signed_runner.py` now requires onchain-authenticated DAMM v2 pool evidence, performs user-token mint/authority/balance preflight, builds and signs the exact-input swap2 instruction, then calls a generic local-fork `simulateTransaction` verifier. `arb/signed_standalone_swap_verifier.py` cryptographically verifies the serialized signature, one specified venue instruction **referencing both user input and output accounts**, program invocation and success, and actual two-account SPL token balance deltas meeting max-input/min-output. Negative tests cover forged signatures, wrong programs, insufficient output, remote RPC, and unauthenticated DAMM pools. These are **code paths and mocked-RPC unit tests**: no DAMM v2 real signed swap result is claimed until a successful authenticated Surfpool simulation artifact is produced.

**Standalone signed-instruction strictness (2026-10-23):** the SPL standalone post-state verifier now rejects any signed transaction containing more than the single explicitly selected venue instruction, or where either user token account is not writable. This prevents unrelated signed operations from being counted as a standalone swap proof. A new DAMM v2 runner test runs its actual `build_swap2` function and cryptographically verifies a signed serialized 14-account instruction with the expected discriminator, input and minimum-output amounts. The RPC simulation is still mocked; these tests do **not** prove a successful real DAMM v2 swap. Future legitimate compute-budget/setup instructions require an audited explicit allowlist rather than weakening this guard.

## 7. Milestones and order of work

**M1 — Discovery coverage.** Complete venue-wide, mint-agnostic, bounded API/index discovery for all eight venues where available; normalize candidates, liquidity/recent-pool queues, provenance, deduplication, refresh and failure handling. Public API discovery is allowed immediately. Document any venue without a suitable listing feed.

**M2 — Authenticate all eight.** Verify real pools and companion accounts in the local fork, including Raydium AMM v4 and Orca Token Swap v1. Prefer direct pool lookups from API IDs over program-wide scans. Do not confuse no candidate with no protocol.

**M3 — Eight standalone swaps.** Verify each decoder + builder + **signed execution** with token deltas and negative controls. Build missing execution harnesses and account fixtures. Start with available authentic pools; M2 and M3 can progress concurrently by venue.

**M4 — Ordered atomic verification.** For every available route among 56 ordered pairs, prove X→Y→Z in one signed simulation, instruction order, intermediate token continuity, output deltas and rollback. Track missing routes separately and continue expanding candidate coverage until each order has verifiable evidence or a documented blocking reason.

**M5 — Opportunity research, not execution.** Once implementations work, study token-agnostic cross-venue quote coverage, pool liquidity/depth, fees, slippage, compute cost, stale data, price impact and net expected value. No simulated opportunity implies a profitable executable trade. Do not require profitability for M2–M4 acceptance.

**M6 — Stronger RPC / production-quality discovery (deferred).** After implementation and opportunity research, adopt upgraded RPC, exhaustive filtered on-chain discovery, incremental pool-event indexing, freshness/latency measurements, API reconciliation, reliability and performance controls. Any subsequent live-trading capability would require a new explicit user decision and independent risk/security milestones.

## 8. Agent handoff and documentation rules

On every substantial change: update this roadmap if direction/acceptance changes; add focused tests and CI coverage; commit actual changes; provide branch, SHA, run ID, artifact, verified/unverified gates and blockers. Avoid hardcoded token pair constraints in new discovery adapters. Preserve safety flags and simulation-only operation. Prefer incremental verified progress over broad unsupported claims.

**Known implementation caveats to revisit:** confirm Raydium API list response shape and pagination with observed payloads; verify legacy AMM market PDA/nonce and OpenBook layout against real accounts; verify Orca Token Swap v1 layout and active pool availability; inspect CI step-level failures despite overall success; ensure cross-venue proof goes beyond terminal balances and invocation logs. Do not silently change status flags to make reports green.

## Blockzilla historical discovery experiment — 2026-11-27

An optional bounded archive HTTP reader may seed existing registry authentication. Historical transaction account roles are untrusted until existing venue decoders and vault verification succeed. Finalized independent RPC sample comparison, byte/request budgets and separate topology evidence are required. Existing source-state RPC, registry, graph, pricing and isolated signed Surfpool gates remain unchanged. Do not make Blockzilla mandatory or claim savings, source-native quote parity, verified profit or execution coverage until measured.

When the HTTP gateway returns no independently matched blocks, the optional experiment can use a pinned upstream Compact V2 program-dump on a separate uncredentialed runner. Its signature leads require finalized independent membership/program/status checks before account hints, then existing source verification. It does not establish archive packet-byte parity or replace the current source-state RPC.

The experimental workflow must fail on missing route selection, skipped expected jobs, or missing/inconsistent evidence. A successful zero-pool measurement is distinct from unavailable data; no positive benefit follows from workflow green alone.

The pinned reader must be built and run on the same uncredentialed runner with the documented native CPU flags; preserve build inputs and diagnostics even when compilation fails. Do not claim archive access from build success alone.

Native archive control files may exceed the output cap. Bound stdout/stderr independently; retain explicit per-file cache, sampled aggregate cache, disk floor and deadline constraints. Do not report cache size as network usage or partial output as successful archive evidence.

For comparative evaluation, read direct finalized RPC full blocks over the same observed successful archive slots, share per-venue sample/candidate/source-verification budgets, measure pair and triangle topology separately, preserve incomplete control results and distinguish logical calls/result JSON bytes from real network/billing. No archive-derived identity is automatically admitted.

If archive-derived identities share a token pair, test the existing two-leg source fixture/quote/adaptive signed pipeline in a separately isolated job. Prefer two novel identities, preserve source hash and direction, and never credit this to the primary inventory or equate signed gross change with fee-converted net gain. Incomplete RPC controls do not establish exclusive discovery or cost savings.

Retain ephemeral isolated legacy positive/negative packet bytes and recorded local simulation response only for the bounded experimental pair trials. Recheck signatures, instruction accounts/order, CPI and balance/rollback from artifacts separately; do not confuse RPC response recheck with independent replay or attestation. Compare native model against actual signed leg amounts without promoting source-clock scenarios to exact pricing.

Native DLMM market-maker bin exhaustion must use upward inverse-price capacity input, fee on net capacity, and capped output, not floor-output binary search. Preserve actual per-bin consumption and source/isolated Clock distinctions. No automatic protocol-exact promotion from finite sample agreement.

DLMM OnlyY fees must be charged on output for X→Y and input for Y→X. Keep denomination-specific fee totals, MM-only scope, and modeled chain separate from executable pricing. Recompute artifact quotes from original source fixture bytes on a separate runner rather than trusting saved quote output alone.

Use explicit hint-only existing graph enumeration for archive-seeded multihop candidates; reauthenticate all legs before capture, preserve 4–6-hop artifacts separately and verify positive/negative packets and recorded CPI/rollback with actual isolated lookup readback. No primary admission or profitability assertion.

Bound archive-seeded cycles by forcing the novel identity as first edge before result truncation. Report zero accepted separately from evidence success and require every captured route/amount attempt to reconcile.

Use integer ceiling of AMM v4 swap fee before invariant math; retain rational fee scenario for comparison only. ALT compression is not account-lock reduction; preserve runtime rejections, rank alternate candidates by clearly labeled heuristic and report actual resolved key count. Recompute each signed leg even when full modeled chain is blocked.

For archive seed-edge cycles, filter pool hints using distances between seed endpoints after removing that edge. Per-hop bounded windows and graph edge-visit budget must expose truncation; topology does not guarantee an executable route.

Build pinned DAMM SDK only on uncredentialed audit runner and retain build resolution/hash. Source-clock SDK quote is indicative, never auto-promoted. Diversify six-hop alternatives across shared dependencies, including bounded no-Orca window.

CLMM native quote traversal may skip only default PoolState bitmap-proven empty ranges; reject any missing set-bit array, bitmap conflict or extension range. No physical empty array fabrication. Six-hop signed acceptance achieved in bounded experiment, not full M5 or profit proof.

Preserve fixed 4–6-hop budget and use separate WSOL-rooted novel-pool triangle trials for PumpSwap in opposite directions. Record hypothetical fee placement/rounding comparisons separately from deterministic native parity. Group retrospective signed estimated economics by identical input mint and size; no profit certification.

PumpSwap V2 event-prefix fee components and actual SPL movements are distinct from fee-mode hypotheses. Preserve buy curve one-unit adjustment as sample-derived hypothesis until broader independent evidence. Estimated message fee economics excludes account-creation rent unless separately reconciled.

Separate source-clock and stable isolated execution-clock DLMM pricing, retain both. Preselect ordinary canonical WSOL PumpSwap model without signed output selection; never promote scenario to protocol certification. Distinguish observed system account funding and estimated message fees from actual wallet economics.

Bounded pre-sign native sizing must retain original controls, rank only complete source models and independently recompute the plan against original fixture/SDK dependency resolution. DLMM may traverse up to three contiguous captured arrays; do not skip matching unmodeled limit-order liquidity or unknown gaps. No promotion of modeled profit.

Independent size-plan audit rebuilds the official SDK from the sizing runner's retained dependency lock, not its executable. Rejected attempts retain separate digest-checked receipt evidence when available; missing execution cannot be promoted.

Capture diverse alternate 4/5-hop pool sets within separate bounded budgets. Calculate all source size plans and comparable denomination/input rankings before any signed trial; preserve source-slot ranges and independently recompute. Pair source and execution-clock quote parity remain separate evidence.

Primary capture retains the first fixture per starting mint and may defer redundant fresh source-authenticated downward Orca cliff observations, restoring captured fallbacks when necessary to preserve exact target. Do not equate cliff with proven failure. Use existing static Whirlpool64-crossing bounded model and vary archive block windows without widening authentication budgets.

Ordinary noncanonical creator-free WSOL PumpSwap flat-fee scenarios may enter the preselected research model only with authenticated mode and fee selection. Preserve separate source and execution-time Orca samples. Rejected lock-limit messages require signed packet and ALT readback recheck, never successful execution or rollback evidence.

For six-hop archive selection reuse existing builders to compile unsigned source-bound account unions with distinct public placeholders. Prefer a bounded research key budget without treating estimates as runtime proof; retain deferred authenticated candidates and recompute selection independently. Preserve source versus execution-clock native leg counts.

Six-hop candidate search may use separate low-pressure venue-prioritized graph windows, preserving original traversal defaults and per-window bounds. Capture up to eight alternatives but keep at most two selected and stop early when two preferred source footprints are available. Reauthenticate contextual source accounts despite reuse of direction-specific discovery metadata.

Static Whirlpool quotes may use the existing current-array stop boundary if the fully decoded authenticated current array has no initialized ticks in the swap direction, even when opposite-side ticks exist. Never cross that stop boundary or skip missing source accounts. Retain the selected boundary provenance in route research and independent signed comparison; sample parity is not protocol certification.

After bounded six-hop source capture, the isolated SDK-enabled runner may select two from all authenticated alternatives using footprint class then completed native control/grid coverage, without any signed output or cross-mint economic comparison. Retain the original footprint-only choice and all pre-sign plans; independent audit recomputes selection before accepting packets. Accepted packet metadata must reconcile recorded response/compute/size and resolved keys, and positive and negative signatures cannot be reused across trials. No change to runtime lock limits or offline-only controls.

For slot-activated customizable permissionless DLMM pools, reuse existing forward-only isolated clock alignment; never fabricate activation or rewrite pool state. Capture genuine optional canonical bitmap extension in the contextual source inventory and revalidate its original bytes before native quote or signed builder use; absence is explicit, not manufactured. DAMM v2 slippage retry changes only input size, never min-output or rollback acceptance.

Fast core regression includes slot-activation and bitmap-extension identity tests in addition to the existing directional capture and bounded input retry tests. Empirical acceptance remains subject to exact-head source, signed and independent audit artifacts.

For freshly captured directional DLMM bitmap evidence, allow bounded traversal across only clear bitmap positions, never missing initialized arrays or unsupported limit orders. Source discovery may reserve up to 24 existing 360 direct-PDA targets for alternate pool/closure hints on single-pool-dependent mints. Group economic comparisons by starting mint and exact input, not raw cross-mint deltas. Primary offline shards retain raw packets and reuse common independent packet/CPI/SPL/rollback audit before global counts; require unique positive and negative signatures across shards.

Capture a nonhydrated Clock sidecar in the same contextual route read where bounded account budget permits; only exact Clock.slot=context slot qualifies as contextual, retain explicit post-capture fallback and independently rederive native pricing clock. Bind primary fixture bytes at source phase and independently reconcile each signed leg's full boundary debit and credit, including first/last, rejecting unrelated ephemeral-account transfers.

Primary #310 46152355722 source-preparation succeeded; artifact 15267262270 contains 140 selected fixtures, 181 attempts, 36 source failures (32 missing tick-array accounts and four CLMM extension preflight), 89 graph starts, 75 captured starts, 202 newly verified pool identities. Twelve of 14 uncaptured starts have Orca missing-array blockers, two CLMM. Upstream Orca programs/whirlpool/src/util/sparse_swap.rs and instructions/swap.rs support canonical uninitialized tick-array PDAs with empty system account semantics. Candidate adds opt-in primary capture of null canonical arrays, verifies present accounts, rejects shifted/edge layouts, requires actual isolated null readback and independently checks signed leg accounts; no fabricated account or native sparse quote promotion. Fresh signed acceptance pending. No push while primary shards run.

2026-11-28 primary #310 completed: 125/140 signed+rollback, 66/75 verified starts, 117/135 pools, all six e3208cea workflows successful. DLMM 6042->6036 on two routes; all three DLMM failures now 6036, DAMM6002 unchanged despite bounded retries. Source artifact 15267262270 shows four CLMM extension capture failures affecting two starts, pools HZ7SArP5PDJ2EyEqkc53sdXnRACoQCRY8jk3phnPvp7d and 697oAPKpfeDCRSJLGwr1zfMtfBukfmjX1UENCANWPwVv. Implement official Raydium TickArrayBitmapExtension bit mapping (negative groups ascending bit order), authenticated directional fallback, same-context recheck, existing swap_v2 builder extension wiring, footprint and native quote coverage. Absent or changed extension fails closed; no empirical extension acceptance yet. Sparse Orca capture remains explicitly blocked from native quotes. No M5 promotion.

2026-11-28 #29 exact 1417a00e: 32/32 independent signed, 64/64 selected grid, 12 candidate plans, 32/32 source and execution terminal, 144/144 execution-clock legs, pair 8/8 native and 4/4 terminal. Local replay artifacts 15268466621 and 15267934361 verified 32 receipt hashes, 64 Ed25519 signatures and 144 audited CPI boundaries. Source artifact 15268097489 all 12 context Clock records are exactly one slot ahead of the context; all used later fallback (15–27 slots). Do not attribute parity to exact contextual capture. Candidate selects retained one-slot-ahead timestamp explicitly as nonexact research model; independent recomputation preserves strict exact-slot status. Static Whirlpool current initialized tick equality uses zero-input liquidity crossing, rejects depleted liquidity; sparse native quotes may use only captured contiguous prefix and never cross missing arrays. Primary opt-in context clock, pre-sign amount-bound economics and independent replay for accepted input, costs unknown outside WSOL unless independently modeled from signed fee. No new acceptance claim, source preparation #311 running; candidate unpushed. Native fee, sparse crossing, primary economics and full dependency CI remain unverified.

Primary #311 exact 1417a00e source job 141014976021 successful: 89/89 source-captured graph starts (previous 75/89), 143 attempts, 140 selected, three captured deferred, zero capture failures. Artifact 15268533546 local recheck all 140 source hashes, slots 474996232–475001171, 420 legs (DAMM101, Orca91, v4 62, DLMM53, Pump38, CPMM38, CLMM37), 27 sparse Orca legs in 25 routes, 10 absent current arrays, three CLMM extended legs (3H-02/62/91) in two genuine pools. Candidate bounded static absent-current-array quote reuses existing single-tick arithmetic and independently revalidated null PDA; strict within-array price bound, no fabricated arrays, no adaptive empty-array support. First-leg DAMM dust sizes and DLMM funded active-bin controls derive from original price/reserves; source-specific candidates replace blind retries when present; matching order liquidity remains blocked. Independent accepted-size plan recomputation, no weakened signed floor. Shards still running; no push, no M5 promotion. Full regression pending.

2026-11-28 primary #311 46156750004 exact 1417a00e all six workflows green; final global 141026549273: 122/140 independent accepted, 78/89 starting mints, 140/162 pools, 18 failures (11 Orca, four DAMM, three DLMM). Compared all ten actual metrics artifacts to source inventory: 244 unique signature strings; 21/27 sparse Orca legs on accepted routes, 3/3 CLMM extension legs accepted. Local wire audit of shard 1 and 8 artifacts 15269029440/15268739057 verifies 23 receipt hashes and 46 Ed25519 packets; all 69 recorded CPI boundaries passed shared audit. Three extension-dependent accepted routes 3H-02 slot474996295 terminal38090, 3H-62 slot474999069 terminal46446, 3H-91 slot475000355 terminal38338 (each 100000 input). Source slot 474996822 route 3H-12 Orca/DAMM/Orca returned 100560 on 100000 starting mint 5NJfQ6UQ1LJTxtKLrsZQcbiSUWequSD6aZLNJaN7Zviv; gross +560, 5000 lamport message estimate unconverted (no WSOL in route); not net profit. New forward same-source WSOL conversion suffix model only when route contains WSOL and supported directional quote legs; no reverse or separate-slot conversion. Shared independent signed audit rederives exact message digest for recorded fee estimate, not independent RPC fee value. New candidate regression and signed acceptance pending; no milestone completion. Correct sparse current absence recount is 11 (7 static and 4 adaptive), not 10. Candidate batch below required per-milestone source-line threshold.

2026-11-28 exact d6ce14f4 Blockzilla #30 46164278557 independent job 141041020280: 32/32 signed, 64/64 selected grid, 96/96 candidate grid, 32/32 source and execution terminal; 144/144 execution-clock leg matches (132 direct native and 12 selected PumpSwap scenarios), no positive observed gross or modeled net. Artifacts 15271835223 / 15271387072 / 15270449790 locally verified 64 Ed25519 packets and 32 signed message fee digests. All 144 instruction amounts/floors decoded independently; negative final only raises floor 1 to u64::MAX. Nine of 12 captures used one-slot-ahead contextual model; remaining three same-response deltas +9,+5,+3, later fallback. Two-hop 8/8 native leg and 4/4 terminal. Core/clock/bridge/graph green; primary #312 SDK build passed, source preparation running. Historical #311 source 15268533546 four adaptive absent-current legs at FHMPTSCoiV5nqJijmkzV7RY72gukBRQaUd4eS2ej5FL2 (3H-12,39,128,101) have original source liquidity and captured Oracle. Candidate uses existing adaptive integer fee/group engine with authenticated strict interval; no synthetic arrays or crossing absent array edge. Independent exact-input ABI and final rollback floor check for seven venues, reusing signed payloads; source fee conversion common implementation also accepts official DAMM indicative results and explicit pre-sign scenario, not paid fees or guaranteed acquisition cost. New candidate unpushed, fresh integration unverified, no profit promotion. Largest remaining gap primary source-model/fee coverage and 11 unverified starting mints; no separate-slot conversion for 3H-12.

2026-11-28 primary #312 exact d6ce14f4 source job 141038239628 complete, 196 fresh source-verified pool identities, 89 topology starts, 85 authenticated graph starts, 85/85 source captured, 143 attempts, 140 selected, zero capture failures. Source artifact 15272202551: all 140 fixture hashes verified locally, source slots 475020767–475025705; Clock deltas +1 on 136 and +2 on four (no exact same-slot claim); 29 sparse Orca legs, 11 absent current arrays (7 static/4 adaptive), three CLMM extended legs. Isolated recent signed job 141048015272 6/6, one additional start excluded from primary inventory. Actual #311 source and gap artifacts show all 11 unverified starts failed first mint->USDC leg and none of their sampled graph routes reversed that failed direction. #312 graph includes nine of these starts and still no avoiding direction; two absent. Orca 48/48 authenticated pool cap, other venues have headroom. Candidate recovery adds distinct reverse orientations from existing genuine triangles, historical failure only as ordering hint, prioritizes known matching fragile pairs and closure hints, and selects complete alternate-pool triangles within 198 pool hints plus two legacy controls (200 cap, 48 per venue). No registry mutation, current source reauthentication required. Previous three candidate commits for sparse adaptive quote, exact instruction ABI and source cost conversion remain staged; fresh signed acceptance pending. Primary shards active; do not cancel via new push. Scope below required per-milestone production line count; no M5 completion.

2026-11-28 user directive: remove the pool boundary and discover as much as possible to improve the chance of finding genuine positive net opportunities. Primary discovery must admit and independently reauthenticate every discovered eligible pool, without the former 768 registry, 48 per-venue or 200 graph pool ceilings. `None` opts out of those numerical limits and of Raydium/Meteora post-decode verification-count caps; historical bounded control APIs remain backward-compatible. Primary workflow defaults to 10 Raydium pages, eight Meteora pages per venue (both user-configurable up to 20), additional all-seven cross-venue public index search with 20-minute default time budget (configurable 1–60 minutes), and 240-minute source job timeout. Public feeds are nonexhaustive and rate-limited; preserve stop reasons, rejection counts and full source inventory artifact. No change to 100-account RPC batch, packet/transaction account limits, source manifest or signed/rollback acceptance. Candidate cycle sampling and the 140 signed-control workload are separate from pool inventory; report actual unselected and truncated candidate coverage. No fixed pool count limit may be reintroduced on the active primary path without user authorization. No registry persistence, mainnet signing, broadcasting or trading approval. Wider discovery is not proof of profitability.

Primary #312 exact d6ce14f4 run 46164278493 final global job 141050599066 succeeded, 129/140 independently accepted, 78/85 signed starts, 141/155 distinct signed pools, all 11 failures Orca (seven starts remain unverified). DAMM and DLMM failures eliminated from this bounded sample; this does not certify all pools. Actual downloaded economics artifact 15272616599: 129 unique routes, 114 complete source models, 112 exact terminal matches, 66 converted fee estimates, 63 unconverted, four positive observed gross controls. Local arithmetic/identity/safe flag check all 129 rows: 3H-123 +940 and 3H-97 +1978 units unconverted; 3H-45 +78 minus estimated cost47092 = -47014; 3H-48 +55 minus12337 = -12282. Zero positive estimated net, no profit certification. Actual gap artifact 15272596816 confirms 7 missing starts. Candidate uncapped discovery push explicitly user-authorized; new full source reauthentication and regression evidence pending, no claim of newly discovered pool counts until CI. This policy-only exception to normal scope is combined with previously staged implementation commits, below required 1000 production lines per milestone. Keep focused historical controls bounded independently; active primary graph no pool cap.

## 2026-11-28 — primary #313 unrestricted source discovery and signed results

Exact d2109e72ed876d311eaea94679d954323d187906 run 46168420182 completed successfully. Source job 141051083128: 2147 attempted, 2144 authenticated (DAMM 713, DLMM 599, Orca 211, PumpSwap 205, AMMv4 78, CLMM 99, CPMM 239), two authentication failures and one activation rejection. 1736 fresh verified identities, 1199 Meteora indexed (676 DAMM, 523 DLMM), 180 Raydium indexed, 297 broad public-index, 51 Orca and 9 CPMM PDA. All 1520 decoded Meteora candidates attempted, no unattempted decoded or unadmitted verified index pools; broad index stopped at time budget, 176 pages examined and 333 errors, upstream GPA rate limited. 438 sampled graph routes, 146 starts, 625 distinct selected graph pools, 27 per-start searches truncated, 140 starts source-captured in 143 attempts (six uncaptured, three not attempted). No fixed primary pool-count limit or exhaustive global search claim. Source artifact 15276602003, original inventory 15276796008. Global job 141082694502: 111/140 independently accepted signed routes, 111/140 starts, 295/370 distinct signed pools. Previous #312 129/140 signed, 78 starts, 141 pools; broader coverage but lower per-route acceptance. All ten shard logs inspected. 29 failures: DLMM 26 (6037 x11 CannotFindNonZeroLiquidityBinArrayId, 6036 x9 BitmapExtensionAccountIsNotProvided, 6039 x5 InsufficientOutAmount, 3005 x1), Orca 6038 x1, DAMM 6003 PoolDisabled x1, AMMv4 30 x1. Economics artifact 15276582960 and gap artifact 15276408769 published: logs report 88 complete source models, 86 matching terminals, 25 source cost models, 27 signed estimated costs converted, 84 unconverted, one positive observed gross, zero positive modeled or estimated net. No paid fee, guaranteed conversion or net profitability evidence. Artifact bytes not independently audited in this session; report based on completed job JSON logs. Primary execution remains isolated; all safety flags false. Existing staged d48998f, 9caf91b, 648693b retained. Add exact 6039 venue/log-bound size hypotheses (10x and 1/10x within u64), full fresh signed/rollback gate unchanged. Tests added; full new-head CI pending; no claim of recovery. 6036/6037 bitmap-aware directional capture remains largest technical blocker; no invented arrays or fee parameters. This is partial engineering and below required per-milestone production-line scope. No registry persistence, live approval or broadcast.

2026-11-28 staged follow-up to c9a07659c0213abaacfdfc106c4ff26d3bae2401 (primary #314 still running at inspection; original SDK artifact 15276309760 only): independent audit_signed_core now reauthenticates the initialized DLMM bitmap selection from the original fixture and verifies the compiled exact ordered 15 fixed account roles plus remaining array PDAs, optional extension binding, original manifest membership, mint direction, active index, ephemeral source/destination and signer identity. Existing positive/negative identical account indices, signed payloads, signatures, CPI and rollback gate remain mandatory. Legacy fixture paths unchanged. Audit exposes explicit source account binding result without protocol-exact, fee-paid or profitability certification. Added synthetic tests for both directions and extension presence, reorder, omit/append accounts, substituted extension, swapped user accounts, missing manifest member, wrong direction and absent extension claim. Existing Core workflow already discovers this test module. No full checkout or new test execution available in this session; not independently signed. Primary PR ref unchanged; below mandated production-line scope, no pool cap restored, no broadcast.

2026-11-28 staged M5 economics follow-up after 4f45d0c: primary #314 46178809597 remains active source-preparation; SDK artifact 15276309760 only. Primary contextual fixtures now evaluate a three-point exact-input grid (requested/10, requested, requested*10, valid u64 only) through existing same-fixture seven-venue native economics model, with source-slot, manifest, start mint, clock and arithmetic checks. Positive estimated message-fee net can prioritize one initial signed size; otherwise retain requested control. Gross-only/unconverted models cannot displace it. On initial failure retain existing size retry/rollback rules, use original requested input as first fallback when a source-derived recovery plan does not replace candidates. Independent shard audit recomputes the full pre-sign plan and checks first attempted size; existing signed evidence and selected-amount economic recomputation preserved. No extra signed trials on a successful first control, no cross-mint comparisons, no paid fee, priority/funding cost coverage or verified profit claim. Added tests for positive selection, negative/gross-only default, deterministic tie and mismatched source/arithmetic. New staged code not executed in full checkout; live gate unchanged, no pool cap; below mandated milestone scope. PR branch unchanged to preserve active CI.

2026-11-28 staged after 8dc1ba4: primary #314 still in source preparation (SDK artifact 15276309760 only). Independent primary shard now recomputes pre-sign grid for all source-captured controls, including signed rejections, validates original fixture SHA256, manifest, topology and first attempted size. Missing plans explicitly reported; no unsigned or rejected control upgraded. Global CI validates all 140 source identities, shard coverage, acceptance flags, grid arithmetic and deterministic selection; publishes m5-primary-pre-sign-size-research separately from accepted signed economics. Distinct counts of positive modeled candidates with and without signed acceptance, never cross-mint raw-unit sums. Added three summary tests. Full repo testing and new empirical signed evidence pending; primary PR ref preserved, no pool caps or live execution, below mandated implementation scope.

2026-11-28 staged follow-up after b88efff: #314 still active in source preparation; SDK only. Local targeted harness manually copied the exact 4534-character summarize_primary_size_evidence body (matching FNV-1a b057a7f1) from b88efff and passed four unittest methods, including 50 deterministic synthetic 140-route inventories (21000 samples), with 50 corrupted arithmetic inventories rejected. This is not full checkout, native pricing or signed testing. Correct reporting distinction: positive pre-sign route subsequently accepted at a DIFFERENT fallback input must not be counted as signed acceptance of its selected positive size. Add exact accepted input cross-binding to independently audited signed economics at global gate, distinct selected-size/fallback counts, requested control 100000 check, preserve size/economics artifact uploads even after failed global threshold (if generated). Added fallback and randomized tests; modified version not yet exercised in full CI. PR ref unchanged; no profit claim, pool cap or live execution. Below mandated scope.

2026-11-28 staged hardening after 8bed563: primary #314 source-preparation remains active; running job log endpoint returns BlobNotFound, SDK only. Replace per-index bitmap scan with bounded bitwise region selection using authenticated internal and positive/negative extension masks. Standalone module and test copied byte-for-byte from local harness (SHA256 module 858b651e9adfca86d915d0db9d565d4038c599231fa2d504c6b0435e88336dd0; tests 7274d961278341821f444edfc16349b1479d16d4dd316bf626a2483f34f79336). Four local unittest methods passed, including 1200 randomized, 90 boundary and 14 dense cases plus invalid input/extension checks; no signing or native runtime verification. Require full canonical 10136-byte initialized-array layout (legacy adjacent fixture contract unchanged), contextual slot identity, mode-separated DLMM cache keys, signer-derived extension/reauth flags, original manifest binding. Added truncated-array regression and wired pure tests into core. Full integration not tested because private checkout DNS and solders unavailable. No claim of recovered errors or profits. No pool ceiling, live permission or PR advancement. Below mandated milestone scope.

2026-11-28 staged after d4abc16: primary #314 still in source-preparation, SDK only. Local rerun of exact bitmap files (previously recorded SHA256s) passed 4 methods. Extracted primary_economic_size_plan exact 4476 characters FNV-1a bed8ee1d and copied manifest verifier in a standalone harness; 5 tests passed (1000 randomized size comparisons, optional vs baseline exceptions, ties/u64 boundaries and corrupted source/model fields). Mocked native quotes only, no genuine liquidity or signed runtime. Source-capture contextual drift recovery: mode/direction-specific key helper and exactly one fresh read only after an explicit cached DLMM contextual drift error; evict all attempted route cache keys, preserve unrelated/reverse directions, second failure clears rejected route entries. Wrong owner, missing required accounts, transport, malformed/unsafe evidence not retried. Complete ordinary contextual validation still required; record refresh attempts/successes in primary inventory. Added five integration regressions; full suite unavailable in current runtime. No PR advancement, pool ceiling or live approval; below mandated scope.

2026-11-28 staged after 5736fac: #314 source-preparation still active, SDK artifact only. Standalone exact copied cache helper (3222 chars FNV-1a 4313ce30) passed five mocked-capture unit tests: successful refresh, second rejection cleanup, wrong owner no refresh, absent cache no refresh, mode-specific key. Not a full integration run. Source-native fee conversion now distinguishes quote runtime/process unavailability (RuntimeError/OSError) from malformed/unsafe or source-mismatched quote evidence (ValueError still rejects). Missing cost remains unconverted; gross signed evidence can survive unavailable optional fee quotes. Contextual source economic model retains explicit conversion reason. Added two regression methods; new code not executed in full checkout. PR unchanged while active run; no pool ceilings or live approval; below required milestone scope.

## 2026-11-28 — Primary #314 completed; integrated staged batch checkpoint

Exact tested HEAD 09a7a51996b4c293f038253ba456af732de77022, workflow 46178809597, global job 141115023139 success, all ten shards/source/SDK/recent jobs success. Unrestricted primary: 2174 attempted, 2171 authenticated (DAMM v2 711, DLMM 598, Orca 219, PumpSwap 216, AMMv4 79, CLMM 107, CPMM 241), two auth failures and one activation rejection; 1763 newly verified identities (Meteora 1199, Raydium 180, public index 324, Orca 51, CPMM PDA 9), 200 index pages and 327 errors, TIME_BUDGET_REACHED, zero verified index pools withheld. 435 graph routes, 145 distinct candidate starts, 635 distinct selected graph pools, 28 per-start truncations; 144 capture attempts, 140 captured distinct starts, four blocked, five uncaptured starts (four attempted, one unattempted). 113/140 independently accepted signed+rollback controls, 113 distinct starts, 299/369 distinct accepted/selected pools. Rejections DLMM 6037=11, 6036=10, 6039=1, 3005=1; DAMM v2 6003=1 and 6002=1; Orca 6038=1; AMMv4 30=1. Isolated recent probe separately 2/6 accepted, one incremental start, excluded from primary. Economics 98 complete native models, 97 exact signed terminal matches, 68 complete modeled cost, 76 estimated costs converted and 37 unconverted, one positive observed gross, zero positive modeled/estimated net. No paid fee, profit or live execution verified.

Actual downloaded artifacts: original 15280790919, economics 15280334307, mint gaps 15280912282, offline shard 0 15280317743. Local rechecked original hashes/starting mint joins for all 113 economic rows and arithmetic; recomputed all 140 primary fixture file SHA256s and contextual manifest SHA256s from shard archive, and 10 accepted shard 0 receipt hashes + 20 distinct Ed25519 packet signatures using separate Python cryptography verification. This is not full independent replay or cryptographic RPC response attestation. Accepted source slots 475082734–475089575. Route 3H-21 slot 475083743, Orca FHMPTSCoiV5nqJijmkzV7RY72gukBRQaUd4eS2ej5FL2 -> DAMM v2 XAUhcPe6443bcootir42W5Uj2PmLPj1VVcEt8tvK7Ea -> Orca 7BptiqezNPXMaZHxKmZursVeuGQVUrWdeirjawKPJW95; mint 5NJfQ6UQ1LJTxtKLrsZQcbiSUWequSD6aZLNJaN7Zviv, signed planned inputs 100000/8732/75, terminal 101937 matches source model, gross +1937 raw units (+1.937%), recorded 5000-lamport signed-message fee estimate without same-route WSOL conversion, net unknown. Receipt and source hashes match original, positive error absent, negative final instruction index 2 failed, recorded CPI/SPL rollback independently accepted by CI. Do not rank across different mints.

Staged bitmap selector tested using actual #314 source bytes: 213 DLMM legs all equal exhaustive bit enumeration or correct empty-direction rejection, 82 identical paths, 116 proper subsets, 12 require additional genuine arrays, three no initialized array in direction; 987 inspected captured arrays all canonical 10136 bytes. For 21 actual failed DLMM 6036/6037 legs, 16 subsets, two identical, three empty directions, zero new-array-required. Thus no empirical recovery claim; some failures may still need amount-aware liquidity depth, account selection or activation work. Local rerun 14 standalone unittest methods (4 bitmap, 5 context refresh, 5 mocked economic size) passed. Full local checkout blocked by GitHub DNS and solders absent; attempted pip install pinned 0.26.0 unavailable. Latest optional fee failure integration tests not executed; require new exact-HEAD CI. Staged nine commits after 09a7a51 (c9a0765,4f45d0c,6cab1dc,8dc1ba4,b88efff,8bed563,d4abc16,5736fac,2065163) have 734 added production lines across commit diffs, per-commit nonblank/noncomment upper bounds 175/83/90/13/145/12/71/74/17, before excluding docstrings/copied/diagnostics/overlap. Incomplete versus three 1000-line milestone targets. One coherent publication after #314 completed, rather than repeated expensive runs. Preserve unrestricted pool inventory, RPC/packet limits, independent acceptance and live safety gates. Fresh CI must prove integrated behavior; no verified profitability or recovered failure count yet.

2026-11-28 exact 7151b96 CI: Core 46189325841 fast-native-primitives 141116297564 failed two mocked tests in test_m5_three_hop_capture_coverage (fake legs omitted input mint, new direction cache key rejects before fake_capture; 0/4 source routes), subsequent modules were skipped. Correct synthetic route helper to explicit A->X->Y->A topology, no production validation relaxed. Core loop now collects failed module names and exits nonzero after running all listed modules. Primary 46189325835 source-preparation active, SDK passed; do not interrupt. Same-HEAD Blockzilla 46189325896 all nine jobs green, 32/32 independently accepted/64 distinct signatures, 64 modeled samples, 96 candidate samples, 6 six-hop footprints, zero positive modeled net; pair 4/4 audited and 8/8 model samples. Graph 46189325840 genuine signed route accepted, no verified net; bridge 46189325891 411 registered/57 new/43->70 topology starts, no signed claim; clock 46189325890 activation parity pass. Full local checkout unavailable (DNS, solders absent). Local reran exact previous standalone harnesses 14/14 passed; new full source-capture regression not executed.

New M5 fee-conversion topology implementation: indexed complete authenticated pool set, both topological directions, exact one/two-leg WSOL->start path counts, sample three (candidate budget only, not pool inventory restriction), prefer shortest then actual reusable forward route directions then stable keys. Graph and capture inventory retain path plans, not costs. Standalone six tests passed on exact copied module (SHA256 5d9740271b120b23c6a34e9ca743d3708b14aac8e6a082605dface554ee62626) and tests (98d61713f11f8bd2478c8689acf6ec5bce5699a75c4d22e00b5a8d4d7640c7ae); synthetic 1501-pool input retains all 1500 candidate paths counted. Replayed actual #314 graph from artifact 15280317743 (635 selected pool identities) against exhaustive bidirectional topology for all 37 unconverted economics rows, 37/37 exact candidate count/ranking, 30 with direct candidate and 7 with two-leg only. Observed original directed edges alone gave 28 direct/9 two-leg. 35 of 37 signed routes lacked WSOL entirely. 3H-21 had 31 previously observed directed paths; both candidate directions on authenticated pool identities give 148 two-leg hypotheses, original fixture 16 state accounts, top candidate uses an existing forward USDC->start Orca suffix. These are topology hypotheses, NOT same-slot authenticated fee pricing. Next implementation must acquire quote-only auxiliary pool accounts within original contextual RPC batch (<=100), partition and bind independent manifests, preserve signed route account footprint, recompute native cost, and fail closed if unavailable. No current fee estimate or net improvement claim. Staged, not pushed; below mandated three-workstream production scope.

2026-11-28 staged after 822c363: active 7151b96 primary 46189325835 SDK passed, source-preparation active. Implement quote-only one/two-leg fee account capture for primary routes lacking WSOL: one candidate passing directed source preflight is included in the original contextual RPC request, existing Clock and 100-account cap retained, optional path unavailable does not supply a cost. Partition signed route accounts/programs from nested quote-only fixture; independent parent, fee and combined manifest digests plus identical overlapping account bytes and shared slot/Clock. Reuse current native decoder dispatcher with explicit open fee-path kind, reauthenticate DLMM directional evidence and CLMM extension, validate vault fundamentals, prohibit direct hydration. Both pre-sign and signed net fee models use verified supplemental conversion as fallback; no cost imputation, no guaranteed upper bound, no actual signed fee-path proof. Six standalone partition/topology/budget/tamper tests passed using actual manifest helper, module SHA256 b76b1f072b363b11641411a783dc3c3d18d2452df7cae487c5c7d9edd8f2ee55; tests 2d8ca3760c73f4c063b4b896899586680bce229957b69049a57af322cdd1e904. New integration and native quote branches not exercised in complete checkout; solders unavailable. First slice selects one preflight-ready path (up to three topology hypotheses by default), no attempt to recover after contextual auxiliary rejection, no supplemental path for WSOL-containing routes yet. No fresh economics or signed recovery claim; no pool count limit. Staged, not pushed to preserve running primary; below mandated implementation scope.

2026-11-28 staged after a1d25bd: exact active 7151b96 primary 46189325835 source-preparation still running, SDK artifact 15280438151 only. Harden supplemental account acquisition: valid combined read uses one snapshot; if enlarged contextual request fails transport or envelope validation, discard entire response and retry original route keys once, never bind fee data or merge slots. Malformed fee-exclusive values in otherwise valid response disable supplemental partition while retaining route snapshot; missing/malformed route keys remain subject to unchanged strict authentication. Second transport failure propagates. Local exact prior manifest/partition suite 6/6, expanded standalone 11/11 tests (5 new mocked-read methods); module SHA256 8fe6789abfb7d9e9c72abb0079335552fb652821f5ca94af68b3d5aad224fc63, test SHA256 600bcc7c4e2550610c457b368602566b9db31326252995180ff65f6e4005b6e5. No complete checkout or solders, no fresh native pricing or signed recovery. Preserve active run, no branch advancement, no pool cap or live approval; incomplete relative to mandated milestones.

2026-11-28 staged after 6abd784: primary 46189325835 still in source-preparation, only native SDK artifact 15280438151, exact tested PR HEAD 7151b96 unchanged. New independent supplemental fee coverage audit for all 140 controls, including signed rejections. Bind selected fee path to original topology sample, fixture hash, same contextual slot and combined manifest; independently recompute fee scenario via existing native conversion dispatcher using retained contextual Clock. Check every conversion trace amount/mint/venue/pool/slot, terminal cost, safety flags and no paid/exact/upper-bound claims. Distinguish absent/not requested, topology, preflight, combined read, contextual account, clock and native quote blockers. Global aggregation cross-checks original source identities, shard route order and source slots; publishes primary-supplemental-fee-research.json separately from accepted route economics, no summing across different mint denominations or inferred signed success. Existing local manifest/read suite 11/11 passed again, blob hashes ed8a3df13ae7cf4d1dfe98685f7910e302e0da81 and 091c87469dcf08686fb67017127eaf52f633c539 match GitHub. Expanded 17/17 tests passed locally (six new audit tests with mocked native conversion); local new module Git blob 7bd4700f9f11d635c17ee1d9d79464dff93eec23 and test blob 070f8b09c9bc00b9f618a01c66589a5c68922042. Full checkout/solders and native integration still unavailable, no fresh fee model results, below mandated milestone scope. Preserve active primary workflow; no push, no pool count boundary, no live approval.

2026-11-28 user approved moving from pool-volume coverage toward connectivity and profit-oriented research. Primary 46189325835 still active at 7151b96; no interruption. New connectivity-first campaign reserves half existing cross-venue public-index time for tokens without any distinct-pool cycle of length 2–6, prioritizing single-pool tokens with many possible second neighbors. Query all returned eligible address hints without public liquidity threshold or count cap; authenticate each attempted pool via source fork registry refresh; retain all verified identities even when an index token label differs, then full reprobe. Retain unqueried mints, unattempted indexed addresses, errors and stop reason. Broad public-index phase uses remaining original deadline. New source artifacts connectivity-first-source-discovery.json and authenticated-connectivity-coverage.json distinguish registry hint topology from full authenticated topology. Exact shortest cycle detection uses parallel edge counts and multi-source BFS, not economic predictions. Actual #314 archive full authenticated inventory (2171 pools) replay: 1446 mints, 1247 single-pool, 1292 single-neighbor, 195 shortest distinct-pool cycles <=6 (140 length 2, 52 length 3, 3 length 4), 1251 absent. Shortest-length categories are mutually exclusive and not the count of all possible starts at each length. Local new standalone tests 5/5 passed, including 500 randomized graphs vs exhaustive DFS, 1598 verified synthetic admissions with no count cap, rate-limit and deadline handling; local git blobs 50d346368e3c659a2d386a2f7f171cb523a76031 and 6f316fecd979ff5eaf69fa7741fe3837d7967fd9. Actual source discovery integration not run locally (no full checkout/solders); no empirical increase claimed. Separate economic candidate campaign, broader signed 2–6 hop workload and runtime-based control batching still outstanding. Below mandated three-milestone scope; staged only, no live approval.

2026-11-28 primary #315 exact 7151b96 workflow 46189325835 finished failure: source-preparation succeeded (2169 attempted, 2166 authenticated; DAMM 716, DLMM 600, Orca 213, PumpSwap 217, AMMv4 77, CLMM 103, CPMM 240; two auth failures and one activation rejection), 1758 new identities, 435 graph routes/145 candidate starts/627 selected pools, 140 distinct captured starts in 145 attempts, five missing attempted starts. All ten offline jobs failed at audit_primary_size_plans with invalid primary size research source identity, global job 141147243117 skipped. The new filename regex had two backslashes before the period, unlike the correct old audit. Downloaded actual original artifact 15285100795, shard 0 artifact 15285375841: all 140 source row filenames rejected by faulty pattern; all pass shared corrected canonical identity validator; shard 0 has 11/14 runner-reported signed+rollback receipts, 3 prefix rejections (DLMM 6037, AMMv4 30, DAMM 6003), 14/14 fixture hashes match, zero positive pre-sign modeled net samples across its 14 rows. No independent acceptance of #315 yet. Shared strict source identity validator used by both audits prevents divergence, disallows path traversal, noncanonical names and ID mismatch, preserves captured/safety and signed-build gates. Four actual standalone unit tests passed (10000 canonical names), plus 140/140 original and 14/14 shard row identity checks. Local module blob 52d8729d3bdeb71de8fdae18629ce8ae147f3b1d, test 0322df2ca38e33113b57f60278586d5140e0940b. Full local integration remains blocked by solders; no profit claim. Separate profitability campaign and broader multihop/runtime workload still outstanding. Current batch remains incomplete against three 1000-line targets.

2026-11-28 separate economics campaign implementation: after successful coverage source capture, reuse the complete admitted authenticated pool inventory with 3–6-hop per-anchor search, 4 candidate cycles/10k edge visits per anchor per length, independent length interleaving, exclusion of exact primary controls, WSOL and novel-start prioritization, explicit 720-second soft source runtime budget including search (first quarter reserved for graph traversal). Candidate sampling is not a pool cap. Capture genuine contextual fixtures with existing generic source capture, supplemental fee paths, manifest and Clock, separate directory. Separate CI job downloads pinned native SDK and source artifacts, 900-second pricing and 900-second signing soft budgets; eight discrete sizes (10k to 30m raw units), reuse contextual model with explicit optional grid preserving old primary 3-size behavior. Only positive estimated message-fee net models reach signature attempts; rank raw net within identical starting mint only, round robin other mints; recompute size plan before signing. Use isolated generic 3–6-hop signer, DLMM clock alignment, shared independent signed CPI/SPL/rollback verifier and distinct signature reservation. Retain source and pricing/attempt artifacts separate from primary acceptance gate. Tests 5/5 standalone passed (mocked graph and economics, no real native quote/signer); local Git module blob fe888c31ee4397b945e762f6ca1723d30964da8e, test 8644f5c67296cb7fa34243c712b5e3aacc5883be. Actual #315 shard 0 also independently checked 22 distinct Ed25519 packet signatures and packet SHA256 hashes, gross positive 3H-21 +560 raw units, unconverted fees, no positive modeled net in that shard; not full signed acceptance. Separate campaign is not exhaustive, has no fresh source/quote/signed evidence yet, and does not yet cover two-hop generic capture or remove fixed primary coverage control count. No actual paid cost or positive net verified; priority fees and account funding excluded. No live approval. Batch remains incomplete vs mandatory production scope.

2026-11-28 economic campaign artifact isolation: separate source artifact m5-economic-source-fixtures and separate offline output, so ten primary coverage shards do not download supplemental fixtures. Supplemental source step failure does not block coverage, but absent artifact or incomplete/corrupt source inventory is a hard failure in the economic job. Validate candidate count, contiguous canonical IDs, blocked/captured states, unattempted count, stop reason and manifest/slot identities before pricing. Expanded economic module tests 6/6 passed locally, Git module blob 13e987fc02a8ffc3c249aa3adeffee0687ade96f and test blob 31542a3f16a3eea53b0475b1070cf3d17f4ceec5. Actual copied explicit-grid function fingerprint d6939243 (4864 characters), previous five mocked size tests passed (including 1000 randomized grids), explicit 8-size grid selected expected 3m raw amount and six invalid grids rejected; repository regression added. Full native/Surfpool integration not locally executed; source and signing deadlines are soft between attempts. Staged coherent batch for publication after completed #315, no profitability or live approval.

## 2026-11-30 — archived non-WSOL PumpSwap native model and wider capture budget

At staging 50e8013372b6b19a4d8e316d60fb5ed9373c7b97 core run 46528618679 passed 510 tests/51 modules; independent EC-00105 replay audit 46528618732 accepted four distinct original/replay packets and exact terminal1007148618/net11345370 at input995312500. #329 replay 46528618658 recovered 0/10, 23 audited signatures. Raw replay artifacts show 3H-24 new exact target201 reached Orca6036; 3H-105 target8 reached final DLMM6039; 3H-32 reached second-leg DLMM6039. Three first-leg zero-capacity failures unchanged. No fresh source capture in those replays. Primary PR run 46527899399 still in progress at the time of this batch.

Pinned #329 economic report: 784 of 1853 sample models blocked: DLMM258, PumpSwap191, Orca107, CPMM107, DAMM54, CLMM51, AMMv4 16. Of PumpSwap blockers, 184 involve noncanonical creator-free non-WSOL quote pools, as observed from the captured source proofs; effective fee parity not yet established. Existing source decoder recognizes authenticated noncanonical flat fees. Official Pump fee and V2 documentation supports the flat-fee/quote-denominated hypothesis: https://github.com/pump-fun/pump-public-docs/blob/main/docs/FEE_PROGRAM_README.md and https://github.com/pump-fun/pump-public-docs/blob/main/docs/instructions/PUMP_SWAP_TRADE_V2.md. Scope remains deliberately experimental, explicit opt-in only, requires creator-free noncanonical source mode, zero special/override flags, source-selected flat fees, positive output and exact budget consumption. Uses existing quote engines and contextual 2–6-leg native chain, not another quote coordinator. No ordinary economic ranking or live execution.

New pinned experiment reprices all 191 previously PumpSwap-blocked sample observations, selects up to four complete native-model controls covering buy/sell and short/long hop classes (only if genuinely eligible, no cross-mint raw-net ranking), runs existing disconnected signer with exact retained Clock, and independently reopens source, plan and packet evidence including CPI/SPL/rollback and actual per-leg amount comparison in separate job. Source and original economic artifacts SHA256-pinned; exact plan recomputed, prior accepted/rejected signature partitions reserved. No new opportunities counted. CI pending. Native parity across the newly attempted mode is explicitly unverified.

Fresh primary economic source budget default increases 1200→1800 seconds, same two workers, shared pacing and unrestricted admitted pool population; intended increase in search coverage, not proven throughput speedup. No change to source auth, 100-key/packet bounds or 140 primary controls. Core now includes omitted prefix, directional fee and rounding regressions. Full local checkout/test execution remains unavailable; three 1000-line target not achieved. No live execution.

## 2026-11-30 — non-WSOL PumpSwap parity and fresh campaign integration

Staging fba292befcc880895fff643d62a3792299576169: all 12 workflows green, core 528 tests / 54 modules (46530746892). #329 experimental 46530746687 independently rechecked 191 previously blocked samples / 21 routes; 100 complete samples / 16 routes; zero positive estimated net samples under prior fee policy. Three selected controls: EC-00034 six-hop sell slot475912781 input100000000 -> terminal41000285, tested pool CtjjotqsmtpLKtzdJiQGzm7S84JyCFx49XYvf9fFCC95 input100000000 ->2908; EC-00024 six-hop buy slot475912324 input300000 -> terminal138704, tested pools CQKEyp9HFUChidtERa3o3wpBUm2Nonmykcz5E9fPfMyt input300000 ->13947727 and 9sagDqaXouFEUTwDdev5vbcwdCMa5wUv4bjGNuB9SY42 input6 ->28075. Both full native/execution time leg and terminal parity, positive and negative signed packets independently audited, four distinct new packets. Both negative modeled economics. EC-00115 two-hop short-buy preparation blocked by absent protocol_fee_recipient_token_account, no signed packet. Plan SHA256 2e13d5a46acac29ffed51a3a00adb791c44c67552d050d7b352654291c34717a; audit b6f402259d7f8e3f187d0565bf5786e380521dbfb234921e5d5cd2dfcb252f29; artifacts 15433300144 and 15433270805. No fresh source/independent SVM or profit claim.

New capture selects first actual authenticated protocol recipient quote-mint ATA among configured wallets in a single batched preflight, verifies the selected bytes and authority against final source inventory before signing, retains explicit missing state. No invented destination. Fresh economic campaign explicitly opts into SOURCE_AUTHENTICATED_NON_WSOL_FLAT_RESEARCH_V1: existing full native models unchanged; only legacy PumpSwap-blocked samples can use complete source-selected alternate mode. Keep legacy archived behavior intact. Bind policy through size grids/refinement, rank, reprice, signed comparison, fresh long-hop coverage and independent audit. Source quote mode remains modeled, not protocol-exact. Expand formerly unconvertible fee paths only on expanded candidates using authenticated WSOL forward/supplemental source bytes; same cost policy on signed message estimates and priority scenarios. Unknown costs remain unknown. Separate expanded positive estimated net AND exact native parity count. EC-00090 archived two-hop gross +468450 at 30m input/30468450 output, prior cost unknown, same source supplemental DAMM v2 -> non-WSOL PumpSwap; pinned targeted reprice/isolated short-control CI excludes it from original campaign and new opportunities. No actual new net result until CI. Prior primary run 46527899399 remains source-preparation in progress; PR unchanged to avoid interrupting or duplicating fresh capture. Local checkout/test integration not available; below three x1000 qualifying source lines. No live execution.

## 2026-11-30 — source-clock DLMM capacity sizing in fresh economic campaign

At b423182d6ea8930f881ca1bec886debe0546df9d staging all 12 workflows passed; core 531 tests/54 modules (46533857116). EC-00090 archived two-hop signed control (46533857082 job142254511877 artifact15433725048) accepted positive and rollback packets with exact source/native amounts 30000000 ->5985104 ->30468450 at source slot475914756. Gross468450; 5000 lamport estimated message cost converted through DAMM v2 DHVv1uj6vqX1xy331nN8adhL8QmhbDc2E2D32BQXDkbj -> PumpSwap 9tNJMBn9C4vJt7otbcRdDjSgy83C6q1fSa5HfcAs3HUc =14332426 start units, net -13863976. All five priority scenarios negative. Short result SHA256 26d037e46f8315a9a7e5cff7f5f88ec2b6daa181883c9b9726554408a5d42939; receipt 6aaa9467511a725801dac481ffb8c353600249b565ec51cb8fd2454d6cf0cedf. Reconciliation in signing job, not separate SVM or cross-job verification. Existing independent flat-mode audit 2/3 accepted, 4 distinct packets, 0/10 historical rejected-control recovery. No new positive-net result.

Archived #329 economic source artifact shows 258 DLMM-blocked size samples over 44 routes (16 with no complete model), including small rounded-zero inputs and excessive input relative to bounded captured bins. Implement contextual native fill targets using exact retained MM/processed/open layer input arithmetic and actual source-clock fees, validate each via existing quote_bins engine (no price interpolation, no fabricated bin or order liquidity). For up to two observed blocked legs per route, at most three targets each, bounded measured prefix search maps native target inputs to actual starting sizes, requiring complete full native chain before adding up to six new samples. Preserve source mint/vault size bound and all original grids; fresh economic campaign opts in, archive replay old default unchanged. Native target metadata and size-grid recomputation bound into independent audit. New pinned #329 campaign reprices original DLMM-blocked routes, signs eligible new ranked positives or nonpositive 4–6-hop controls at retained Clock, and independently reopens the plan/packet evidence in a separate no-simulator job. No new positive results or recovered routes claimed until CI.

PR primary 46527899399 still source preparation in progress; staged rather than restarting. Full local repo tests unavailable, three x1000 source-line target not met. No live execution.

## 2026-12-01 — PR #1 d48bd791 promoted; timestamp DLMM activation controls

Staging d48bd791 completed 15/15 workflows, core 541 tests/55 invocations. Primary #331 dust 46758879393 artifact15547072950: 57 new complete samples over29 routes, zero previously entirely unpriced routes recovered; 3/3 signed controls with exact native parity, zero positive estimated net. Footprint-aware archive 46758879227 artifact15546944212: 3/3 signed+rollback controls, all source terminal matches, six distinct packets; EC-00029 actual59 resolved keys versus rejected EC-00034 actual68. Historical #327 46758879233 independently accepted all three original controls. d48bd791 fast-forwarded to PR #1 without merge. Fresh PR core, graph, bridge, DLMM Clock experiment green; primary 46761767448 and Blockzilla 46761767389 still in progress during this audit. Fresh graph artifact15548698705, slot476337759, 100000 -> 99153 source indicative and signed terminal, four-leg independent rollback accepted, no full native parity/economic certification. Bridge artifact15548449313 authenticated57 new pools topology43->70. DLMM historical slot alignment artifact15548356577 accepted after slot travel, not numeric source Clock parity.

Archived #331 inventory raw account audit: five timestamp-activated DLMM route instances (EC87,113,123,157,174); two unique customizable pools D212j6ejH145U5TcEz9BXeENR5eip9itNcUPJbj1B5jd and DJ8qzBm3ZoRi4YiVmpiLBBuc67cq737vqaTNbMRJGcvZ. EC123 Clock +2 blocked; EC87/174 no costed native sample. EC113 slot475990567 source Clock1796091576, 2000000 ->1299514 estimated net -585481857, EC157 slot475992071 Clock1796091952 3162 ->89926 estimated net -50706. All five fixture SHA256 matched original inventory. Existing slot-only gate rejected timestamp activation before signing. New contextual replay checks source LbPair status and ordinary activation eligibility at the retained usable Clock (no privileged signer); applies the same venue-owned eligibility to explicit contextual quote and matching source-fee valuation, and stable signed Clock comparison. Historical no-context and mismatched-timestamp fee scenario semantics preserved; noncontextual slot-only aligner remains conservative. New archive plan selects exact original costed nonpositive controls, reopens all relevant source fixtures, uses existing signing/rollback and independent audit, retains rejections. New timestamp receipt evidence independently checked; no acceptance claimed until CI. No change to fee/curve math or pool discovery cap. Full local checkout unavailable, three x1000 production target incomplete. Stage while fresh PR campaign runs. No broadcast.

## 2026-12-01 — timestamp controls accepted; versioned native range refinement

Staging 68fac496 completed 16/17 workflows. Core 46765067109 ran 542 tests/55 invocations, one error: historical mocked signed-time comparison omitted source Clock.slot and did not accept the new quote argument. Production timestamp experiment 46765067046 independently accepted both controls with native terminal/leg parity and rollback (artifact15550915946). EC113 source475990567 inputs [2000000,1466,11033,1,12] ->1299514, estimated net -585481857, 54 resolved keys, 184618 CU; EC157 source475992071 inputs [3162,8,6,5565] ->89926, net -50706, 39 keys, 114632 CU. #329 capacity 46765067307 artifact15550221942 now 3/3 signed+rollback/native parity; previously blocked EC108 slot475915367 inputs [186,3003,7,84,4] ->8324, net -960262, 45 keys, 123326 CU. Local Ed25519 and SHA256 verified six distinct retained positive/rollback packets from artifacts15550843048/15549557834/15550870846. No positive estimated net. CLMM order model artifact15550385857 is indicative only. PR d48bd791 primary 46761767448 remains source-preparation in progress; other five workflows green. No restart/promote while fresh campaign runs.

New V3 policy reuses existing native dust/prefix target search for range and retained tick/price coverage failures, probes bounded integer smaller sizes (and both directions for ambiguous DAMM invalid amount), actual native leg measurements and complete native chain only. Preserves V1/V2 archived grids and existing source mint bound, no interpolated prices. V3 fresh campaign applies DLMM capacity, dust then range refinements; independent audit reconstructs each metadata partition and grid. Archived #331 experiment targets509 original blocked samples over77 routes (DLMM372, DAMM60, Orca52, CLMM25) and separates DLMM/range recovered samples; independently reopens underlying DLMM blocker reasons, signs isolated selected native controls with existing rollback gate, rechecks original samples and packets. Fixed signed-time regression mock to assert source slot42, execution slot1, no change to production safety gate. New exact-SHA CI not yet verified, full local checkout unavailable. No fee/curve formula change or new profit claim. Three x1000 production scope incomplete. No broadcast.

## 2026-12-01 — V3 range evidence accepted; source-only continuous economics bridge

Staging 1d0c82ee completed17/17 workflows, core46772813707 passed544 tests/55 invocations. Range workflow46772813839 artifact15555050265 independently accepted 3/3 signed/rollback controls and all native execution leg/terminal parity. EC27 slot475987386 38750000->29041234 net -36244380619; EC58 slot475988633 1250000000->742638349 net -87441519687; EC49 slot475988291 36870116->7159647 net -2542020301. 31 additional native range samples across14 routes, zero new positive or previously entirely unpriced routes. Underlying DLMM blockers from original bytes: 261 insufficient captured bin capacity and111 zero output in funded bin. No new source capture in archival experiments. PR d48bd791 primary46761767448 still source preparation; all other five PR workflows green. Preserve running campaign.

New opt-in continuous_source_scanner --shadow-economics uses unrestricted authenticated supplied registry hints, existing all-length candidate search, contextual capture and common native economic grid, with configurable route workload (not pool cap), elapsed time, observed local source slot lag and publication-time recheck. Separates historical modeled positives from within-local-slot-budget positives; neither is profit or mainnet bank attestation. Explicit source-backed local endpoint required, no account writes or signing. Every scan retains distinct source inventory/journal, fixture hashes, pricing rows and lag observations; independent audit reopens all captured fixtures and reprices attempted rows, rederives rank and freshness. This is a research bridge, not streaming RPC/indexing, not proof of fresh economic readiness, not M6 production deployment; no new paid RPC budget authorization. Existing offline pricing uses same extracted function, no fee math changed. New bounded CI smoke and separate audit pending. Three x1000 target incomplete; full local checkout unavailable. No broadcast.

## 2026-12-01 — #332 fresh primary accepted; inline shadow pricing and original positive preparation replay

PR d48bd791 primary46761767448 completed21/21 jobs; all six PR workflows green. Source pool inventory2223 authenticated, 3264 sampled economic candidates,228 capture attempts221 captured3036 unattempted; 132/140 three-hop accepted,123 complete native models with terminal match,121 complete cost models,124 converted fee estimates,0 positive estimated net. Economic report15557823931 and audit15557739837 independently recomputed221 plans/2970 samples/1866 complete/1838 costed;179 complete routes174 costed42 unpriced. Sole positive EC-00102 amount3162->243282 gross240120 fee142984 net97136, source476364937 Clock476364938 unix1796171763, four-hop DLMM/Orca/DLMM/DAMM, original attempt preparation ValueError with no retained diagnostic or signed packet. Fixture SHA256 2b79360d477a6af626cadc74d9834c60129a73486303386cdedc6c6f96706019; source manifest92f39b5d1c036569628d7033b1de3b71766ba995a2b1f8d57507511e25503b6d. First pool D212j6ejH145U5TcEz9BXeENR5eip9itNcUPJbj1B5jd timestamp mode; likely old activation gate, exact original exception unknown. Fresh controls audit15557558217 accepted3/3 with source terminal matches, six packets, locally verified SHA256 and Ed25519; 4h200000->145768 slot476361821, 5h17320508->3192808 slot476362854, 6h30000000->16489641 slot476362508. Cross-campaign audit15557859980 partition354 distinct. No verified positive economic execution or profit.

Staging d81406d5 all12 workflows green. First shadow smoke46778594155 source15555826984/audit15555632436: 409 authenticated pools774 candidates3 captured, 35 samples33 complete/costed, zero positives. Postquote slot lag65,41,20 (budget16), all three stale; final slot476367211. Prior primary finished; fast-forwarded PR #1 to d81406d5 without merge. New V2 shadow uses sequential post-capture callback to price immediately, records route-local observation and final freshness counts separately; captures all supplied hints without numerical pool cap; source-eligible timestamp activation can enter discovery with strict contextual quote/signed gate still required. Independent audit rederives native grid and local publication evidence; prior V1 report audit preserved. Positive shadow models get explicit hypothetical 400k CU requested-limit sensitivity at existing five micro-lamport/CU scenarios; every non-WSOL fee independently repriced at original Clock; not observed compute or live fee quote, no rank promotion. Pinned #332 replay uses three artifact digests, original sample/fixture/activation and existing isolated signer/rollback cross-job auditor; no new source capture or positive acceptance until CI. Full local integration unavailable, no new fee curve formula; three x1000 target incomplete. No paid RPC upgrade, persistent registry, or live execution.

## 2026-12-01 — #332 positive source Clock replay accepted; continuous rotation and signed handoff

Staging c01f8fe0 all13 workflows green. Exact pinned EC-00102 control46799079196 independent audit15566585563 accepted1/1 with all native execution leg and terminal matches, contextual timestamp delta0, all SPL/CPI boundaries, atomic rollback,41 resolved keys,115419 CU,490-byte signed and negative packets. Source476364937 Clock476364938 unix1796171763, DLMM/Orca/DLMM/DAMM pools D212j6ejH145U5TcEz9BXeENR5eip9itNcUPJbj1B5jd,4tgA77vUnDaTADqGJYhJYT1Qf8nnukxFGohoXR3tzPau,3h3o7TqTuHgZUs4jwUYdDc6L3BVhQ5mHVBUzwhbWL8SJ,DEGN92EGHuV3gKwzuF7j2G6Dg9UXhKpECw2eN6uuyD9R. Inputs3162,8,6,13546 ->243282, gross240120 fee142984 modeled net97136. Receipt SHA256 af459d6118b3d3c18296c88ea62f96abfbcba28f7839f48bed43a074926ee6c0 and both wire hashes/Ed25519 verified locally. Hypothetical requested127000 CU, priority rates0/1000/10000/100000/1000000 net97136/93591/60897/-263280/-3236415. Fee conversion includes modeled DLMM, not a guaranteed upper bound or paid fee. Archived source, no new opportunity or profit verification. Shadow46799079149 audit15565706888/evidence15566585732: 409 pools774 candidates3 captured/quoted,35 samples33 complete/costed,0 positive. Local lag9/10/12 slots after pricing vs prior65/41/20;3/3 within16 immediately,1/3 final slot476411153. Separate runs, no same-bank or independent upstream RPC attestation. PR d81406d5 primary46798568316 source preparation remains running, other five green; no promotion to avoid cancellation.

New batch rotates canonical full candidate manifest by cumulative attempted count within a scanner process (not pool cap), retains pre-rotation digest and actual attempted route identities; independent series audit reopens each scan, validates rotation and reports overlap, captures and quotes fresh routes rather than reusing state. Restart resets rotation; changes to candidate population may cause repeats. New #332 retained-range V3 experiment uses pinned original artifacts and existing V3 native pricing on583 blocked samples91 routes (DLMM424, CLMM56, Orca56, DAMM47); original overlapping samples unchanged, new complete only, signed/audited selected control; not new fee/curve math. Repeated two-scan CI with independent series audit selects a within-slot-budget modeled positive or costed nonpositive long-hop control, prefers unsigned footprint-compatible candidates, sends only retained bytes to source-disconnected signing job and distinct independent audit job; shared native control engine, no duplicate compiler or live signing. All new behavior pending exact-SHA CI. Full local integration unavailable, three x1000 scope incomplete. No paid RPC upgrade or live execution.


## 2026-12-15 — DAMM promotion; DLMM retained-capacity research

The 19 staging push workflows at 1c5e1bfd2d554fa164919ec9fc8b29e2113aafcd completed successfully; core 556 tests. Actual retained staging audits: DLMM capacity 16845596898 (39 additional complete samples, 3/3 independent signed native-parity controls), #332 range 16846645568 (34 additional samples, 3/3 controls), #332 archived positive replay 16846326483 (1/1), shadow series 16846646339 (six distinct routes, six within quote slot budget, one at publication), shadow signed audit 16845757494. Archived controls are not fresh profitable opportunities. Fast-forwarded PR #1 to 1c5e1bf without merge; fresh primary 49496468555 in progress at checkpoint. Do not cancel or re-promote during that run.

December 9 primary source artifact 16339154816 and actual shard metrics: five failed first-leg DLMM captured windows (3H-43/98/139/55/247) contain zero gross MM output and no matching orders; 3H-116, pool 37ihwoH4Pe2NDTVNfoWGzgJHTFKRn7jkWAc8StRNXVAa, source slot 479547700, funded bin -467 holds one gross output unit. Captured Clock 479547701, modeled fee rate 100000/1e9, rounded output fee one, net ceiling zero. These are retained window bounds, not universal liquidity or exact runtime fee proof. Other two failures not recovered. New source-clock per-bin fee ceiling shares production rounding, rejects unknown paths/matching orders; primary capture prefers fresh fragile-direction alternatives across starts, economics adds versioned V3 capacity preference without deleting candidates; independent primary audit reopens the source fixtures before a matching signed failure can suppress a retry. Fee-zero retry suppression requires a matching rederived contextual Clock selection (not execution-clock cryptographic attestation). Existing historical policy remains supported. Added pinned-source CI regression, no new paid RPC or mainnet writes. New staged implementation exact-SHA checks pending. Full local checkout blocked by DNS; three ×1000 qualifying-line target incomplete. M5 native economics, throughput, freshness, and fresh signed acceptance remain open.


## 2026-12-15 — Fresh positive acceptance; capture CPU efficiency batch

Promoted green 4c0af4fbee1e3d701105e8841cb2d518f1b3ee14 to PR #1, no merge. Staging 22/22 workflows passed, core 564 tests, original six retained DLMM directional source regressions artifact16857914827. Primary 1c5e1bf all six PR workflows passed; main primary 49496468555 21/21 jobs: 2227 authenticated pools (DAMM781 DLMM631 Orca205 PumpSwap198 AMMv4 71 CLMM99 CPMM242), 582 sampled triangles/194 starts, 140 selected/163 total capture attempts. 131/140 signed and independently rollback accepted, 122 native terminal matches, 114 complete source cost models, 116 converted estimates, 0 positive primary estimated net. Eight DLMM failures and one Orca; no DAMM failures in this different source campaign (not an isolated causal test). Separate economics 3266 candidates, 225 attempts,220 captured,3041 unattempted, five blocked; 1814.682 sec with two workers. 144 complete/138 costed/76 unpriced,2774 grid samples/1473 complete/1422 costed. Fresh long-hop three controls accepted, all native terminal matches; audit16869555136. Signature partition356 distinct packets (artifact16868149290). Shadow latest staging 2 scans6 distinct/6 quote-time fresh/2 publication-time fresh, one separately accepted nonpositive control.

EC-00137 source481767762 Clock481767763 unix1797330044, start AMUgSjmdFsS8Y3JeL32u7A45Fpt8YF9xKaiwW5uGHdXk, 6 decimals, DLMM D212j6ejH145U5TcEz9BXeENR5eip9itNcUPJbj1B5jd -> Orca 4tgA77vUnDaTADqGJYhJYT1Qf8nnukxFGohoXR3tzPau -> DLMM 84mvixGWxkyPyiiBCveUnb6B725Cg3mYEXEfZT8zY6Ar -> DAMM DEGN92EGHuV3gKwzuF7j2G6Dg9UXhKpECw2eN6uuyD9R. Inputs3162,8,6,5565 ->117320; gross114158, modeled base fee107140, net7018. Independent audit16866974750 and original receipt/report16867743371; receipt b13000a4147a0f839048d323dbda0165916adb68aa4ebfccdc91d72f3744d589; fixture816bc04589fc9e1f23c417a94a2f039f7a9194922129d6171a344b65abfe9f58; manifest8e67f495ad93d56b53897b5711f44f45199a952dc6c1063d0bfe6cf587fe55c4. All signed native leg outputs and CPI boundaries matched, exact contextual timestamp replay, negative instruction3 Custom6002 rollback verified. 114665 CU, 487 bytes, 39 resolved keys. Estimated fees are modeled, including DLMM supplemental fee conversion; no paid network costs, profit or independent SVM replay.

Next staged batch: verified-manifest scope hashes original canonical JSON once per pricing grid, compares entire manifest payload with independently retained strict structural copy every later check, rejects mutations including bool/int, no noncanonical float shortcut or cross-fixture/audit cache. Lazy monotone heap gives identical deterministic candidate ordering to original repeated min scans; fee topology sampling computes full product counts while retaining mathematically equivalent top-k and diverse external/two-leg paths, no pool or candidate cap. Original sampling/ordering policy unchanged. Unit equivalence tests compare exhaustive reference; new CI profiles retained real manifest and 3266 actual candidates and replays accepted EC-00137 through existing source-disconnected signer and separate four-packet audit, not a fresh opportunity. Native protocol formulas unchanged. Full local checkout unavailable (DNS/solders); three x1000 scope incomplete and throughput gain not yet measured on fresh RPC. PR fresh primary 49576845841 active, preserve it. No paid RPC, persistent registry or live execution.


## 2026-12-15 — Validated CPU batch; native integer boundaries and fresh executable capture

Staging 757011e94f303fdc3870bc037869e569308a080f all 16 workflows passed, core 571/571. Retained EC-00137 replay 49578134035 audit16899346620 independently rechecked original and replay positive/negative pairs (4 distinct packets), terminal117320, estimated net7018 at source481767762, exact native execution leg and rollback parity. CPU profile16897568662 100 checks full0.017560602s scoped0.00645149s (2.72x), 3266 candidate ordering1.18384s. CPU only, not measured fresh RPC throughput. PR 4c0af4f primary49576845841 still source-preparing at inspection; deliberately not promoted to avoid restarting.

Dec15 run49496468555 actual pricing artifact16867743371: 1301 unavailable samples (251 contextual Clock unavailable; 1050 native blocked, including 514 DLMM,124 PumpSwap tier/mode,91 CPMM dust,20 AMMv4 dust,99 DAMM SDK invalid output/range errors; other Orca/CLMM blockers). Original source bytes from Dec9 fixture inventory16339154816 establish ProgramData raw sizes ranging ~0.79MB to 10MiB; Orca 10MiB, DLMM/DAMM ~2.2MB. Native V4 integer boundary targets derive exact ceil-fee AMMv4 inverse from same retained adjusted reserves and native fraction, validate forward output and preceding amount; use retained concentrated DAMM curve boundary as SDK probe seeds only (no gross fee capacity inference), skip zero-gross concentrated range. Wire V4 into fresh economic sizing and independent grid recomputation; V1–V3 archived policies unchanged. Added pinned Dec15 source repricing and shared offline signed control + distinct audit workflow; overlap samples unchanged, new complete samples count only after native proof, positive and nonpositive controls remain separate. No new signed acceptance or pricing recovery until CI.

Capture: economic worker-local ProgramData length-only hints group fresh complete accounts up to 4MiB expected raw bytes (unknown/oversize individually). Re-read all program pointers and complete executable bytes each fixture; only explicit response-size failure splits to singles, no throttle or auth failure bypass. No program-byte cache or source-bank attestation; retained fresh read plan and byte lengths checked against exact source bytes, program/ELF digests independently computed in hydrate precheck and signed packet audit. Historical fixtures remain unchanged, new inventory explicitly declares program read policy. RPC pacing and 100-account max unchanged. Actual RPC savings pending fresh source run; recorded attempts not upstream attested. No registry persistence or live execution. Full local integration not available, 3x1000 qualifying-line scope incomplete.


## 2026-12-15 — Native boundary acceptance and observed DLMM targets

Staging 3d41d99cc83bec3cb49bb3b7f365ff1f8f8c0ee7 all 23 workflows passed; core 577/577. Archived native boundary replay 49588135235 plan16901669929 and independent audit16904730967: 119 blocked samples across 24 routes, 14 additional complete samples across seven already-priced routes, no newly priced routes or positive net candidates. Three isolated 4/5/6-hop controls accepted with exact native leg and rollback parity; EC-00119 six-hop slot481767179 input296875000 ->223813298; EC-00023 five-hop slot481763544 input262 ->156. No new fresh opportunity. Shadow run49588135045 evidence16905430327 audit16902822857: two scans, six distinct captured, five complete/costed routes, 60 complete samples, all six fresh at quote time, two at publication, zero positive model candidates. ProgramData recorded full-account read attempts13 vs singleton baseline15, no independent upstream count attestation; source capture elapsed24.931s and30.091s for three attempts each, not controlled throughput comparison. Separate shadow signed audit16905291314. PR primary49576845841 still source-preparing at inspection; do not promote/cancel while running.

New observed-boundary V5 source economics policy retains old V1–V4 recomputation. DLMM uses actual blocked leg inputs to propose bounded cumulative layer-edge and nearby integer probes, forwards every target through existing authenticated per-bin fee and order-layer quote; choose at most six native targets and three complete-chain candidate sizes per leg, no inferred price or amount guaranteed. Rebuild all selected source model grids from original bytes. Fresh campaign uses V5; retained Dec15 experiment selects 514 DLMM-blocked native samples, recomputes underlying reasons and source-target refinements, selects eligible positive/nonpositive long-hop controls through existing isolated signed runner and independent audit. Actual recovery and acceptance pending CI. Whirlpool canonical direction preflight reads oracle authentication and presence once (removes duplicate RPC); contextual capture rechecks mode and retained account presence and bytes, cached mode/presence mismatch triggers existing bounded refresh. Signed independent audit verifies oracle identity, source bytes and compiled instruction membership, no source absence or bank attestation. Historical fixture formats unchanged. No pool cap, paid RPC or registry persistence, no live execution. Full local integration unavailable; three x1000 qualifying-line requirement incomplete.


## 2026-12-15 — V5 integration regression repair and exact policy comparison

Staging e3b6670da0c9cde22e8a7d7812eef7a6044f9e65: 19/25 workflows passed, core 579 tests. Six native refinement replays failed before simulation due to UnboundLocalError (V5 constant imported later in shared _economic_size_plan). Fresh shadow run49593730657 source16905583262 native audit16907001626 signed audit16908280016: 409 authenticated pools; two scans/6 distinct captured,5 complete and costed routes/60 complete samples,6/6 fresh at quote and2/6 publication,0 positive modeled candidates. Recorded ProgramData full-account attempts13 vs15; four oracle observations for nonadaptive absent PDAs. Signed shadow EC-00002 slot481880211, AMMv4 95512Hcjd8ZkjyYninGBBuhwsLrA5sF3Xto8ehtEwyXb -> DAMM pSZcg61mLXVcmuzSZARkosKCCkGfbQxDrJ5Utrpp1tg -> Orca 2e3WeM4WwdEqwTtRnWN3gJSbhNg1P6Aj2y7kEdfrYbix -> DAMM 8Pm2kZpnxD3hoMmt4bjStX2Pw2Z9abpbHzZxMPqxPmie, 100000 ->90793790 ->5295 ->5291 ->75554 WSOL, Clock481880212 unix1797353559, exact native leg parity, independent CPI/rollback and oracle instruction membership. No independent SVM or source bank attestation.

Fix resolves all refinement phases before native pricing; historical V1–V4 behavior unchanged. Direct mocked shared sizing regression covers disabled plus V1–V5, measured sample merge and tampered metadata; add oracle tests to core workflow. V5 retained replay also recomputes V4 on identical bytes and requires shared quotes identical; reports V5-only and V4-only complete sizes, newly priced/lost routes, best positive samples. Prefer V5-exclusive nonpositive signed controls; preserve original positive rank. Independent auditor recomputes policy comparison and binds selected size classification; fresh V5 blocked pricing exceptions must reproduce independently. Maintenance and stronger coverage attribution, no new venue formula or measured throughput gain. PR 4c0af4f primary49576845841 active at inspection, not promoted. No pool caps, paid RPC, source persistence or live execution. Full local integration unavailable; 3x1000 scope incomplete.


## 2026-12-15 — V5 independently accepted; downstream constant-product targets and DLMM source read batching

Staging a6eea976d2d75957425c6d5129d58d1dc53d3253 passed all 18 workflows, core587/587. V5 replay49599070575 plan16906364713 audit16908756646: 514 original blocked DLMM samples across67 routes (451 bounded exact input/output unavailable,63 funded-bin nonpositive output);33 complete new samples versus original campaign across24 already-priceable routes; same-fixture V4/V5 comparison42 V5-only,13 V4-only complete sizes (net+29), no newly priced or lost routes, no positive candidates. Independent 3/3 V5-exclusive controls native output and rollback parity: EC-00032 four-hop slot481763987 input32187 ->8702, EC-00078 five-hop slot481765677 input136146762232177 ->9073926256545, EC-00039 six-hop slot481764219 input1334871198354 ->1125715690725; all estimated net nonpositive. Fresh shadow49599070639 audit16908798829, signed16909226560 independently accepted; two successful scans six distinct attempted routes. Primary PR4c0af4f source job152657117948 still running, do not promote/cancel.

New V6 versioned sizing derives up to five extra same-mint downstream input targets from original blocked-next-leg observations for CPMM/AMMv4 dust, runs existing integer inverse and native forward quote, prioritizes measured target sizes but requires complete chain. A downstream blocked input is not proof of fill/capacity. Original V1–V5 remain supported; V6 fresh workflow wired and retained Dec15 comparison with V5 independently recomputes shared quotes, both unique-size populations and newly/lost complete routes; selected new sizes use existing isolated signer and rollback auditor. Actual recoveries and signed parity pending CI; no protocol formula changed. DLMM bitmap preflight optionally reads linked oracle together with authenticated arrays, authenticates linked identity from fresh pool plan, verifies account encoding/owner/discriminator/observation bounds; final contextual read independently reauthenticates current oracle bytes, path and instruction position. One fewer request in normal bitmap preflight, actual fresh savings not yet measured. No new pool cap, paid RPC, persisted registry, broadcast or live execution. Full local integration unavailable; three x1000 qualifying-line target incomplete.


## 2026-12-15 — Fresh primary acceptance, V6 promotion, two-slot positive fee research

Primary PR4c0af4fbee1e3d701105e8841cb2d518f1b3ee14 run49576845841 all21 jobs and all six PR workflows succeeded. Source-preparation152657117948: 2211 authenticated pools,1803 new verified identities,271 cycle start mints,585 three-hop cycles (truncated),195 selected starts,140 distinct source captures from162 attempts,55 uncaptured starts. Economic search3254 candidates (506/673/812/798/465 by hop2–6),231 attempts/222 captures/9 failed/3023 unattempted,1816.124s2workers. Offline152755616842 artifact16909578877: 222 priced attempts,164 complete,154 costed,58 unpriced;2837 samples1652 complete1565 costed,74 Clock unavailable. 2/3/4/5/6-hop captured/complete/costed 47/42/38,43/31/29,43/35/33,45/28/28,44/28/26. Native blocked531 DLMM,161 Orca,156 PumpSwap,110 CPMM,96 DAMM,52 CLMM,5 AMMv4. Independent152758750023 artifact16910709125 rechecked222 grids,1 signed positive estimate accepted EC-00127. Same directed DLMM/Orca/DLMM/DAMM four-pool route as EC-00137, distinct source slot481884392, Clock481884393 unix1797355304, input3162 ->8 ->6 ->5565 ->117320, gross114158, fee conversion5000lamports ->279 ->109503 start-mint units, net4655,114813 CU, hypothetical127000 CU limit. Net at priority rates0:+4655,1000:+1898,10000:-22918,100000:-271073,1000000:-2572613. Receipt SHA f15601215c9e1e46ccf72c40e30df7fe98d6e426a2b804de78feaa3931bfcf99, fixture45e1ada287de528538e41b89959066c8bf0095015b51c1f15a18143134cb2ed1, manifest0e430358566f7bb9a0619112e6b4d3f40d6ad85aa6967a9ab7e49e6c0e24c148. Primary accepted129/140,124 complete source/terminal,117 complete cost,119 converted costs,0 positive net; fresh4/5/6 3/3 parity6 packets artifact16911966007; partition16910143410 348 unique packets (258 primary accepted,3 rejected retry,1 final rejected,78 prefix,2 economic,6 long-hop). Fee conversion uses unverified dynamic model; not paid fee or live profit. 3023/3254 unattempted remains widest coverage gap.

Staging e5ff1d4c2806b3fb76eea26ee81d1a9f2b9fa3fa 25/25 green core591. V6 replay49603866692 plan16911306019 audit16910468817:111 original blockers (91 CPMM,20 AMMv4) across21 routes;14 newly complete sizes vs original across10 routes,0 newly priced/positive;2 V6-only complete sizes vs V5,1 V5-only (net+1), no route coverage change; 3/3 isolated controls independently accepted and exact parity, but zero V6-exclusive signed controls. Fresh shadow49603865548 all4 jobs success, signed artifact16909923870. After primary completed, fast-forward lease promoted e5ff1d4 to PR1 without merge, new primary49606611388 started; core49606610761 passed.

New retained source research: generalize strict digest-pinned positive binding to second Dec15 baseline (run49576845841, EC-00127) without altering first baseline format. Native fee transition research reopens signed sensitivity seed rates, checks same slot/manifest/Clock/gross and exact fee conversion, samples up to16 integer priority-rate midpoints in adjacent opposite-sign observations; unknown conversion remains unknown, no monotonicity or global break-even claim. Reuses existing fee paths and native adapters, no changed quote formula. Two-slot matrix workflow independently reopens original source/account receipts, signs and simulates separate offline replay pairs, audits original and new CPI/SPL/rollback, computes measured priority transitions, compares same directed route and distinct source bytes, requires eight distinct packets and estimated net change -2363. No continuous profitability inference, new fresh capture or new candidate claimed. New tests and actual CI pending; full local integration unavailable. Three x1000 qualifying production-line target incomplete. No live execution, pool cap, paid RPC upgrade or persistent registry.


## 2026-12-15 — User priority: eliminate permanent unattempted economic queue coverage

Primary run49576845841 source2211 pools,3254 sampled 2–6-hop candidate identities,231 attempted in1816.124s (222 captured,9 blocked),3023 unattempted (92.9%). Main bottleneck is fixed 1800s source deadline, not pool count cap or absence of candidates. At measured rate 7.63 attempts/min, 3023 additional attempts ~6.6h; actual RPC delays and workload vary. All 222 captured were priced-attempted,164 complete and154 costed; one positive accepted, no unattempted positive. Existing signed/independent artifacts remain immutable. Latest two-slot staging e58059b passed17/17 workflows; primary PR e5ff1d4 campaign49606611388 still running at inspection; no interruption/promotion.

Implemented digest-bound candidate queue continuation: freeze the original sampled manifest and primary-exclusion inventory; reindex only local batch fixture IDs with explicit original global-ID mapping; verify every planned leg matches original authenticated topology hints, but freshly authenticate account bytes through existing source capture; no old quote/Clock/program bytes reused. Initial prefix independently rebound to source/report/audit hashes; resume offset derives from actual attempted count, not planned endpoint. Contiguous history validates each window's actual/planned ranges, prevents skipped/repeated route identities, validates prior progress against original signed evidence and deduplicates accepted/rejected/prefix signatures across economic windows. Failed captures remain explicit; unattempted pricing/signing blocks cursor advancement and retains source artifacts for isolated retry. No claim of exhaustive all possible graph cycles or all successful captures. Existing primary source prepares compact queue artifact; main workflow defaults to four sequential additional source windows, each <=7200s and <=900 candidates, 2 workers and unchanged 0.5s shared RPC pacing, source fork terminated before independent offline pricing/signing; separate independent runner recomputes every retained native grid and signed receipt before recording cumulative progress. Input 0–4 windows permits explicit budget choice; next window stops automatically when queue exhausted; if time-limited after four, resume from accepted progress artifact. Offline budgets up to3600s each for pricing/signing/audit; initial offline now fails on unattempted pricing/positive candidates. Reusable historical resume workflow defaults to baseline49576845841; explicit push branch resume/m5-economic-queue-49576845841 is opt-in four-window historical backlog processing sharing main PR concurrency group (do not launch while current primary active); manual dispatch can continue from prior run and window number once workflow available. No change to discovery pool caps, RPC request pacing, paid RPC plan, live execution, or newly discovered registry persistence. Real retained manifest regression expects 231 prefix,3023 remaining, next window EC-00231 through EC-01130; unit tests cover partial stop, gap/tampering, topology, incomplete pricing. Actual continuation capture/signed execution not yet validated, no fresh recovery claimed. Full local integration unavailable; implementation scope below 3x1000. Long Actions runtime/artifact storage cost increased; coverage still conditional on explicit RPC and runner time budgets.


## 2026-12-15 — Queue recovery launched, historical namespace repair, strict terminal coverage

Staging e770e471e011759abf9e18b0641ba1f708c3807d all21 workflows passed, core598 tests. Real retained queue plan run49609980044 artifact16915026285 binds 3254 original candidates,231 attempted/222 captured,3023 unattempted, first 900 EC-00231–EC-01130, source inventory3caf815c3b46be2fa07cacb7d9d397021ad28575a8b068224abc3032ba8e708b, window manifest e8a14ec2a8e311505cd8e588baf5c06ce9de6269b3986d3f33dddde18003a2b0. Two-slot replay49609979795 artifact16912133575 eight distinct packets, earlier measured positive rate2543 micro-lamports/CU and next2544 net -72; later1653 and1654 net -72; previous measured net+322 at both lower rates. No global break-even guarantee. Primary PR e5ff1d4 run49606611388 all21 jobs and six PR workflows success. 2200 pools (777 DAMM,631 DLMM,204 Orca,180 Pump,72 AMMv4,97 CLMM,239 CPMM),1792 new verified,267 topology starts,194 selected/140 captured from162 attempts. 3274 economic sampled routes,272 attempted/260 captured/12 blocked,3002 unattempted,1809.188s; 178 complete,165 costed,82 unpriced,3411 samples1916 complete1797 costed. One new positive accepted EC-00117 slot481922783 input3162 gross282417 modeled fee109503 net172914, report16924447521 independent16924697292. Primary131/140 accepted,120 complete source and terminal parity,116 complete source cost,118 converted costs,1 positive estimated net; three fresh long-hop accepted artifact16924961435; partition16925186201 343 distinct packets. No live profitability verified. New PR remains e5ff1d4 until backlog recovery evidence, no competing source job launched.

User-requested original backlog branch resume/m5-economic-queue-49576845841 initially triggered run49646243400. Job152906387194 failed before fresh-source capture: historical topology ZIP16909533305 contains triangles/three-hop-inventory.json and triangles/isolated-recent/three-hop-inventory.json, so recursive basename lookup ambiguous. Actual ZIP primary file SHA256 49fd001c3d4c856d5fde3a0ccfac95700daeaa9692997bda8f9a1235d6c89bdc byte-identical to standalone16911051281; all2211 topology hints unique, source-authenticated flags valid, all900 planned route leg identities match. No progress advanced. Repair selects explicit triangles/ or flat primary layout, rejects ambiguous layouts, compares independent original primary bytes, validates candidate manifest/primary exclusions, every original candidate against retained topology, and pool count and safe/authentication flags before copying only compact files. CI real regression now exercises exact historical loader with same original source topology artifact; adversarial nested inventory and changed primary bytes tests.

Terminal coverage gate reopens compact source inventory, native-pricing report, independent receipt audit and exact progress for each contiguous accepted window. Rebuilds cumulative candidate identities and packet disjointness from original prefix; emits per-hop attempted/captured/complete/costed/positive/signed counts and source/pricing/signing blocker populations, positive candidates grouped/ranked within start mint with original global IDs and retained slot/digests. Workflow fails if queue has unattempted routes, captured candidates lack pricing attempts, or positive models lack signing attempts; final report retained even if workload budget exhausted. No claim of all captures successful, all theoretical graph cycles, same-bank or continuous profitability. Four windows retained; manual continuation needed if debt remains. Corrected recovery rerun from EC-00231; actual full capture and new terminal gate not yet validated. No new native formula, no paid RPC upgrade, no pool cap, unchanged shared pacing, no live execution. This is targeted operational repair/coverage enforcement, below 3x1000 requirement; no full local integration.


## 2026-12-15 — Active queue recovery and shared preliminary direction optimization

Corrected recovery run49647340786 on f33f693ec0db1e789f839790fcf1485d6c1c3ecc, job152910303934 passed historical primary artifact selection, original digest-bound queue planning, and reached fresh source capture. Still running first window at inspection; no completed continuation source/pricing/signed audit artifact and no additional attempted count claimed. Original queue3254, independently confirmed prefix231, remaining3023. PR1 still e5ff1d4; do not update recovery or PR during active source workload.

Actual retained first-window plan artifact16915026285: 900 routes,3499 directed route legs,1120 unique direction identities, alternating hypothetical two-worker assignments765 and821 distinct directions with466 overlap (166 DLMM,106 DAMM,79 Orca,37 CPMM,32 CLMM,27 AMMv4,19 PumpSwap). This motivates one shared source-fork-scoped preliminary selection cache across workers; 1586 vs1120 ideal distinct successful loads (29.4% fewer), not measured RPC reduction or capture speedup. New policy SHARED_DIRECTION_SINGLE_FLIGHT_PREFLIGHT_V1: per-direction lock, successful authenticated preflight only, isolated deep copies per route, mode-specific direction keys, stale ticket invalidation cannot evict newer observations, context-drift retry invalidates every touched preliminary direction and forces fresh loading, failed selection not cached. Final contextual account read, Clock, pool/vault identity, tick/bin paths and fresh ProgramData bytes remain independently required per fixture; no mixed-slot state or reused program bytes. Source journal retains per-route lookup outcomes and source-slot/digest identity; independent verifier recomputes counts and requires every shared hit have a fresh recorded origin, verifies route/fee direction membership and selected preliminary slot in original fixture proof. This is scheduler evidence, not independent upstream RPC attestation. Historical policies unchanged; future primary and continuation workflows explicitly opt in; active recovery remains pinned to original implementation. Historical continuation after first window downloads only prior compact queue input instead of repeatedly downloading ~458MB source artifacts; independently binds original primary and original source/offline/audit digests, plans fresh contextual capture. Actual retained queue regression exercises the new historical loader and offline two-worker scheduling profile using placeholder preliminary payloads; no new source capture/signing claimed from this test. Core+retained queue regression enabled for perf/m5-* branch only, to avoid competing source-backed smoke. New source optimization not yet empirically validated; no new venue quote formula, no relaxed RPC pacing/account limit/flags, no persistence of pool registry or live execution. Batch below 3x1000 production-line mandate. 


## 2026-12-16 — Original economic queue exhausted; isolate positive signing and validate native/preflight reuse

Actual recovery run49647340786 on f33f693ec0db1e789f839790fcf1485d6c1c3ecc passed all13 jobs. Terminal artifact16955142338 SHA2562359e4be06407f360aeb2e119c81551b1259796922d5c1d24cc40f08c8e50813: 3254/3254 original sampled candidates attempted,0 unattempted,3133 captured,121 capture blocked (119 no initialized DLMM array in authenticated direction,2 CLMM vaults/active liquidity invalid),3133 pricing attempted,2291 complete,2153 costed,842 unpriced,138 complete without cost;4 positive models all signing attempted,3 accepted exact signed rollback,1 preparation blocked;6 distinct audited packets. Window1 900 attempted872 captured647 complete598 costed,4896.534s; window2 900/856/630/589,4684.486s; window3 900/863/613/583,4552.014s; window4 323/320/237/229,2017.515s. Actual new source total16150.549s (~4.49h),11.23 attempts/min, versus7.63/min original. Windows completed 900,900,900,323, no skipped routes; total scope sampled cycles not exhaustive graph. Per hop candidates/captured/complete/costed: 2 506/487/391/339;3 673/643/512/482;4 812/783/599/573;5 798/769/526/514;6 465/451/263/245. All per-hop unattempted zero. Terminal native sample blockers DLMM9505, DAMM invalid amount1914+range604, Pump910; among four continuation windows' entirely unpriced routes, 426 DLMM capacity leg observations had zero modeled directional output capacity. These are blockers rather than unattempted work.

Two new accepted: global EC-01522 (window2 EC-00391), slot481986497, start JUP mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN, input890625→48097797749→161550→892711, gross2086 modeled fee1488 net598,80573 CU,1095 bytes,27 resolved keys; DAMM,DAMM,DLMM, exact boundary transfers and rollback; fixture7aafe834d34ef09de32fe5274d0a3b2745df8569b4503ad3cd5f5b8084e69063, manifest34f52571a97a194adb613510f46c468c4fc803ea9aa79cbc1f5dd46e08a7ece4, receipt a4055db6d349986317ce9de61d326e33d6deb41d5f23e58dadfd31e9b0a0e7da. Global EC-02884(window3 EC-00853), slot482018984 Clock482018985 unix1797384264, start7JA5eZdCzztSfQbJvS8aVVxMFfd81Rs9VvwnocV1mKHu, DLMM6ZW1D8hvushJSDZfm5VJUdixYC3jBe5QYws2ywyP4KtD→USDC→CLMM BkX9RSHoDJGkU7pbHiksv3DprdLM3KWGoDSfGN9cGJ5d→start,225700523356→226211320203, gross510796847 fee1452805 net509344042;76242CU1070bytes27 keys, exact native/CPI and rollback, fee model WSOL5000 via DLMM H8DngreUXv2JxanK9xGfbeQbZh87KPPixAHynod6YHX4. Fixture32e30f76250cc49d0420c8f7f31078298505aa92133ab2f3a0def093d37d90fb, manifest d7c7fe89b5336d98585d615e9b2c00f640106f525eeda5f0bbeba366f4c44d0d, receipt ff8358e1fcd8fa341d76176d1b8e62040e754f011248766fc85c0948ead5956e. Third positive original EC00127 +4655. Unaccepted global EC02881(window3 EC00850) slot482018936 Clock482018937 unix1797384252, input3162→285579 modeled gross282417 fee109503 net172914; original attempt after EC00853 saw offline slot482019035, source target behind, OFFLINE_SLOT_ALREADY_AHEAD ValueError. Not an observed swap failure. Original evidence3 artifact16952840835. Source inventory558ecf684b53748aa874f640031ee872edfbdeff664b40c0699730e8c275985a reportac146d38a21464b8c2a28e6d50c675a1e5985e0fdcd9b0d71d32b52bf3a217d3 auditd1fb8855e4ce3ee21d186b46df25b77f58433bcd723805681c43205550266166. No paid fees, live profitability, same-bank or continuous price claim.

Perf fa9aa9b1e50cd683d21edeee997ca35eecae714d core49651182986 and retained49651183077 both success; actual retained artifact16933030968 confirms 3499 lookups,1120 distinct directions,2379 cache hits in offline schedule simulation,1586 separate alternating worker distinct loads,466 duplicate directions. Shared live preflight remains unmeasured. New small fresh source test uses compact original candidate queue, 24 routes max/240s and 2 workers, same shared pacing, requires actual shared hit and capture; independently reopens fixtures, fresh ProgramData, journal origin and route preliminary slot, compares complete cached/uncached native grids, reports actual counts and elapsed. Separate perf branch avoids triggering many replay/primary workflows. Native quote memoization scoped to same fixture, exact input/leg/Clock/fee mode keys, checks entire source fixture structure including metadata (not only state manifest), stores only complete indicative/source-modeled DLMM output, deep copies, max512 entries, no blocked quotes or transient failures, no cross-fixture or independent audit reuse. Original pricing outputs must remain identical; no new formula. Isolated signing new explicit policy FRESH_OFFLINE_FORK_PER_POSITIVE_V1: each ranked candidate separate named Docker offline container, loopback-only existing RPC, no source credentials, verify port released before next, fresh program cache, require contextual clock replay rather than sign nonaligned, journal lifecycle id/initial Clock, preserve blocker diagnostic and independent signed acceptance; audit requires unique container IDs and contextual Clock for any signed attempt. Future primary and continuation opt in. Real retained replay tests original later-then-earlier two positive candidates from window3 in original rank order using separate fork lifetimes; pins original source/report/audit/terminal/receipt bytes and recomputes native size plans cached and uncached, independent audit recomputes source/receipt CPI/SPL/rollback/parity and checks4 new packets disjoint from6 original terminal packets; original queue not modified. Repaired candidate not yet accepted until new CI evidence. No PR promotion until focused CI verified; no live execution, no RPC upgrade/pool cap. Three implementation workstreams advanced below 3x1000 lines; no new native quote formula or actual measured new throughput yet. 

## 2026-12-16 — Cumulative campaign visibility on PR #1

User explicitly requested the cumulative campaign be visible from the PR and Actions, rather than needing to restate the backlog. [Retained audited baseline](M5_CUMULATIVE_CAMPAIGN.md) records original queue 3254/3254 attempted, 3133 captured, 2291 complete, 2153 costed, 842 unpriced, zero unattempted source/pricing/positive signing. Terminal artifact 16955142338 extracted SHA256 verified. Primary workflow includes all four continuation windows and fail-closed terminal audit; a fast historical baseline job and current-run Markdown terminal summary expose distinct evidence. PR description links original campaign and terminal audit. The existing perf branch's four exact-SHA workflows passed (49706304270 core 608 tests, 49706304143 retained continuation, 49706304342 fresh shared preflight/native parity, 49706304305 isolated positive Clock replay). Fresh shared preflight 24 attempts/21 captures/13 complete, 23 shared reuses, 806 native memo hits of 2043 lookups; measured cached 3.857s vs uncached 3.807s, no demonstrated speedup. Clock replay independently rechecked four new packets across two distinct forks, not counted again in original queue. No new native formula or recovered route count claimed by visibility changes; no live execution. New integrated PR CI pending.

## 2026-12-16 — Entirely unpriced route recovery V7 (staging)

All five historical pricing reports inspected: 842 entirely unpriced routes; DLMM present in recorded blockers for 626 (sole recorded venue 523), DAMM 123, Orca 102, CLMM 26, PumpSwap 11, CPMM 5, unattributed 67; populations overlap. V7 adds bounded deterministic integer interval probes only when the existing V6 native grid has no complete quote, with actual native prefix observations and independently recomputed contextual full-chain results; does not infer price/fee/capacity, retains all base samples and skips missing-prefix/Clock and already-priceable routes. Existing native models and signing pipeline unchanged; explicit V7 opt-in, not active in currently running PR. Retained replay and native formula/signed recovery evidence pending. No recovered routes claimed. Batch below 3x1000 lines.

## 2026-12-16 — V7 negative result and SDK zero-output bin experiment

V7 exact SHA 7f5d821e all five replay windows and cumulative job passed (run 49713488219, artifact 16959759390), 612 core tests passed (49713488434). All 842 retained routes still unpriced under V6/V7; 775 exhausted 24 probes, 67 had no measured prefix/bound. Do not promote V7 or repeat larger blind search. Official MeteoraAg/dlmm-sdk commit 1532e540db41ac405dbf4c5bb2ddfceaa1f98ff1 commons/src/quote.rs quote_exact_in consumes positive input and independently accumulates output even if an individual bin returns zero net output. Existing MM bin traversal incorrectly rejects these steps. Implement explicit scoped SDK zero-output MM bin accounting for retained native replay, preserving historical defaults, complete input accounting, per-bin fees, final positive output and full fill. New output-fee and terminal-dust unit tests; compare against V6 on all retained unpriced routes with memoization parity. Not yet signed or promoted; unsupported modes, missing arrays and true zero total output still blocked. No new recovery claimed pending CI. Scope below 3x1000 production lines; no live execution.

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

