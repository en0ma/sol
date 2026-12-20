# Milestone execution ledger — build on completed engines

## Fresh state after executable capture and audited cost recovery — 2026-12-20

Verified outcome: [code 15f3650](https://github.com/en0ma/sol/commit/15f3650f01af0e319021006d687ccd2a252555b4)
passed all four jobs in [run 50598630651](https://github.com/en0ma/sol/actions/runs/50598630651).
The sixteen watch variants captured across seven venues; fifteen produced 161
complete costed samples and one remained blocked by the existing DLMM dynamic-fee/
execution-parity guard. Membership is unchanged. All sixteen met the quote-time
budget: max/median slot lag changed from 20/12 to 9/4, with the same limit of 16.
Recorded RPC calls for this prefix fell from 487 to 422 and capture time from
243 to 215 seconds across separate source runs; these are observed comparisons,
not a controlled latency guarantee. Source slots 483725376–483726425.

Recovery attempted eight variants at the original queue cursor: seven captures,
68 complete native and 41 costed samples, four genuinely new costed variants in
four genuinely new cycles. The expanded catalog has 2,576 variants / 2,454 cycles.
Three captured variants remain without current modeled costs; one capture retains
the diagnostic “CLMM vaults or active liquidity invalid,” without a completed source
fixture or independent verification of that rejected state. Original queue source
work remaining: 169 variants. Filtering newly costed cycles leaves 172 priority
native variants / 167 cycles; one additional uncosted rotation shares a newly
costed cycle and must not be counted as a newly costed variant.

All three nonpositive controls passed signed CPI/SPL, exact per-leg and terminal
native parity and rollback, with six distinct current-run packets. Their source
slots are 483726349 (4 hops), 483726425 (5 hops), 483726234 (6 hops). Receipt SHA256:
`ab73844425e16f2e85832fabf3099a723a4b01cf62dc2884753690431984ef5e`,
`201b20887b6cd0259b57d40f6c8664625e44acc418a64cec85ba3c7988ec7189`,
`4bc519be0b07b1e518091bbeb64233d1fcb07fb61644fc89944aa34cd026a1c9`.
Current controls include PumpSwap and span six venues; fresh AMM v4 quote coverage
does not imply a new AMM v4 signed control in this run. All eight recovery epochs
reopened successfully, with zero positive signing/accepted attempts. No positive
net model or paid profit was established in either source workload.

Downloaded source 17355380741, isolated 17355093001, independent 17355033292 and
expanded catalog 17354789378. Source/provenance bytes match across source/isolated;
the independent report and growth artifact agree. A separate local process reran
native, signed-control, recovery execution and catalog-extension audits successfully.
Expanded candidate digest: `1e23f58c8b189320c795f8986e0cc602cd212b77ebbe07af4792f24d6cbff6de`.
CI passed 270 focused tests without skips; 615 active core tests passed locally.
Full-suite baseline failures are retained below, not represented as green.
Eligible production-line deltas: 40 (`87a9bf1`), 78 (`952b313`), 31 (`15f3650`),
excluding moves, boilerplate/imports, comments, tests/docs/generated data and
report-only blocks. Outcome documentation adds zero production lines and does
not rerun source RPC/signing. The 3x1000 scope and full M5 remain incomplete.

Restored the pruned checkout from GitHub at `b98c6ba` and retained source,
signed receipts and pinned SDK artifacts. All four jobs passed in run
50500371599: 16/16 routes, 59 route pools across seven venues, 157 complete /
costed samples, zero positives, and three independently accepted nonpositive
4/5/6-hop controls with exact per-leg native parity and rollback (six packets).
Source 17314423949 and isolated 17314957590 remain the baseline evidence.
Fourteen routes met the quote-time budget; the last two had 18/20-slot lag.

Audit: discovery hints, native adapters, canonical route targets, fresh final
contextual capture and isolated signed acceptance are connected. Repeated full
ProgramData downloads occurred after the pool snapshot; preliminary bundles also
omitted the pool header required by the venue's synchronized vault verifier.
The widest operational gap remains whole-population refresh throughput. Native
fee-recovery targets existed but lacked a fresh capture/promotion path.

Implemented full executable capture before both preliminary selection and final
state reads. The final contextual request carries a minimum slot from earlier
upstream reads and rejects a regressing response even if the provider ignores
that option. Pool/header/companion groups now keep complete native reference sets
together within 100 keys; superseded discovery headers cannot satisfy later
authentication. PumpSwap uses existing GlobalConfig/fee-account address helpers.
Oversized preliminary reference sets fall back to ordinary native reads. No
protocol formula, source coherence guard, quote-age limit or permission changed.

The existing refresh CLI now supports explicit read-only upstream capture outside
watch mode, enabling the 177-variant recovery queue without another scanner.
Catalog extension validates that queue, independently requotes every recovery
epoch through the existing native audit and admits only exact integer costed
samples. Unknown costs and failed quotes add nothing. Topology IDs deduplicate
repeat evidence and starting rotations; new variants and cycles are separate.
The original live-session input remains immutable; expansion is a new catalog.

The integration workflow retains the sixteen-route costed prefix and adds eight
recovery variants (169 unattempted). Each recovery epoch is repriced/simulated on
the existing explicitly offline path; an aggregate audit rejects packet collisions
with watch handoffs and separate nonpositive controls. Independent catalog/receipt
reconstruction is required before publishing the expanded catalog. No growth,
freshness improvement or new signing acceptance is claimed before those artifacts.

Local focused checks passed 270 tests using retained sources, including actual
seven-venue companion authenticators. Full discovery ran 2,491 tests and found
the same seven failures/two errors as the unmodified parent (2,475 tests); these
legacy fixture/API expectations are not new regressions and the full suite is
not green. New ordering, queue-growth and lifecycle fault tests use mocks where
stated; they are distinct from the actual source and signed acceptance above.
The 3x1000 scope and full M5 remain incomplete; no source code is padded to meet
the line target. All action/broadcast/live-approval flags remain false.

## Batched preliminary reads and nonpositive signed watch controls — 2026-12-19

Current source baseline `6c78404` passed all four jobs in run 50497947269.
Downloaded source 17312819860, isolated 17314340237 and independent 17314240526:
six distinct 3–6-hop captures at slots 483433014–483433493, 64 complete native /
64 costed samples, zero positives, handoffs or signing, 2,566 variants unattempted.
The source and provenance bytes match across source/isolated artifacts. This is
a bounded result, not a full-population pass. The previous section's pending
result is superseded by this evidence and PR #1's recorded outcome.

Already wired: seven venue authenticators/adapters, circular catalog scheduling,
fresh final contextual capture, native economics, positive isolated handoffs.
Missing: efficient preliminary companion reads and real signed controls when a
scan has zero positives. Widest gap remains full-population update latency.

Implemented route-local preliminary batching through the existing RPC transport.
Fresh native-decoded pool headers and public companion references are fetched
in <=100-key groups. Existing venue authenticators can read ordered subsets of
one complete upstream response. Commitments, data slicing and minimum context
requirements are preserved; unrelated response banks are never stitched. Native
directional PDA discovery still fetches unknown dependencies normally. All
preliminary responses are discarded before the final route/fee/Clock read.
ProgramData still uses fresh full bytes. No pool state or historical fees cross
an epoch. Reuse records are source-hash-bound and independently validated.

The watch source enables this path; legacy capture remains unchanged. Sixteen
canonical catalog variants are attempted in two eight-epoch process invocations
to test cursor restart. This prefix includes all seven venues by topology; actual
capture/native success must be measured independently. Source request-reuse counts
and remaining work are reported, not converted into unmeasured speedup claims.

Reused the existing nonpositive 4/5/6-hop coverage selector, native model binder,
generic compiler, signed simulation, contextual Clock replay and CPI/SPL/rollback
auditor. Each selected control gets its own explicitly offline disposable fork.
Receipts bind the exact source, plan, amount and artifact hashes; retries reopen
completed evidence and retain interrupted attempts. Independent audit checks
receipt contents, fork identities and current-run packet collisions. Controls
are excluded from positive economic counts and costed-cycle growth.

Local retained native models reproduce for all selected 4/5/6-hop controls. The
215 focused tests pass, including real retained pool decoders and source pricing;
transport faults and control lifecycle tests are mocked and claim no signing.
New exact-SHA source/signed/independent evidence is pending. The workflow requires
at least one real independently accepted control with exact native leg parity,
without inventing acceptance for blocked controls. Whole-population shared final
snapshots, full sweeps and 171-cycle fee recovery remain open. All action/broadcast/
live flags stay false; this batch remains below the three-milestone 3x1000 scope.

## Recurrent costed watchlist and read-only source refresh — 2026-12-19

Baseline `0d65d19` passed regression in run 50494078693 (185 tests); fresh,
isolated and independent jobs were intentionally skipped. Artifact 17312465721
was downloaded and compared with the locally reconstructed 2,572-variant /
2,450-cycle costed catalog. PR code head remains `97a6881`.

Wiring audit: native adapters, contextual capture, multihop pricing, isolated
signed runner and independent receipts already exist. Missing operational links
were repeated full-catalog scheduling and a durable fresh-positive handoff.
Also found a freshness risk: a long-lived Surfpool caches fetched accounts.
Advancing its slot does not prove rereading upstream account bytes. Watch mode
now uses an explicit HTTPS upstream read-only RPC scope, retaining local capture
interfaces and existing transport pacing/retry bounds. It permits only listed
read methods, fails on upstream errors without a local-cache fallback, and
records method/context-slot provenance before committing capture/cursors.
Independent evidence validation binds that provenance to actual capture slots.
This is operational provenance, not cryptographic source attestation.

The `watch` command binds the complete immutable catalog and merged discovery
hints, reuses the existing native scanner with bounded captures, persists route
and fee cursors, retries uncommitted interruptions, and stops after consecutive
source failures. Negative and temporarily uncosted routes remain in membership.
`--until-stopped` continues passes; `--max-epochs` bounds an experiment. Reaudit
counts actual distinct attempted/captured topologies, remaining variants and
completed passes rather than summing observations into new routes.

Fresh independently audited positives create immutable epoch-bound requests.
The explicitly offline consumer reuses existing signed simulation and receipt
audit, verifies acknowledgement contents, and avoids signing completed requests
twice. Expired publications cannot create new requests; retained requests permit
isolated historical research replay only. No execution permission is exported.

Local validation: 199 focused tests pass with retained source artifacts; the
complete local suite passes 809 tests with seven artifact-dependent skips.
Loop failure/recovery and positive consumer controls use mocks; those are not
new source authentication or signed acceptance. The Actions branch runs six
first-in-catalog variants, not six repetitions of the earlier EC-02711 lead.
Exact-SHA source/isolated/independent evidence is pending. A six-attempt result
would leave 2,566 variants unattempted and cannot establish a full-population
pass. Shared-account refresh efficiency and genuinely new costed-cycle growth
remain open. No venue formula or native parity promotion is claimed.

This is an integrated operational advance, below the three-milestone 3x1000
scope; the batch and M5 remain incomplete. All action/broadcast/live flags stay
false. Production line deltas and exact-SHA outcomes are recorded after CI.

## Unique costed catalog integration — 2026-12-19

User priority: constantly refresh costed routes, grow genuine cost coverage,
and require unique routes. A stricter topology audit found the previous summed
uniqueness claim incorrect: row hashes include campaign metadata. Baseline
2,572 costed rows represent 2,570 ordered start variants and 2,450 directed
cycles. Baseline native totals are 2,762 variants / 2,621 cycles.

Implemented a topology-keyed costed catalog feeding the existing refresh target
interface. Campaign progress is bound to canonical manifests; replacement row
identities and source provenance are checked. Cyclic start rotations share a
cycle ID while retaining their denomination-specific variants. Epoch promotion
reuses independent native audit and exact integer fee/net consistency. The
catalog retains negative costed routes and cannot export current-cost approval.

Retained targeted epochs genuinely add two costed start variants but zero new
unique cycles. The current catalog has 2,572 variants / 2,450 cycles. A separate
recovery target artifact selects 177 complete native variants across 171 cycles
with no costed variant. These are candidates for growth, not achieved growth.
The CLI can independently rebuild both outputs from the retained source corpus.
The existing refresh CLI verifies catalog grouping before target capture.

This advances historical cost capability selection, multihop target admission
and audit-gated provenance; it does not introduce a quote coordinator or formula.
No new source RPC, costed cycle, or signed CPI/SPL/rollback acceptance is claimed.
Full-population continuous refresh efficiency remains open. This is below the
three-milestone 3x1000 scope and must not be described as M5 completion.
Local validation passed 185 focused tests and independently rebuilt both catalog
and recovery queue. The implementation changes 212 eligible production source
lines (209 catalog/provenance/selection and 3 refresh caller integration), excluding
tests, docs, comments, generated catalogs and whitespace. Exact-SHA CI is pending.

## Standing watchlist correction — 2026-12-19

The user clarified that a negative refreshed observation must not retire a
working route. The expected operating universe is thousands of existing routes,
continuously refreshed. The previous recommendation to move away from EC-02711
solely because its gross became negative was incorrect; it remains eligible for
later refreshes. One-route and three-route experiments are bounded controls, not
the full working population.

Downloaded and rechecked primary terminal artifact 17075229605 from run
49845862508 and replacement independent artifact 17079788617 from run
49967516033. Primary terminal job 154016777095 passed. Primary counts are
3,305 sampled/attempted, 3,044 captured, 2,255 complete native, 2,100 costed,
14 positive/signed/independently accepted. Replacement counts are 656 attempted,
617 captured, 510 complete native, 472 costed, zero positive/signed/accepted.
The earlier row-digest sum was later found to include topology duplicates; use
the corrected topology counts above. These are historical capabilities, not current prices,
permanent liquidity, all-size support, or population-wide execution acceptance.
See M5_CUMULATIVE_CAMPAIGN.md for exact artifact digests and scope.

Found and removed a watchlist admission ceiling of 200 in the existing target
manifest and independent validator. Per-epoch capture remains limited to 200,
and contextual reads remain limited to 100 accounts. The existing circular
cursor can now retain the entire route list instead of rejecting it at admission.
Tests cover 2,501 synthetic standing routes, changing profit observations without
changing route membership, full-cycle bounded rotation, rejection of capture
batches over 200, and the actual 2,255-route primary modeled population including
all 2,086 costed nonpositive observations. No quote formula or signed gate changes.

This is a focused integration correction, with three eligible changed production
lines, not completion of the three M5 milestones or the 3x1000 scope. CI on the
watchlist-capacity branch runs regressions and historical corpus admission only;
fresh source and isolated jobs are intentionally skipped. Full-population
continuous refresh, shared-state efficiency and fresh positive handoff remain
the next acceptance target. Do not replace that target with isolated fee work.

## Alternate fee-entry integration — 2026-12-19

Parent `8bcdaa499aa4d5bbbc55c274f293c2b93f852acb` passed all four jobs
in run 50463147421, with 168 CI regressions and 649 local core tests. Actual
independent artifact 17299677943 reopens source artifact 17298784771 from
run 50462133630: three EC-02711 captures at slots 483326024–483326161,
30 complete native samples, zero costed samples, zero positives, zero signing
attempts and zero new atomic acceptance. Eight of nine additional fee paths
were captured; one was explicitly preflight rejected. Source capture remains
partial. Reaudit is historical evidence, not another fresh source run.

Wiring audit: discovery hints, canonical selected graph routes, contextual
capture, venue-native 2–6-hop pricing, and isolated signed campaign audit are
already connected. The small generic registry/injected research pipeline is
not the active refresh path. Missing selection behavior: terminal paging
retains the same first entry for most paths. The USDC hub has 55 WSOL entry
pools spanning seven venues, including 42 DLMM pools. Existing repeated DAMM
and DLMM entries fail their source-native quotes. The widest targeted gap is
finding a fully quoteable same-context fee path; formula changes are not
supported by the current source failures.

Implemented optional `--fee-entry-rotation` through the existing fee index,
campaign, inline scanner, epoch CLI, and independent evidence audit. Rotation
interleaves venue inventories and permutes every selected two-leg path's entry
within its existing hub. No pool is excluded. Terminal identity/order and page
coverage stay fixed; a permutation preserves distinct paths even when a page
contains repeated terminals with different entries. Rotation zero preserves
the previous paths, and omitted configuration preserves previous artifacts.
Each hub's ordered inventory digest/count and modulo offset are retained.
The epoch auditor regenerates the whole selection from immutable hints before
native quote audit or isolated signing. The ordinary 100-account contextual
limit and three admitted fee paths remain unchanged.

Native pricing advances by supplying alternate authenticated entry directions
to the existing venue adapters, without claiming a new fee formula. Multihop
economics binds the rotation policy to each original route and fresh context.
Signed verification binds the same selection before the existing isolated
runner and receipt auditor. The six-epoch workflow tests rotations 2 and 4
against the same nine terminal directions, spanning five entry venues in the
retained topology. Fresh cost models and actual signed CPI/SPL/rollback results
are pending exact-SHA evidence. No new execution acceptance is claimed yet.

Local core regressions: 658 passed, including real retained native replay and
inventory selection, plus synthetic fault/bijection tests. Eligible production
lines per implementation slice are 57 / 40 / 19 (index / campaign-scanner /
epoch binding). This batch is incomplete against the three-milestone 3x1000
scope; no padding or seven-venue parity completion is claimed. Four-to-six-hop
fresh signed acceptance remains open. All safety flags remain false.

## Fee-page capture coverage correction — 2026-12-19

Run 50462133630 at `9324efc0e699d663ef10af3c2e32d664c56431fb`
passed 162 regressions, fresh capture, and isolated replay, but its independent
gate correctly failed the requirement for nine distinct captured fee paths.
Actual source artifact 17298784771 contains three fresh EC-02711 captures at
slots 483326024, 483326094, and 483326161: nine contextual fee observations,
eight distinct captured paths, 30 complete native samples, zero costed samples,
zero positives, zero signing attempts, and zero new atomic acceptance. Path 3
was rejected in preflight with "no initialized DLMM array in authenticated
direction". Its diagnostic is not a contextual proof of absent liquidity.

Corrective production behavior derives coverage from verified portfolio
envelopes and retained rejection records. It distinguishes captured,
preflight-rejected, contextually rejected, and unattempted directions.
Path-limit deferrals remain unattempted. Rejections cannot become authenticated
captures or quotes. Series coverage gives precedence to genuine capture across
repeated epochs, retains uncaptured rejection details, and explicitly labels
partial source capture. The epoch's topology reproduction, native quote audit,
and signed receipt gates remain in place.

The corrected workflow retains a minimum of eight genuine captures and requires
all nine sampled paths to have capture or rejection evidence, with zero
unattempted paths. This is a partial-capture acceptance gate, not a claim that
all nine directions were source captured or priced. Reaudit runs reuse the
exact immutable source artifact above, without new source RPC reads, and record
its originating run/artifact/SHA. Exact-SHA correction CI remains pending.
This is acceptance-accounting maintenance following empirical failure, not
completion of the three M5 milestones or the 3x1000-line scope requirement.
EC-02711 remains uncosted; new signed CPI/SPL/rollback acceptance is unverified.
Correction validation: 648 core and 167 focused tests passed locally. Eligible
changed production lines are 49 in portfolio coverage and 24 in series integration
(73 total); this corrective maintenance commit is below the milestone target.

## Terminal fee-path paging integration — 2026-12-19

Exact-SHA parent `5555693375e98fd6c3edfa33b8011321ec30e832`, run
50423404968, passed regression, fresh capture, isolated replay, and independent
audit. Actual artifacts establish 18/18 target captures across six epochs at
slots 483215000–483215847: 82 complete native samples, 18 costed samples,
zero positive net models, and zero signing attempts. EC-01069 and EC-01982
have cost conversions and best modeled nets -774981 and -312943 raw starting
mint units. EC-02711 remains uncosted. These are repeated observations of three
existing targets; they do not expand the original campaign's discovered routes.

The widest remaining acceptance gap in this targeted refresh is converting
fees for EC-02711. Retained native replay fails the captured conversion paths
on actual liquidity/window or SDK quote boundaries. Its hint inventory has
25 reachable terminal directions and 491 direct/two-leg path combinations.
The previous 16-path sample omitted nine terminal directions. No fee formula
change is justified by these observations.

Implemented `TERMINAL_DIRECTION_REPRESENTATIVE_PAGES_V1` in the existing fee
index. It preserves the previous first page, selects a representative for each
reachable terminal direction, and exposes bounded pages with reproducible
coverage metadata. It does not enumerate or claim coverage of every Cartesian
path combination. The campaign and scanner carry each page through existing
contextual capture and venue-native amount-aware economics. The epoch auditor
rebuilds the selection from bound discovery hints before native audit or isolated
signing. Every contextual read retains the 100-account limit and at most three
admitted fee paths. No quotes are combined across source slots.

Native pricing is advanced by making previously omitted conversion directions
available to the existing adapters. Multihop economics accepts the shorter final
page and checks its source-policy binding. Signed verification is advanced by
requiring selection reproduction at the existing simulation entry point; new
signed CPI/SPL/rollback acceptance remains unverified until actual eligible
candidates and receipts exist. The workflow attempts three fresh EC-02711 epochs
on page 1 with rotating three-path priorities, followed by isolated and independent
audits. Fresh outcomes are pending exact-SHA artifact inspection.

Local checks: 643 core regression tests and 162 focused workflow tests passed,
including retained native quote replay and actual inventory selection. Synthetic
lifecycle/selection cases are not on-chain execution evidence. Eligible changed
production source lines are 40 / 41 / 26 for the three implementation slices
(sampler / campaign-scanner / epoch binding). This is an incomplete batch against
the mandatory three-milestone 3x1000-line scope, without padding. Seven-venue
protocol parity, fresh four-to-six-hop acceptance, and new signed acceptance
remain open. All safety flags remain false.

## Refresh integration batch — 2026-12-19

Follow-up implementation adds a target manifest through the existing topology
guard, campaign capture, scanner, epoch evidence, and independent native audit.
It preserves original candidate IDs while keeping local capture IDs canonical.
The session rejects target changes before opening source capture. The series
audit recounts admitted fee paths from verified contextual envelopes and
checks increasing source slots for repeated directed routes. No quote formula
is replaced. New signed attempts still use the existing isolated campaign
runner and receipt auditor.

The previous exact-SHA b2b998a run 50421255551 passed all four jobs and 147
regressions. Two fresh bounded epochs attempted six routes, captured five at
slots 483209916–483210064, and retained 49 complete/costed samples with zero
positive net models or signing attempts. All sampled starts were WSOL, which
left fresh non-WSOL fee rotation unverified. The follow-up workflow targets
the three original uncosted gross-positive candidates over six epochs and
requires actual distinct captured fee paths beyond the original three.
Those outcomes remain pending until exact-SHA artifacts are inspected. Unit
capture tests use mocked source replies, while retained quote replay uses
the pinned SDK and actual fixtures. This remains an incomplete batch against
the mandatory 3x1000 source-line scope.

Existing entry points were rechecked before implementation. The continuous
scanner already captures and prices source routes inline, audits slot lag,
rotates candidate sampling, and supports retained signed controls. The small
generic market-state registry and dependency-injected pipeline are not the
active campaign refresh path. The earlier local epoch draft had no callers
and miscounted blocked captures. It is superseded by the integrated scanner
entry point, with separate immutable epochs and simulation attempt folders.

- Native pricing advanced through reuse of the signed-validated DLMM and
  Whirlpool policies plus validated unpriced-route sizing. No new venue
  formula is claimed. Local real-artifact replay reproduced all 14 complete
  samples from three fee-recapture fixtures at slots 483016361, 483016363,
  and 483016431, with zero costed samples and zero positive net models.
- Multihop refresh advanced through the existing 2–6-hop capture engine,
  durable session cursors, independently captured fee-priority rotations,
  atomic state updates, expiry checks, and audit-gated publication.
- Signed verification is wired through the existing isolated campaign runner
  and a separately invokable receipt audit. Local retained replay completed
  the independent economic audit with zero eligible signing attempts.
  New signed CPI/SPL/rollback acceptance is unverified pending fresh CI.

Lifecycle tests use mocked capture for failure/retry/lock and freshness cases.
The retained regression uses actual captured fixtures and the pinned Meteora
SDK binary, rather than mock quote results. Scope is below the mandatory
three-milestone 3x1000 production-line target. M5 remains incomplete. The
research branch's exact-SHA workflow and source artifacts determine empirical
acceptance. Existing primary campaign counts remain historical and unchanged.

**Updated:** 2026-10-25  
**Owner:** engineering / subsequent coding agents  
**Status:** authoritative checklist for next PR changes. Read before proposing implementation.  
**Safety:** research and isolated signed simulation ONLY. Never broadcast a transaction or approve trading.

## Highest-priority user delivery gate — 2026-10-26

**M5 — Working Seven-Venue Arbitrage Opportunity Discovery and Offline Verification** is now the lead engineering priority. The historical A/B/C checklist below is retained as dependency tracking, not a mandate to finish every narrow price-model issue before a useful end-to-end run. **Audit existing code and CI first** under `AGENTS.md`; then implement the highest-leverage disconnected integration. Avoid narrow/test-only pushes; normally batch at least three substantive commits per engineering push. No progress claim based solely on a commit or report.

- [ ] **M5-E2E-01 — Complete current-codebase integration audit.** Read and classify existing seven-venue discovery, registry, opportunity graph, venue quote boundary, candidate research, coordinator/signed runner and CI as wired/disconnected/missing/failing/unverified. Record actual interface gaps and prioritize a runnable research path; do not assume modules are missing just because acceptance is pending.
- [ ] **M5-E2E-02 — End-to-end real-source candidate discovery.** Run fresh mint-agnostic discovery across seven venue feeds where accessible, authenticate candidates, form connected token/pool routes, derive venue-owned amounts and comparable gross/estimated economics. Persist real source slots, candidate/ranking/rejection counts and explicit gaps. A truthful zero-opportunity result is valid output, but synthetic fixtures alone are not completion.
- [ ] **M5-E2E-03 — Isolated signed route verification.** Send eligible candidates through the *existing* generic signed Surfpool simulation and independent CPI/SPL/negative rollback acceptance; persist genuine attempts/acceptances/rejections and safe flags. Preserve historical proofs separately; do not broadcast.
- [ ] **M5-E2E-04 — Repeatable operating entry point and regression CI.** Make the end-to-end process runnable from a documented command/workflow with machine-readable evidence; test incomplete venues, stale state, unconvertible costs, empty candidates, simulated failures and all safety gates. Inspect CI jobs/artifacts at the exact pushed SHA before claiming an accepted milestone.

## Three parallel M5 milestone slices — 2026-10-27 (engineering, not acceptance)

The user now requires each ordinary batch to advance **three distinct milestones**, not count three narrow commits as progress. See root `AGENTS.md`. The following changes are **advanced, not independently completed**, until real current-head Surfpool artifacts prove the full criteria.

1. **Native venue quote integration:** `arb/m5_source_indicative_route_chain.py` propagates actual amount-aware outputs from the existing authenticated three-leg native quote dispatcher without upgrading indicative output into exact quotes or verified profit. Full seven-venue effective fees, larger tick/bin traversal, and protocol parity remain open.
2. **Authentic four-to-six-hop sources:** `arb/m5_four_to_six_source_capture.py` reuses existing source-authentication, venue auxiliary account capture, program-ELF capture, one-context inventory, and manifest digest for real graph routes. `arb/fixture_quote_execution_pipeline.py` accepts that source topology; the existing M5 runner/CLI can request the artifact. New focused CI *attempts* a genuine four-hop source capture in the broad seven-venue graph job. This is not yet proof of a completed quote or signed atomic attempt.
3. **Independent signed verification:** `arb/m5_four_to_six_signed_handoff.py` and runner integration expose explicit quote/receipt/auditor blockers, instead of borrowing historical three-leg signed evidence as a four-to-six-hop acceptance. The existing 2–6-hop compiler must still be connected to a signed offline run and an independently verified multi-leg CPI/SPL/rollback auditor; signed M5 acceptance remains **unchecked**.

**Evidence threshold:** CI test results and fresh `m5-four-to-six-source-capture.json` plus (if successful) `m5-four-to-six-source-fixture.json`. Never infer current authenticated pool counts, native prices, successful four-hop signed execution or net profitability from unit tests alone. All source and report safe flags must remain false.

## M5-E2E — Integrated signed research runner checkpoint (2026-10-26)

The `arb/m5_seven_venue_route_scan.py` entry point now composes existing read-only seven-venue authenticated pool probing and route graph construction with the **already built** `source_batch` source-triangle fixture exporter and `offline_batch` signed Surfpool execution/parity/economics/evidence rollup. Invocation modes are explicit and independently auditable:

```sh
python3 -m arb.m5_seven_venue_route_scan --rpc http://127.0.0.1:8899 --registry arb/pool_registry.json --output /tmp/m5-discovery.json
SURFPOOL_EXPLICITLY_OFFLINE=1 python3 -m arb.m5_seven_venue_route_scan --rpc http://127.0.0.1:8899 --registry arb/pool_registry.json --source-dir /tmp/m5-fixtures --signed-dir /tmp/m5-signed --observed-unix "$(date +%s)" --output /tmp/m5-run.json
```

Requires an **already running isolated local mainnet-backed Surfpool fork**; this interface does not start/fund a live trading wallet or broadcast. The signed stage uses existing true signed three-distinct-venue source candidates, not a fabricated or pre-ranked graph candidate: graph topology and signed sample/economic evidence remain separate fields. No current live discovery totals, signed experiment results or profitable opportunities are established just by adding this command. The offline gate is mandatory for source export and signed trials. CI includes unit/integration control-plane tests; fresh actual run artifacts are required before completing M5-E2E-02/03. Next: capture real source-run artifacts, then attach source-verified multi-venue quoting/cost ranking to the candidate graph so selected opportunities (not only independent signed triangles) reach simulation.

## M5-E2E signed quote-ranked selection — 2026-10-26

The same authenticated source fixture identifier can now be carried from venue-native three-leg **gross indicative** quoting into the existing `offline_batch` signed Surfpool and rollback pipeline. With `--quote-input <base_units> --source-dir <dir> --signed-dir <dir> --observed-unix <unix>`, only fully quoted, **positive gross** source triangles are selected. The runner's `route_indices` argument explicitly limits execution; empty selection produces zero attempts, not default fallback. Existing source-coverage-mode experiments remain available without `--quote-input`. This does **not** establish net profitability: independently converted network/priority/compute/slippage costs and genuine signed parity are separate acceptance gates. The current exporter selects a small diverse set of source triangles before pricing; candidate breadth and route-specific sizing remain open. The unit tests use mocked fixture/provider data, not new live market evidence.

## Actual CI source opportunity evidence — 2026-10-26

Focused CI run #40422666919 succeeded. Downloaded and inspected the **actual** `m5-multi-size-source-opportunity-evidence` artifact (ID 12698981018): ten real source-authenticated triangle fixtures across starting WSOL sizes 10,000 / 100,000 / 1,000,000 base units. Fully quoted routes were **2 / 2 / 0**; blocked were **8 / 8 / 10**; indicative gross-positive candidates were **0 / 0 / 0**. Dominant blockers are DAMM v2 fee/curve state (three at each size), DLMM bin and variable fee state (three at each size), PumpSwap effective fee state (two at the two lower sizes), and concentrated-tick crossing at the largest size (four). This is a bounded source set, not market-wide seven-venue absence. From signed offline receipt artifact ID 12698722474, actual signed triangle 03 input size was **100,000,000** units, unlike all three quote sweep sizes. Do NOT compare those signed amounts to quoted 10,000/100,000/1,000,000-unit outcomes as pricing error or profit proof. Price disagreement requires same source route AND same initial amount. Gross-positive count zero, net validated profits zero. Simulation acceptance exists as independent evidence but is not a same-size quote acceptance.

## M5 authenticated graph topology evidence — 2026-10-27

Focused CI #40433638735 and non-v4 #40433638732 both **passed** at HEAD `41b4fbd`. The actual downloaded broad-discovery artifact (ID 12702983994) established **25 authenticated pools across seven venues**, **16 distinct token mints, 16 distinct mint pairs, and a token 2-core of only 3 mints / 3 edges**. It returned **40 two-hop cycles, 40 three-hop cycles, zero four-, five-, six-hop cycles**; the first two lengths were each truncated at 40, while the latter three were exhaustively empty for this authenticated inventory. This is **lack of token graph connectivity**, not evidence of no market-wide multi-hop opportunities. The 25 pools contain many parallel pool choices on one mint pair (six venues), which increase route multiplicity but not longer independent token cycles. The source public candidate scanner was capped at only four per venue and did not pass real registry pairs to Raydium API prioritization. This batch enlarges the bounded trial to eight candidates per venue and prioritizes cross-venue peer-mint Raydium leads, but **new results are not yet verified**. Full signed acceptance is strict and can fluctuate across fork observations: the preceding #40431907640 verified 24/30 adaptive routes and #40431907611 verified 11/12, whereas the later #40433638732 and #40433638735 succeeded. Never weaken these gates or represent observed zero four-through-six cycles as exhaustive global absence.

## Rules that stop duplicate work

- **Inspect existing implementation and latest CI artifact before opening a work item.** "Not fully validated" does not mean "not implemented".
- **Reuse** the existing seven venue builders, primary pool decoders, `arb/atomic_graph_coordinator.py`, signed offline runner, independent rollback assessor, and route inventory. Do not replace these or create competing engines.
- Changes must close an **unchecked acceptance item** below. Each PR/commit references a checklist ID and actual evidence (test name, workflow URL, artifact, route count).
- Historical 42/42 two-instruction atomic proof is **DONE** and must remain preserved. It is distinct from adaptive full-output consumption and source-exact quote verification.
- Keep the user's 2–6-leg goal **one generic route algorithm**. Do not write separate engines or 42×5 hardcoded route lists. Varying hop count is a parameter, with small representative integration tests and per-venue adapter checks.
- `actionable:false`, `live_execution_approved:false`, `broadcast:false` always.

## Audited baseline — do not redo

- [x] **DONE-01 — Seven active primary pool decoders.** Orca Whirlpool, Raydium CPMM/CLMM/AMM v4, Meteora DLMM/DAMM v2, PumpSwap. See `arb/execution_target_matrix.py`, `arb/next_ten_fork_pool_probe.py`.
- [x] **DONE-02 — Venue-specific instruction adapters.** `arb/venue_swap_adapter.py` delegates to implemented swap builders for all seven. Keep these, address missing protocol *pricing* state separately.
- [x] **DONE-03 — Atomic transaction infrastructure and rollback.** `arb/atomic_graph_coordinator.py`, `arb/next_ten_signed_atomic_offline.py`, `arb/next_ten_atomic_evidence.py`. Historical 42/42 signed isolated atomic/rollback accepted in CI #40147853880. This proves *two-leg atomicity* rather than adaptive full consumption or live trading.
- [x] **DONE-04 — Two-leg signed amount-adaptive execution capability.** Signed standalone first leg -> its actual SPL output -> second leg amount -> signed atomic simulation with CPI/rollback. Both CPMM↔AMM v4 directions confirmed in CI #40200874067; the new strict two-route gate passed CI #40201603613.
- [x] **DONE-05 — Existing generic 2–6 instruction compiler.** `compile_route` in `arb/atomic_graph_coordinator.py` already accepts 2–6 closed connected legs. That is **not** a 3–6 signed runtime proof.
- [x] **DONE-06 — Generic amount propagation planner module.** `arb/adaptive_route_amount_planner.py` handles 2–6 signed-observation amounts. Today it is a component, **not yet wired** into 3–6-leg signed run.
- [x] **DONE-07 — Seven indicative exact-input quote branches and source-account fundamentals.** `arb/authenticated_quote_provider.py`, `arb/fixture_pool_fundamentals.py`, `arb/fixture_aux_fee_decoder.py`, `arb/raydium_amm_v4_open_orders_reserves.py`. Protocol-exact auxiliary state and real signed quote accuracy are incomplete, **not absent adapters**.
- [x] **DONE-08 — Thirty non-AMM-v4 adaptive trial pipeline.** `.github/workflows/non-v4-adaptive.yml` ran CI #40202601743 with successful jobs including strict `audit-adaptive-30`. Confirm per-route evidence from the acceptance artifact before promoting route counts.
- [x] **DONE-09 — Source fixture manifest, hydration and fail-closed provenance.** Existing source-byte integrity and fork readback are in place; independent upstream authenticity is NOT established.

## Open milestones — implementation and acceptance only

### M5-A — Repair/complete existing adaptive two-leg coverage (priority 0)

- [ ] **A01 — Confirm exact per-route adaptive counts using both actual CI JSON acceptance artifacts.** CI #40202601743 non-v4 strict audit succeeded; CI #40205085522 focused AMM-v4 job failed because acceptance mistakenly selected **24** `remaining` pairs but all 12 AMM-v4 receipts passed (12/24). Fixed selection to only the 12 AMM-v4 pairs; fresh CI rerun pending. Do not conflate the filtered denominator with evidence of other routes. Never report all 42 adaptive passes until both strict artifacts support that.
- [ ] **A02 — Make the generic adaptive route coordinator the default research path.** Eliminate production/research reliance on legacy fixed 1,000 intermediate amount for any newly planned adaptive route. Preserve legacy mode only for labelled historical regression. Use per-leg observed-output planning; fail closed when the preflight state changes or amounts diverge.
- [ ] **A03 — Enforce signed post-execution continuity for every intermediate account.** The actual two-leg gate already exists in `arb/m5_adaptive_signed_acceptance.py`; reuse it. For N hops check each intermediate pair, signed CPI deltas and final balances; verify rollback with a negative control. Do not treat preflight output as in-transaction dynamic binding.

### M5-B — One reusable 2–6-leg route engine (priority 1)

- [x] **B01a — Connect signed-observation planner to existing seven-venue compiler.** Implemented and unit tested; no signed N-leg runtime evidence.
- [ ] **B01b — Integrate generic compiled N-leg plan into signed offline runner.** Two-leg adaptive runner now calls the same coordinator rather than manually setting second input; 3–6 signed runtime path remains open. CI for this integration pending.
- [ ] **B01 — Integrate `adaptive_route_amount_planner.plan` with the existing graph compiler and venue swap adapter.** Inputs: authenticated pool sequence, mint path, ephemeral token-account map, exact initial amount. Outputs: venue-encoded per-leg amounts/floors and signed offline transaction; no duplicated venue logic.
- [ ] **B02 — Specify amount consumption semantics per adapter.** Ordinary exact-input instructions contain signed fixed amounts; observed previous-leg output in standalone preflight is a *planning observation*, not guaranteed real-time variable transfer. Investigate available per-venue consume-entire-balance behavior or explicit on-chain routing program only if proven needed and feasible. No silent residual token balances.
- [ ] **B03 — Generic route termination.** Open connected interoperability paths are now opt-in at the compiler (`require_closed=False`); runtime stop policy remains open.
- [ ] **B03b — Complete runtime route stop policy.** Stop at configured hop limit (2–6), valid terminal mint/strategy goal, or risk/fee rejection; open X→Y→Z paths are allowed for interoperability checks, while closed arbitrage paths require final mint = initial mint. Do not force every research route to return to the start mint.
- [ ] **B04 — General signed offline verification.** Added integrated signed N-leg Surfpool simulation entry point with generic CPI hop checks and last-instruction negative rollback; actual authenticated 3–6-leg runtime receipts remain outstanding.  Added strict generic N-1 SPL CPI credit/debit reconciliation using existing signed inner-instruction decoder; real 3–6-leg route execution and rollback still need authenticated connected fixture and signed artifact.  Existing legacy/v0 signing is now reused for an arbitrary 2–6-leg ordered instruction sequence with per-hop account-linkage checks; full signed runtime CPI and rollback still pending.  Generic signed N+1 balance/rollback audit added in existing coordinator, but N-leg CPI and signed runtime evidence are still required. Reuse legacy/v0 packet assembly and `simulateTransaction`; extend token-flow accounting and rollback to N intermediate accounts. Test representative 2/3/6-hop cases plus errors; **not** every combinatorial venue chain.
- [ ] **B05 — Record execution limitations faithfully.** Packet size/compute/account limits and input-output drift must block unproven routes, not trigger a false green.

### M5-C — Pricing, discovery and economic research (priority 2, parallel)

- [ ] **C01 — Resolve real source-derived effective fee and liquidity gaps:** CPMM creator-fee placement; Orca/CLMM directional ticks; DLMM bin liquidity; DAMM fee state; PumpSwap effective fees; AMM v4 OpenOrders/PnL. Extend existing decoders, no alternative quote engine.
- [ ] **C02 — Quote-vs-signed empirical parity with aligned amounts and provenance.** Currently **zero independently validated samples**. Fix the precise state/slot/fee provenance blockers; preserve independently verified atomicity as separate evidence.
- [ ] **C03 — Observed costs and downside.** Convert *observed* compute/network/priority fees and route costs into comparable start-token units with verified conversion inputs. Do not infer costs or profitable trades from simulate-only quote outputs.
- [ ] **C04 — Make existing discovery, market registry and opportunity graph supply candidates to the coordinator.** Existing: `arb/raydium_public_pool_discovery.py`, `arb/market_state_registry.py`, `arb/opportunity_graph.py`, `arb/research_engine_pipeline.py`. Wire and harden, don't rewrite.
- [ ] **C05 — Continuous monitoring/indexing (M6)** deferred pending reliable M5 source-state and user's RPC/budget authorization.

## C01 — Repair source-binding assertion order after CI #101

Focused CI #40229037828 failed two newly introduced fee source identity tests because the captured native fee diagnostic had not actually enforced the decoded pool configuration address and venue linkage. Added these checks *before* any native fee claim is accepted, alongside explicit authenticated trade-rate type/range validation. On error all intermediate decoded values are discarded, as the prior C01 evidence rule requires. Regression tests now cover contradictory identities and malformed native trade rates. The unrelated signed execution and rollback audit jobs in #101 succeeded. New commit CI remains pending.

## M5-B01/C02/C03 — Direct execution evidence gates instead of more false completion claims

Added a per-signed-route source-pricing/economics gate that requires all three quote comparisons to exist, requires each to be independently verified rather than merely indicative, and requires separately observed fee provenance, authenticated SOL→start-mint conversion, and net-profit evidence. It attaches precise route-and-venue blockers to the existing signed batch artifact, without changing or duplicating the compiler. Signed CPI/rollback success is recorded independently and is **never interpreted as pricing accuracy or realized economic profit**. Pricing across seven venues remains an open substantial protocol implementation task, and isolated Surfpool cannot prove paid transaction network fees.

## M5-B01 — Raise hard genuine signed venue diversity gate

Following CI #118's independent three-triple CPI/rollback evidence and successful full CI #121, the focused CI's multi-route acceptance threshold now requires **three unique distinct venue triples**, not two. The per-route independent signed acceptance still verifies source pools, SPL CPI and last-hop rollback before a venue triple counts. The eight-source-candidate bound remains a discovery budget, not evidence of eight successful routes. New CI must prove the expanded minimum again.

## M5-B01/C02 — Expand source trial breadth and measure parity without claiming provenance

Increased the genuine source-authenticated distinct-triple CI exploration bound to ten candidates; independent signed CPI/rollback gate still requires at least three unique successful venue triples and does not count attempted candidates. Signed-input quote diagnostic now reports minimum/maximum observed deviations and exact integer matches across computed directional quotes, with explicit **indicative-not-validated** language; rollup separates these diagnostic matches from the zero independently source-validated quote samples. This provides directly measurable errors using real execution amounts, not fabricated source pricing.

## M5-C03 — Native wrapped-SOL denomination is an exact start-mint conversion

The observed signed route economics function now recognizes an authenticated starting mint equal to the native wrapped-SOL mint and uses the exact SPL lamports-per-SOL unit equivalence, **not an inferred exchange rate**. When a separately observed lamport transaction fee is supplied, the cost can be converted exactly into WSOL base units without an external price oracle. Contradictory supplied conversion rates fail closed. For non-WSOL starting mints, an authenticated price conversion remains mandatory. Isolated Surfpool does not produce evidence of paid fees; offline batch leaves that input missing and still blocks actual net profitability.

## M5-C02 — Actual three-pool source-derived quote decoding (not pair-only)

Fixed a functional reason for zero observable per-leg quote comparisons: `extract_pool_states` and `fixture_config_quote_projection.derive` previously accepted only *paired* source fixtures, so all three-venue quote probes failed before reading any CPMM or AMM v4 pricing state. Their native account decoders now operate over either 2- or 3-pool authenticated source manifests, checking each leg's own token mint pair rather than comparing every pool against the initial mint pair. CPMM quote path now feeds only the authenticated matched CPMM state into the existing quote provider, preventing incomplete unrelated venue pricing from blocking its own indicative quote. AMM v4 pricing now binds vault fundamentals by exact pool identity, not list position. Full protocol-exact parity remains unproven; this makes real signed-input comparisons possible on the existing source fixtures without falsely upgrading quote provenance.

## M5-B01/C02/C03 — Signed-route break-even economics and parity observability

Extended the **actual signed** three-venue economics pipeline to derive a break-even total fee/slippage budget denominated in start-mint base units, an empirical gross return in basis points, and fee-free downside break-even budgets. It uses only starting and terminal signed SPL balance deltas (not quotes), preserves unverified cost and price conversion gates, and never marks profit authenticated. The signed per-leg parity report now retains terminal signed output and gross delta with input-aligned probe counts. Route CI summary carries priced/blocked leg counts and break-even budgets per accepted route. These are *observable costs that a route could afford*, not real spent transaction fees; missing SOL conversion and protocol-exact quoting remain blockers.

## M5-B01/C02/C03 — Cross-route signed, pricing and economics evidence rollup

The multi-route isolated signed trial now generates `evidence-rollup.json` alongside the individual receipts. The rollup derives *accepted signed route and distinct venue counts* only from the independent acceptance output, counts **actual** indicative priced legs and missing quote blockers separately, and collects **observed gross start-mint deltas** and precise unavailable fee/conversion blocker counts. Pricing and economic acceptance remain deliberately zero when these gaps persist; broadened route attempts never promote a quote to protocol-exact or a gross delta to net profit. This makes the most consequential missing work visible per CI run without adding a parallel execution engine.

## M5-C02 — Canonical concentrated-liquidity source account authentication

Focused CI #198 and Non-v4 CI #128 passed before this change. Captured Raydium CLMM TickArrayState accounts now must resolve to their canonical tick-array PDAs and match the protocol tick spacing before quotation, while Meteora DLMM BinArray inventories require canonical pool-linked PDAs, valid version and an array containing the actual active bin. Absent required state remains quote-blocked and does not change signed CPI/rollback acceptance. These checks do not imply protocol-exact fee or tick math.

## M5-C02 — Signed fork quote measurement integrity and integer-error evidence

Preceding CI focused #180 and non-v4 #110 passed. Three commits harden empirical quote comparison against mismatched leg identity, wrong signed delta and unaccepted CPI receipts; eliminate re-quoting the same signed batch twice and correct emitted aggregate JSON format; and add per-venue absolute integer price errors with maximum deviation. All observations still require the existing genuine signed Surfpool and rollback evidence. No protocol exactness is claimed from indicative parity alone. No coordinator modification or broadcast.

## M5-C02 — Empirical signed fork price-versus-execution artifact

Three commits add an empirical per-venue source quote versus accepted signed Surfpool swap comparison to the existing independent three-venue batch: store the observed signed input/output, same source fixture manifest/slot, native quoted output and exact base-unit signed-minus-quote error. Per-route artifacts and aggregate per-venue exact/mismatch/blocked counts are written for CI inspection. Samples without accepted CPI/rollback proof or account-derived quotes are explicitly blocked. **Parity matching indicative arithmetic is not automatically protocol-exact validation.** No new RPC transaction broadcast, coordinator rewrite or paper quote inference.

## M5-C02 — DLMM directional multi-bin research pricing

Baseline focused CI #174 and non-v4 #104 passed. Three engineering commits implement bounded multi-bin Q64 price traversal, partial liquidity consumption per bin, exact-input conservation, directional walk checks and strict insufficient-liquidity rejection. The venue adapter owns it; coordinator untouched. Optional independently decoded per-bin effective fee rates permit dynamic fee changes across bin transitions. Unit tests cover crossing, fee variation and invalid inventory. **Not yet fork parity:** externally supplied bins/rates require a trusted on-chain bin decoder and signed simulation evidence before claiming source-exact output. Broadcast remains disabled.

## M5-C02 — Meteora DLMM and DAMM v2 venue quote research models

Three substantive commits add bounded DLMM Q64 price one-bin exact-in estimates (with fee/capacity checks and refusal to cross bins), and DAMM v2 input/output fee-side integer constant-product research math. The generic venue quote adapter delegates to these new independent venue implementations and requires synchronized externally authenticated bin/dynamic-fee evidence and appropriate DAMM curve configuration; no default fee tier or guessed bins. Upstream Meteora documentation notes DLMM bin walks and volatility fees and DAMM fee-denomination differences. These are **indicative prototypes**, not source-decoded end-to-end or validated Surfpool signed quote parity. No coordinator change or broadcast.

## M5-C02 — Parallel venue-native source-bound pricing

Three engineering commits add a venue-only research quote interface for all seven adapters, reuse existing authenticated bounded Orca and Raydium CLMM arithmetic plus PumpSwap's venue-specific virtual-reserve/fee-bucket pricing, and strictly reject unauthenticated DLMM bin traversal or DAMM v2 dynamic fee models. Explicit same-slot boundaries and dynamic-fee provenance are mandatory. The coordinator is untouched. These are source-bound research interfaces and tests, not a claim of seven working protocol-exact signed swap quote paths or actual Surfpool parity runs.

## M5-C02 — Raydium native effective reserves (venue-owned)

At baseline focused CI #163 and non-v4 CI #93, both passed. Inspected upstream Raydium cp-swap PoolState::vault_amount_without_fee: fee liabilities are protocol, fund and creator accumulations owed from each raw SPL vault; using raw vault amounts as invariant reserves is wrong. Three substantive commits implement six packed accrued-fee fields at canonical offsets, a strict venue-local reserve subtraction with underflow checks and source-fixture quote integration. This improves pricing fidelity for creator-fee and trade-fee pools, but exact signed parity against real forks is still separately required. No coordinator fee implementation, broadcasting or funded swaps.

## M5-C02/C03 — Explicit native CPMM rounding models and negative gross economics

The preceding focused CI #152 and non-v4 #82 are green. Three linked commits now compute three alternative *integer* directional CPMM quote treatments from the real source-bound vaults/fee configuration, classify which (if any) agrees with each signed CPI output, and safeguard gross-loss routes against being interpreted as economically recoverable by network fee calculations. CI exercises rounding model classification and the independent SOL fee-payer accounting. Alternative quote agreement is an empirical diagnostic, not verified protocol-exact source execution. Existing signed CPI and rollback admission remain unchanged.

## M5-C02 — Raydium CPMM native vault/fee rounding compared with signed receipts

Three connected engineering commits: source-authenticated CPMM vault reserves and native configured fee ppm now produce a directional integer fee-rounding *output range*; the quote fixture provider carries the bound from the actual selected pool and mint orientation, and accepted three-venue signed CPI output is checked against it. Explicit tests verify both reserve directions, signed boundary comparison, and invalid inputs. Existing signed 3-venue CPI/rollback engine is untouched. This improves source-derived price explanation but creator-fee configurations remain blocked; out-of-range results are not marked protocol-exact parity.

## M5-C02/C03 — Native fee-rounding output interval, validated signed fees and non-WSOL cost sensitivity

Baseline focused CI #146 and non-v4 #76 passed. This three-commit push verifies signed packets before fee-for-message requests, exposes optional fee sensitivity for non-WSOL starts with conversion explicitly unauthenticated, and implements AMM v4 fractional fee *floor-vs-ceiling output interval* from the same source-bound adjusted reserves. Signed per-leg diagnostics now show whether the observed token amount falls within that computed rounding interval. This distinguishes rounding explanations from larger price-model error without incorrectly declaring protocol-exact parity. No network fee is deducted from token output, no simulated fee is treated as paid, and source-derived AMM v4 pricing remains indicative.

## M5-C02/C03 — Three-commit precision and separate-fee-payer accounting

The green preceding baseline is focused CI #143 and non-v4 #73. This push fixes the misleading implication that swap output itself funds transaction fees: signed observed token input/output and gross profit are kept as **unchanged start-mint SPL balances**, with a separate SOL fee-payer asset ledger (paid fee absent on offline simulations, optional quoted signed-message fee explicitly separate). A second commit carries native AMM v4 fractional-fee floor/ceiling intervals and rounding uncertainty into actual signed-leg price diagnostics; no 0-bps match misclassification. CI tests cover both paths and arbitrary non-WSOL starts, for which SOL conversion remains unverified. These are not paid fees or full protocol-exact price proofs.

## M5-C02/C03 — Native pricing linked to signed outputs and bounded fee scenarios

This three-commit iteration extends protocol-native AMM v4 pricing proof with its on-chain u64 numerator/denominator included alongside *actual signed leg input and output* and exact integer deviation; native fraction evidence and observed execution are now linked per leg. Economics derives a fee-inclusive **estimated** WSOL downside curve only when isolated RPC supplied a getFeeForMessage lamport quote for that signed transaction. No simulation-only fee is treated as paid, no price oracle is guessed, and getTransaction evidence is not attributed to the signed offline route without a matching settled transaction signature. CI runs dedicated native-parity, WSOL fee and source-attribution regression tests. All signed CPI/rollback baseline safety gates remain unchanged. This still does not prove fully protocol-exact cross-venue pricing or realized net-profit.

## M5-C01/C02/C03 — Exact AMM v4 native fraction + signed-message fee source

Three functional commits: AMM v4 account-derived quote state now retains the **native on-chain u64 fee numerator and denominator**, allowing exact rational computation over OpenOrders/PnL-adjusted reserves; the quote is also computable when the fee fraction is *not exactly representable as ppm*, rather than incorrectly blocking a legitimate pool. When ppm is exactly representable, the existing approximate model is compared and its delta preserved. It is a protocol-specific integer pricing model but remains **indicative** pending independent signed output parity and timestamp provenance. Signed N-leg simulation now queries *getFeeForMessage* against the exact serialized signed message on **local isolated Surfpool**, preserving the SHA256 message binding and estimated lamport fee separately from actual paid network fees; simulation never establishes paid fees. Gross economics emits this exact message estimate when present but continues to block net profitability without independently observed paid fees and conversion. Focused CI adds lossless fractional math, unavailable estimates, non-ppm pool and isolation tests. Do not mark C01/C02/C03 fully accepted until live-independent source evidence is established.

## M5-C02/C03 — Actual integer signed parity and fee observation boundary

Three substantive engineering commits in this push: (1) signed account quote parity now records signed-minus-source base-unit deltas, exact integer matches and ceiling bps, because truncated 0 bps previously disguised nonzero SPL mismatches; (2) economics now refuses to label a caller-supplied fee rate as independently observed, requires a separately identified Solana fee observation, and preserves simulated scenarios as unverified; (3) the real multi-route batch runner accepts optional per-route fee-observation maps without fabricating fee inputs, and these features run in CI. **No simulated transaction is evidence of actual fee payment**; any source fee observation must be linked to independent evidence and should not turn research into trading approval. Previously accepted signed venue coverage remains the baseline. Protocol-exact pricing remains open; this work improves numerical empirical parity and provenance correctness rather than merely adding a counter.

## M5-B01/C02/C03 — Eight-candidate venue coverage and empirical signed downside

The existing single generic three-venue source/offline CI batch now attempts up to eight diversity-ranked authenticated venue triples (increased from four). Each route summary preserves its venue identity, signed compute usage, independent CPI/rollback acceptance, and gross start-mint SPL delta. The three-leg per-venue quote report counts actually computed directional quote comparisons and identifies both blocked legs and maximum *indicative* error in bps without promoting them to authenticated source-exact pricing. The signed economics report now emits fee-independent **gross downside scenarios** using only observed signed initial/final SPL deltas, even when lamport fees or conversion are unobserved. Net scenarios and profitability remain absent until source-attested cost evidence exists. This directly adds observable route and risk measurements, without making up protocol price or fee accuracy.

## M5-B01/C02/C03 — CI #118 demonstrated three signed venue triples; fix source comparison evidence

Focused CI #118's real Surfpool shard-zero job independently accepted **3 distinct genuine three-venue combinations** with signed CPI continuity and rollback, despite the separate fast unit-test job failing on a mocked missing parity key. The CI evidence reported venue triples DAMM v2/AMM v4/Orca, DLMM/AMM v4/CLMM, and Orca/AMM v4/CPMM. This satisfies the first expansion from one accepted triangle to three; full workflow remained red and cannot count as green. The signed N-leg coordinator now records its independently read **initial SPL balances** in the signed receipt so per-leg quote and economic probes can calculate actual observed output and gross start-mint delta instead of reporting unavailable (zero comparison legs). The source comparison additionally verifies both CPI intermediate received and consumed base units exactly match the pre-signed planned inputs and the initial/terminal SPL snapshot is coherent. Pricing remains indicative: protocol-exact sample count stays zero and net economics remains blocked without observed lamport fee plus independently authenticated SOL conversion.

## B01/C01/C02/C03 — Combined evidence acceptance and observed economics

A strict source/receipt cross-check now checks each independent signed three-venue acceptance again and requires at least two **different venue triples**, not merely different cyclic orientations or pools. Its CI gate fails until there are two genuinely distinct accepted signed combinations; failed or unsigned trials cannot count. Quote diagnostics are still per signed leg, with unsupported source fee/liquidity states reported as blockers, not synthetic accuracy samples. New economics module takes the signed starting/terminal SPL deltas, then requires *separately observed* fee lamports and independently authenticated SOL-to-start-mint conversion before computing integer base-unit cost and downside scenarios. Because an offline simulation does **not** supply paid transaction fees or independent conversion, CI economics reports a blocker rather than inventing profitability. Tests cover both evidence gaps and integer conversion. These are hard acceptance and accounting changes; no source-independent quote sample is claimed.

## B01/C02/C04 — Multi-route source fixture and real signed trial batch

Added `arb/m5_distinct_venue_coverage_batch.py` to export up to 12 genuinely distinct pool-triangle fixture attempts and independently sign and evaluate each exported fixture. Reuses source exporter, universal three-venue offline runner, signed independent CPI/rollback acceptance, and CPI-to-quote diagnostic. Produces one durable receipt per candidate and summary counts of independently accepted routes; absent/failed candidates cannot be counted. Contextual source and offline runs must stay separated. Quote comparison still marks all samples as unverified until source-exact pricing proof is implemented.

## B01/C02/C04 — Multi-candidate signed three-venue expansion and per-leg signed output parity probes

A new coverage trial CLI iterates multiple authenticated three-distinct-venue source candidates in source discovery order, exporting a separate manifest-backed fixture for each and executing each via the existing universal signed N-leg coordinator. Each candidate retains an independent output/error receipt and does not count unless the separate signed CPI + rollback acceptance passes. The loop supports a bounded `--max-triangles` and keeps the existing single-candidate mandatory gate. For each source fixture and signed receipt, a new three-venue parity diagnostic joins signed CPI intermediate outputs to signed exact input amounts, then probes existing account-derived native CPMM/AMM-v4 quote implementations at signed per-leg amounts. Unsupported protocol venues and missing source-effective fee/tick data remain explicitly blocked: no fake protocol-accurate accuracy sample or live execution approval. The source and offline loop are CI wiring work; evidence requires fresh CI logs/artifacts.

## B01/C04 — Three-distinct-venue signed acceptance achieved, now mandatory

**Verified 2026-10-25:** AMM v4 Focused Atomic CI [#109](https://github.com/en0ma/sol/actions/runs/40237125333) passed all jobs. Shard-zero isolated Surfpool output: `SIGNED_N_LEG_ATOMIC_AND_ROLLBACK_VERIFIED`, with `signed_atomic_simulation_verified:true`, `rollback_failure_case_verified:true`, `broadcast:false`. An independently implemented acceptance script printed `{"accepted":true, "signed_cpi_and_rollback":true, "three_distinct_venues":true}`. Non-v4 Adaptive Signed Research [#39](https://github.com/en0ma/sol/actions/runs/40237125388) passed. This is **one** authenticated source three-distinct-venue signed triangle, not all venue combinations, not an economic profitability or quote accuracy proof.

The focused CI source job and shard-zero trial now **require** a triangle and require its independent signed CPI/rollback acceptance; previously the workflow silently skipped both when no triangle was discovered. A missing real authenticated candidate or failed signed execution is therefore a CI failure rather than an absent route. Preserve this hard acceptance gate across subsequent changes.

## B01 — CI #108 genuine signed triangle; repair receipt serialization and gate proof

Focused CI #40236014994 emitted `SIGNED_N_LEG_ATOMIC_AND_ROLLBACK_VERIFIED` for a three-distinct-venue source fixture in the shard-zero offline job. That is meaningful real signed Surfpool execution evidence, but the step subsequently failed while JSON-parsing the receipt because CLI output wrote literal escaped `\\n` after JSON instead of a newline. This prevented the independent acceptance and remaining focused jobs from finishing. Fixed receipt serialization and added a separately implemented three-distinct-venue signed receipt acceptance gate checking source mint topology, distinct pools/programs, source manifest, signed CPI, last-hop failure index, full intermediate consumption and safety flags. CI now invokes it for available source fixtures. **Do not mark B01 accepted until the new CI passes this independent gate.**

## B01 — Source triangle drift diagnosed in real CI #107

Focused CI #40235192608 genuinely discovered 30 three-distinct-venue mint triangles, but source fixture export rejected the first because the second source probe reported a different observed slot. Pool snapshots are collected at different RPC contexts; identical discovery and reprobe slot is not a valid invariant. The exporter now rechecks live pool mint/venue identity and decodes each pool's bytes from the **single contextual companion-account snapshot**, refusing drift there. Candidate slots remain recorded for provenance but are not required to equal the later contextual slot. Actual signed triangle success still unverified; code must be exercised in CI.

## B01 — Real source triangle trial in focused CI

The AMM-v4 focused upstream-backed source job now exports the first authenticated three-distinct-venue closed triangle (if one is available) using the existing read-only probe/exporter; it publishes both the fixture and count. The shard-zero isolated offline Surfpool job consumes this fixture through the signed universal coordinator, prints the actual signed/rollback status and uploads a dedicated route receipt. Missing source graph emits an explicit non-success receipt; a failed signed trial likewise cannot be counted verified. This exploratory path remains non-gating until a real three-distinct-venue receipt is accepted. **No claim of three-venue signed success until the new CI artifact is inspected.**

## B01 — Signed genuine three-distinct-venue runner integration

The existing `next_ten_signed_atomic_offline` runner now accepts `--three-venue-fixture` and reuses the established `simulate_adaptive_n_leg_offline` coordinator, its cumulative signed-prefix observations, SPL CPI ledger, and signed final-hop rollback. All three distinct source pool programs are hydrated from the manifest-bound fixture; the runner checks the hydrated pool mints and uses ephemeral SPL accounts with separate final/initial addresses. The positive route must close A→B→C→A, and the negative rebuild changes only final-hop floor. PumpSwap remains explicitly blocked pending its third-leg owner/account mapping; no claim of a successful three-venue signed route until real CI receipts independently pass. New tests focus on source topology and fail-closed cases. This runner is an opt-in research mode and does not alter historical 42 two-leg directions.

## B01/C04 — Three-distinct-venue source fixture export

Expanded the existing source fixture exporter to accept authenticated three-distinct-venue A→B→C→A candidates. For each selected leg it rechecks the discovered pool identity/slot on upstream-backed local Surfpool and reuses `venue_accounts` to gather venue-specific dependent accounts, then captures **all three pools and dependencies in a single contextual snapshot** with manifest hash and authenticated program ELF account inventory. It refuses changed candidates and missing source accounts. A separate indexed CLI mode emits a three-venue fixture with per-leg evidence and no execution claim. Fast CI mocks the read-only exporter. **Still unverified:** actual three-venue signed CPI/rollback. Next step is adapting the existing runner hydration and the existing generic coordinator to consume this three-pool fixture; do not mark B01 complete.

## B01/C04 — Actual authenticated three-distinct-venue route candidate discovery

The existing read-only source-pool probe now discovers genuine A→B→C→A *mint-graph candidates* involving three different supported venues, using only successful authenticated pool snapshots and observed slots. It rejects two-token alternating loops, reused pool addresses, incomplete source identities and unauthenticated candidate pools. Candidates are exposed directly in the existing probe artifact and are not hardcoded to venue triples. **This is not a signed third-venue execution proof**: the current pair fixture hydrator still supports only two pools, so three-pool fixture export and actual signed coordinator trials are the next blocker. Do not claim B01 complete or count any newly verified three-venue atomic route until CI shows real signed CPI and rollback.

## C01/C02 — Authenticated fixture quote-state joins

The existing fixture quote projection now joins native vault fundamentals to decoded source pools by distinct (venue, pool) identity instead of positional zipping. It rejects duplicate/missing pool identities, mismatched mints/slots, pool/config fee identity drift, and authenticated fee claims without a valid ppm. Regression tests include reversed source inventory order and invalid fee evidence, wired into fast CI. The projection remains indicative and cannot certify source provenance or signed output parity.

## C01 — Native CLMM fee bytes and source binding independent test gate

New focused CI tests exercise the real native CLMM decoder with constructed config-layout bytes, owner verification, on-chain fee bounds and pool/config tick-spacing agreement. The captured fee audit additionally rejects any decoder's returned configuration address that differs from the actual decoded pool reference or returned venue that differs from the source pool venue, then discards partially validated fees. New regression suites are **wired into the fast-safety CI job**, including the previously unconnected CPMM source-fee tests. The evidence remains offline account-layout/fixture evidence; quote accuracy remains zero independent signed comparisons. CI confirmation pending.

## C01 — Native source fee bounds and config identity

Added decoder-level fail-closed integer ppm constraints for both CPMM trade and creator fees, rejecting booleans, negative values and values at/above one million. A fee account must be referenced by a nonempty pool-derived address appearing exactly once in the contextual manifest inventory. The captured-fee diagnostic independently rejects an unauthenticated or out-of-range native trade rate even if a decoder returned a contradictory object. Added native decoder regressions. This does not attest independently sourced RPC or quote parity.

## C01 — Atomic native fee diagnostic claims

When authenticated CPMM/CLMM fee decoding fails at *any* point, the fee row is reset to source pool identity and explicit blocker before returning. Partially decoded (but invalid) trade rates and effective ppm are never leaked as authenticated values. Regression tests cover invalid and contradictory native configurations. This is evidence hygiene, not a source quote-parity pass.

## C01 — Native fee evidentiary consistency

The captured auxiliary-fee audit now rejects duplicate source pool identities, rejects any supposedly authenticated effective fee without an integer ppm in [0, 1,000,000), and rejects unverified creator-fee pricing falsely exporting an effective ppm. Errors remain diagnostic `*_CAPTURED_CONFIG_INVALID` rows and cannot establish quote parity. Tests cover CPMM creator-fee conflicts, CLMM missing authenticated ppm, and duplicate inventory. CI validation pending.

## C01 — Shared native CPMM/CLMM fee diagnostics

The existing captured-fee/compute audit now consumes native Raydium CLMM fee configuration evidence via the *existing* `decode_native_config_fee`, alongside CPMM, without inventing a CLMM creator fee field. Captured CLMM tick-spacing/config inconsistencies are explicitly blocked; the source-blocker aggregator distinguishes malformed native configuration and unverified CLMM fees. This is account-derived fee-field research only, **not** full tick-array liquidity, independent source attestation, protocol-exact output parity, or measured lamport costs. CI status pending.

## C01/C03 — Native CPMM fee evidence and signed compute headroom

The existing native CPMM auxiliary-config diagnostic now retains the account-derived **effective quote fee** only when authenticated (e.g., creator fee zero), and keeps it `null` where creator-fee placement remains unresolved. The signed compute diagnostic reports exact observed CU headroom relative to the protocol ceiling, with `null` when no credible CU evidence exists. Neither compute headroom nor source fee fields are converted into unmeasured lamports/start-mint profits. Empty configuration bytes fail closed. CI evidence pending.

## C01/C02 — Evidence-grounded source-blocker prioritization and compute-bound regression

The focused quote/fee research report now includes deterministic `prioritized_blockers`, containing actual affected route IDs and de-duplicated counts, ranked by missing source receipts, provenance, protocol fee/pricing state and quote continuity. This is a diagnostic queue rather than proof that unknown fees or stale source states are resolved. The captured signed compute diagnostic's stricter `SIGNED_POSITIVE_COMPUTE_MISSING_OR_OVER_LIMIT` sentinel is now correctly asserted by existing tests; added boundary regressions for bogus and valid compute values. CI confirmation pending; quote parity remains zero verified samples.

## C01/C02 — Source quote blocker classification

The existing focused CPMM/v4 signed experiment diagnostics now group actual fixture and receipt failures by provenance, source-derived quote availability, quote amount mismatch, signed SPL continuity and per-leg observed-input price probes. Repeated blockers count once per route and invalid probe inventories fail closed. Captured compute requires a positive value within the transaction limit. These are diagnosis improvements, not independently validated source quotes or fee conversions: quote accuracy remains zero verified samples until external source-vs-signed parity can be authenticated.

## B05 — Signed compute evidence and protocol ceiling

The generic signed adaptive observer and final multi-leg simulator now require positive integer `unitsConsumed` from signed `simulateTransaction` receipts, rejecting missing, boolean, nonnumeric, zero and values above the Solana 1,400,000 CU transaction cap. Observed compute units are retained on positive signed N-leg receipts. No synthetic compute allowance, profitability, priority fee or external source quote claim is inferred. CI regression tests added; commit CI pending.

## CI hardening: signed prefix atomic planner state

CI #40222691178 confirmed the preceding synthetic decoder fix still failed because its per-simulation account index was not reset before the second signed simulation. The corrected mock explicitly resets at each RPC result. The production cumulative observer now commits its planned instruction, amount and next expected index **only after** signing, simulation, all signed touched SPL identity/balance checks and persistent-fork no-mutation verification succeed. This prevents failed prefix probes from leaving partial state and invalidating a retry. A regression repeats a failed index to verify consistent fail-closed behavior. CI confirmation pending.

## CI follow-up: synthetic cumulative prefix fixture

Focused CI #40220902547 failed at `test_prefix_observes_each_signed_cumulative_output`: the mocked SPL decoder incorrectly reused its global account index on the second signed prefix simulation and returned a wrong mint. This is a regression fixture defect, not a reason to weaken the stronger production prefix account-identity checks. Fixture decoder now wraps per signed prefix touched-account count; rerun remains pending.

## Signed cumulative prefix full-account consistency (B01b/A03)

The default signed prefix observer now verifies *every touched* simulated SPL account, not only the next output: input debit matches its signed exact amount, earlier intermediate user balances are fully consumed, and the next output is positive and mint/authority-authenticated. Untouched future accounts may be null, consistent with Solana simulation. This closes a gap where a nonzero earlier residual or incorrect initial debit could silently flow into a later compiled input. Unit regressions cover both. CI validation pending; source-exact quote parity still unverified.

## Independent rollback instruction-index hardening

The three- and four-to-six-hop audits now parse the actual signed negative-control InstructionError index and demand the last swap instruction failed, rather than accepting an arbitrary error substring. Receipts also include a structured negative_failure_instruction_index cross-check. Older receipts without this field are accepted only when the raw error pinpoints the correct instruction. Tests reject early failures and contradictory indices. No trading authorization.

## Signed four-to-six actual evidence and independent acceptance — 2026-10-25

CI #40214148620 produced six positive signed atomic plus failed-final-leg rollback receipts across CPMM↔AMM-v4 **four, five and six swap** trials (two start directions each). All six receipts carry `SIGNED_N_LEG_ATOMIC_AND_ROLLBACK_VERIFIED`, signed CPI intermediate checks, and positive terminal balances; this is authenticated two-pool *alternating interoperability*, not seven-venue route evidence, on-chain runtime-variable inputs, closed arbitrage, or verified quote accuracy. A new independent strict acceptance gate validates all six receipt files and is required to pass in future CI; at commit time its run is not confirmed.

## Four-to-six signed offline exploratory trials

The same source-backed CPMM/v4 runner now accepts `--adaptive-hops 3|4|5|6`, alternates the two source-authenticated pools/mints, uses N+1 distinct SPL token accounts, and builds a last-leg failure instruction on the correct parity without duplicating the engine. CI records 4-, 5-, and 6-leg exploratory receipts separately under `m5-four-to-six-hop-signed-trial-receipts`; these are **not** independently accepted and may fail packet limits or shared-pool state constraints. No success or profitability credit before inspecting artifacts.

## Three-hop verified signed runtime — October 25, 2026

CI [#40212458787](https://github.com/en0ma/sol/actions/runs/40212458787) produced two genuine signed offline **three-hop** receipts with `SIGNED_N_LEG_ATOMIC_AND_ROLLBACK_VERIFIED`. CPMM→v4→CPMM consumed 8,203,755 then 80,666,106 intermediate units, ending with 4,653,406 terminal units; reverse v4→CPMM→v4 consumed 10,119,208 then 80,718,247, ending with 8,168,031 terminal units. Both had zero user intermediate SPL residuals and failed their signed negative controls at instruction index 2. These are A→B→A→B **interoperability paths**, not closed arbitrage nor quote accuracy, and their upstream source slot is not independently attested.

A separate strict independent CI audit of the actual two three-hop receipts is now mandatory; passing overall workflow alone must never award credit. Remaining: route-general 4–6 signed cases, effective-fee and quote parity, and continuous market-state research. No broadcast.

## Three-hop execution blocker from actual CI evidence

CI #40211600343 completed green, but **both** trial receipts in `m5-three-hop-actual-signed-receipts` were BLOCKED with `missing three-account local token snapshot`. That message came from legacy `_post`, which strictly expected three SPL accounts while the real trial provisioned four. Widened the existing synchronized account reader to 3–7 unique aligned accounts, preserving mint/authority, owner and slot checks. A green workflow does not mean three-hop passed. Rerun trial to locate the next actual execution boundary.

## Actual authenticated three-hop research trial

The pre-existing CPMM/v4 pair fixtures now drive A→B→A→B signed three-swap trials in both directions, reusing the first authenticated venue pool on leg three. This uses four distinct ephemeral SPL accounts, the cumulative signed prefix observer and generic N-leg signer/CPI/rollback engine. Evidence artifact: `m5-three-hop-actual-signed-receipts`. Trial execution and acceptance are not yet confirmed; do not promote the route count without signed receipts.

## Execution order and proof of progress

1. Read latest branch, `AGENTS.md`, this ledger, roadmap, both adaptive CI artifacts and failed acceptance logs.
2. Fix **A01** and update actual verified/unverified counts; do not make green atomicity substitute for adaptive continuity.
3. Complete **A02–A03** using existing coordinator/adapter/runner; then **B01–B05** with a single N-leg algorithm.
4. Execute **C01–C04** in parallel when source state and test cases exist.
5. Every meaningful commit: mark only supported checkboxes, cite SHA/run/artifact, record failure or evidence gap in the PR. No more reporting-only "blocker" modules while executable acceptance remains open.

## CI correction — 2026-10-25\n\nFocused CI #40209685513 failed in synthetic N-leg execution test after a deliberate safety hardening: its mocked successful simulation did not supply signed post-account data. The production validator correctly rejected it as `SIGNED_POST_BALANCES_UNVERIFIED`, so the fixture now supplies explicit mocked post balances to reach the intended missing-negative-control branch. Do not relax production validation. CI rerun pending.\n\n## B01b implementation — cumulative signed prefix observation

The shared signed N-leg runner now supplies a default prefix observer when no observer is injected. It builds each next exact-input instruction through the **existing venue adapter**, signs and simulates all prior legs together on the unchanged offline fork, reads the actual intermediate SPL output and passes it to the next leg. It rejects failed/oversized signed prefixes and mutated fork balances; it does not claim true on-chain runtime-variable inputs. Remaining work: authenticated 3–6-leg source fixture and fully verified signed receipt. CI tests are added; actual signed N-leg CI proof is still pending.

## Current signed N-leg runtime integrity

The integrated simulator now validates the actual positive signed post-transaction SPL account snapshots for every boundary, verifies mint/authority identities, exact initial debit, zero intermediate remainder, and positive terminal credit **before** checking negative rollback. Missing simulated account data is rejected; standalone preflights and CPI-only evidence cannot replace terminal reconciliation. Synthetic CPI test corrected to distinguish the pool vault source from the user's intermediate token account. Actual signed three-to-six-leg runtime evidence still pending.

## Current signed N-leg packet regression\n\nCI #40207778125 failed in the synthetic three-hop account-linkage fixture: its mocked account indexes pointed to the wrong slots. Fixed mock instruction indices to match the test account-key table, preserving strict production linkage validation. Re-run CI before marking B04 complete.\n\n## Current independent evidence links

- Historical 42/42 signed atomic: https://github.com/en0ma/sol/actions/runs/40147853880
- CPMM/v4 adaptive 2/2 actual receipts: https://github.com/en0ma/sol/actions/runs/40200874067
- Two-route adaptive acceptance green: https://github.com/en0ma/sol/actions/runs/40201603613
- Focused 12-route adaptive gate failed (not 12/12): https://github.com/en0ma/sol/actions/runs/40202601761
- Non-v4 30-route adaptive workflow green; audit artifacts require review: https://github.com/en0ma/sol/actions/runs/40202601743

All proof concerns local isolated Surfpool signed simulation only. No independently attested source-to-fork quote accuracy and no funded trades.

## M5 Blockzilla experimental acceptance — 2026-11-27

- [x] Feasibility (native Compact V2 fallback): archive retrieval and finalized independent sample match in GitHub Actions; actual artifacts inspected. HTTP gateway remains unavailable.
- [x] Discovery: existing seven-venue source decoder/vault verifier authenticated three novel hints; measured 43→43 three-hop topology separately from primary inventory.
- [ ] Follow-up: equal-budget control comparison, 2–6-hop native quote and cost parity, independent signed Surfpool acceptance. No archive transaction substitutes for these gates.

Blockzilla HTTP feasibility attempt #46002136898 failed (artifact 15198772221 inspected: zero bytes, zero crosschecked blocks). Native pinned Compact V2 fallback implemented; keep both acceptance boxes unchecked until actual archive and source artifacts pass.

Blockzilla #46027571576 false green: artifact 15213190388 proves seven HTTP 403 responses, zero bytes. Native/source jobs skipped because routing output was not written. New mandatory evidence gate and direct output writer added; both empirical acceptance boxes remain unchecked.

Blockzilla run 46050780906: HTTP 403 confirmed (artifact 15224361688), fallback routing and mandatory failure gate behaved correctly; native gxhash build failed for missing AES/SSE2. Documented target-cpu=native build flags, CPU preflight and durable build diagnostics added; empirical boxes still unchecked.

Blockzilla #46072784974: native pinned compilation/CLI checks passed; artifact 15234275586 shows all seven scans SIGXFSZ and empty outputs. Separate cache and output budgets implemented, acceptance remains unchecked until real data and source authentication pass.

Blockzilla run 46073543937 passed all five jobs, artifacts 15234735363 and 15234061998 inspected: 295 successful venue records, 8 unique independent transactions, 62 hints, 3 novel source-verified pools, no incremental three-hop starts. Native feasibility and identity discovery accepted; same-window direct RPC comparison implemented, comparative savings and signed route gains remain unchecked.

Blockzilla #46074722274 reproduced three identities; direct same-window full-block control failed 8/8, comparison incomplete (artifact 15234697024). Existing paired native indicative quote and isolated signed runner now wired to novel pool pairs, separate artifacts. Pricing parity, independently audited raw packet/rollback beyond existing pair runner, 4–6-hop and net benefits remain unchecked.

Blockzilla run 46075676623: source 4/4, existing pair signed/rollback 4/4, all negative gross and no full native quotes. Artifacts 15235555309/15234980735 inspected. Added exact signed-leg input model comparison and independent legacy packet/recorded simulation artifact recheck; empirical recheck pending. No primary coverage credit or net gain.

Blockzilla #46076493040 accepted 4/4 legacy packet rechecks and 6/8 native modeled leg samples. Actual bin bytes support SDK ceil capacity correction; independent local replay reconciled the two remaining outputs. Fresh CI parity not yet established.

Blockzilla #46078021778: 4/4 independent packet audits, 8/8 exact sample outputs, 36 tests; new output-denominated DLMM MM model, opt-in modeled chain and original-source recomputation wired. New mode empirical parity and net benefit unverified.

Blockzilla #10 46079627951: 8/8 exact leg outputs and 4/4 complete modeled terminal matches with independent source recomputation; all gross negative. Added bounded archive-derived 4–6-hop source/quote/sign/audit experiment, no empirical result yet.

Blockzilla #11 46081825787 failed at regression test (23 tests, 1 error); downstream skipped and evidence gate rejected. Corrected no-anchor contract, seed-first graph enumeration and signed attempt reconciliation. No new multihop acceptance.

Primary #294 46083652902 123/140 signed,66/74 starts,117/133 pools. Blockzilla #12 46083652900 four 4/5-hop independent audits, 6-hop 76 resolved keys rejected. Added AMM v4 ceiling fee fixture model and lock-aware bounded candidate alternatives. No positive net or six-hop acceptance.

Primary #295 46088719280 repeats 123/140 signed,66/74 starts,117/133 pools. Blockzilla #13 46088719256 failed six-hop graph regression (0 candidates vs 2); corrected return-path distance window and bounded DFS edge visits. No fresh native or signed evidence.

Blockzilla #14 46110307072 14/14 available signed multihop model leg matches, four DAMM SDK unavailable; 4/4 independent audits, no six-hop capture. Official SDK audit build and diversity integration pending CI.

Blockzilla #15 46112159892 accepted 8/8 multihop including 4/4 six-hop, 40/42 modeled legs, 4/4 DAMM official SDK, six terminal matches; all net negative. CLMM bitmap-aware missing-array correction wired from actual source bytes, fresh CI pending.

Blockzilla #16 46113852671 42/42 multi-hop leg and 8/8 full-chain matches, 8/8 independent audits; pair 8/8. All estimated net negative. Added dedicated PumpSwap triangle directions, non-promoting fee hypotheses and comparable signed net ranking; new CI pending.

Blockzilla #17 46115468678 12/12 independently audited multihop, PumpSwap 4/4 signed,2/4 previous scenario matches,42 deterministic matches,8 CPMM projection blocked. New event/CPI audit and buy curve net-minus-one hypothesis; fresh CI pending.

Blockzilla #18 46116220241 12/12 independent,48/50 deterministic native samples,4/4 PumpSwap scenario/event matches, two DLMM discrepancies. Clock bracket, independent event and observed native funding audits plus opt-in preselected PumpSwap research chain pending CI.

Blockzilla #19 46118938733 all 12 signed/independent and terminal source/execution-clock models match, 54/54 sample outputs including four preselected PumpSwap research models; no positive net. Bounded pre-sign grid, independently recomputed size selection, contiguous DLMM expansion and limit-order guard pending CI.

Blockzilla #20 46120596545 failed old mocked DLMM source fee envelope missing function_type after 38+16 tests passed. Corrected strict decoder/mock, locked independent SDK build resolution and rejected-attempt binding; fresh CI pending. No new signed size evidence.

Blockzilla #21 46122097907 24/24 signed/independent complete models, 108/108 leg matches (8 PumpSwap preselected), 47/48 grid complete, no positive net. Pair 6/8 source-time native samples; new clock/event comparison and diverse 4/5-hop capture, pre-sign comparable ranking pending CI.

Blockzilla #22 46123078593 32/32 signed/independent,144/144 leg matches including12 PumpSwap preselected,62/64 grid complete; pair8/8, no positive net. Primary #304 46123078610 121/140,66/75 starts,117/135 pools. Fresh redundant-cliff capture deferral, static Orca 64-crossing budget and new archive window pending CI.

Blockzilla #23 46137863094 4 fresh pools,24/28 signed and24 independent,99/100 deterministic plus8/8 scenario matches,20/24 execution-clock terminal matches; pair8/8. Strict creator-free WSOL flat-fee model, Orca execution-time per-leg recheck and independently resolved rejected packets pending CI.

Blockzilla #24 46140142941 64/64 complete grids,28/32 signed,28/28 independent execution-clock terminal matches,4 rejected 73-key packets independently audited. 12/12 PumpSwap preselected matches. New source-bound unsigned footprint prioritization and all-venue execution-clock leg comparison pending CI.

Blockzilla #25 46141630351 source footprints63/73/69/66; selected63/66 exact signed counts,28/32 accepted; final independent multihop audit pending at inspection. Pair8/8. Separate lighter graph traversal and expanded bounded source candidates pending CI.

Blockzilla #26 46142553467 30/30 signed/independently rechecked, 55/64 size models, 28/30 source/execution terminal matches, no account-lock rejections. Primary #308 46142553457 125/140 signed, 66/75 starts, 117/135 pools. Actual source artifact 15262507864 confirms BZ6-05 directionally empty (not globally empty) dynamic current array; bounded native pricing correction with source-derived regression and independent comparison wiring pending exact new HEAD CI. No full M5 acceptance.

Candidate pricing-aware selection: retain and independently reprice all bounded six-hop captures using the same SDK lock, prefer account footprint class before control/grid coverage; retain two selected six-hop fixtures and independently verify exact attempt/signature uniqueness and accepted receipt metadata. Current-head empirical acceptance pending; no M5 checkbox promotion.

Primary #308 source/gap artifacts 15263237974/15263876743 show two customizable permissionless DLMM slot-activation failures, one DLMM missing bitmap extension failure and four DAMM v2 slippage failures. Candidate extends slot alignment, contextual optional bitmap identity capture/builder wiring, and bounded DAMM prefix retries; pending fresh signed verification. No acceptance promotion.

Blockzilla #27 46148632967 32/32 signed/independently audited, 64/64 selected grid, 12 candidate plans, 144/144 execution-clock leg matches and 32/32 terminal, no positive modeled or observed net. Artifact 15265285952 local Ed25519 verified 64 packets and all 32 receipt hashes; independent audit artifact 15264893706. Primary #309 46148632910 repeats 125/140 signed, 66/75 starts, 117/135 pools. All six d9c1f6b1 workflows green. Next staged batch activation/bitmap/slippage remains unverified; add focused regression invocations.

Candidate sparse DLMM bitmap-aware pricing, bounded fragile-start source discovery and independent primary shard packet/CPI/SPL/rollback audit with cross-shard signature uniqueness. e3208cea core/clock green, empirical runs pending. Historical source fixture 15263237974 source-170.json confirms actual gap; no current candidate acceptance.

Blockzilla #28 46152355685 verified 32/32, 64/64 grid, 144/144 execution-clock legs, 32/32 execution terminal, 26/32 source terminal. Local replay of signed artifact 15266234091 verifies 64 Ed25519 signatures and 144 endpoint CPI debits/credits; sparse bitmap integer replay matches 32 DLMM leg outputs but no sample crossed array gap. Candidate contextual Clock and full-boundary CPI verification remain pending fresh CI.

Primary #310 46152355722 source-preparation succeeded; artifact 15267262270 contains 140 selected fixtures, 181 attempts, 36 source failures (32 missing tick-array accounts and four CLMM extension preflight), 89 graph starts, 75 captured starts, 202 newly verified pool identities. Twelve of 14 uncaptured starts have Orca missing-array blockers, two CLMM. Upstream Orca programs/whirlpool/src/util/sparse_swap.rs and instructions/swap.rs support canonical uninitialized tick-array PDAs with empty system account semantics. Candidate adds opt-in primary capture of null canonical arrays, verifies present accounts, rejects shifted/edge layouts, requires actual isolated null readback and independently checks signed leg accounts; no fabricated account or native sparse quote promotion. Fresh signed acceptance pending. No push while primary shards run.

2026-11-28 primary #310 completed: 125/140 signed+rollback, 66/75 verified starts, 117/135 pools, all six e3208cea workflows successful. DLMM 6042->6036 on two routes; all three DLMM failures now 6036, DAMM6002 unchanged despite bounded retries. Source artifact 15267262270 shows four CLMM extension capture failures affecting two starts, pools HZ7SArP5PDJ2EyEqkc53sdXnRACoQCRY8jk3phnPvp7d and 697oAPKpfeDCRSJLGwr1zfMtfBukfmjX1UENCANWPwVv. Implement official Raydium TickArrayBitmapExtension bit mapping (negative groups ascending bit order), authenticated directional fallback, same-context recheck, existing swap_v2 builder extension wiring, footprint and native quote coverage. Absent or changed extension fails closed; no empirical extension acceptance yet. Sparse Orca capture remains explicitly blocked from native quotes. No M5 promotion.

Primary #310 exact e3208cea all six green; final gate 141012524589, 125/140, 66/75 mints, 117/135 pools; four DAMM 6002 unchanged, three DLMM 6036 (two formerly 6042). Local artifact 15267262270 independently checked 38 CLMM source legs and 188 selected default bitmap entries, no contradictions; 13,765 external indices arithmetic mapping compared against official Rust offset logic. Extension actual bytes and signed parity still unverified. The new global primary gate downloads the original source-phase inventory separately and matches every shard assignment and accepted fixture hash, mint and pool sequence; sparse Orca explicitly enabled only in primary workflow. New core CLMM bitmap arithmetic tests wired. Full local solders-dependent suite unavailable; cumulative implementation below 1000 lines per milestone, no milestone completion claim.

2026-11-28 #29 exact 1417a00e: 32/32 independent signed, 64/64 selected grid, 12 candidate plans, 32/32 source and execution terminal, 144/144 execution-clock legs, pair 8/8 native and 4/4 terminal. Local replay artifacts 15268466621 and 15267934361 verified 32 receipt hashes, 64 Ed25519 signatures and 144 audited CPI boundaries. Source artifact 15268097489 all 12 context Clock records are exactly one slot ahead of the context; all used later fallback (15–27 slots). Do not attribute parity to exact contextual capture. Candidate selects retained one-slot-ahead timestamp explicitly as nonexact research model; independent recomputation preserves strict exact-slot status. Static Whirlpool current initialized tick equality uses zero-input liquidity crossing, rejects depleted liquidity; sparse native quotes may use only captured contiguous prefix and never cross missing arrays. Primary opt-in context clock, pre-sign amount-bound economics and independent replay for accepted input, costs unknown outside WSOL unless independently modeled from signed fee. No new acceptance claim, source preparation #311 running; candidate unpushed. Native fee, sparse crossing, primary economics and full dependency CI remain unverified.

Primary #311 exact 1417a00e source job 141014976021 successful: 89/89 source-captured graph starts (previous 75/89), 143 attempts, 140 selected, three captured deferred, zero capture failures. Artifact 15268533546 local recheck all 140 source hashes, slots 474996232–475001171, 420 legs (DAMM101, Orca91, v4 62, DLMM53, Pump38, CPMM38, CLMM37), 27 sparse Orca legs in 25 routes, 10 absent current arrays, three CLMM extended legs (3H-02/62/91) in two genuine pools. Candidate bounded static absent-current-array quote reuses existing single-tick arithmetic and independently revalidated null PDA; strict within-array price bound, no fabricated arrays, no adaptive empty-array support. First-leg DAMM dust sizes and DLMM funded active-bin controls derive from original price/reserves; source-specific candidates replace blind retries when present; matching order liquidity remains blocked. Independent accepted-size plan recomputation, no weakened signed floor. Shards still running; no push, no M5 promotion. Full regression pending.

Candidate primary economics now runs the pinned existing DAMM Rust reference built in an uncredentialed parallel job; exact binary checksum checked in each shard, same reference reused for model replay (not an independently built SDK). Export independently checked terminal/fee-model data and aggregate comparable groups only by equal starting mint and exact input. Missing cost never becomes zero, no cross-denomination rank or profit certification. Global summary uses exact accepted route coverage and source fixture bindings; fresh CI pending. #311 source evidence complete but signed shards remain running.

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

## 2026-12-01 — #331 exact Clock replay accepted; native dust and selection follow-up

At e1d51778 staging eight push workflows completed: seven success, one failure. Core 46746574771 passed 539 tests. #331 replay 46746574925 independently accepted both controls with source-clock delta zero seconds: EC-00032 slot475987578 input568750000 terminal572504514 estimated net2353529, EC-00094 slot475990025 input880573583 terminal949623621 estimated net67413987. Independent artifact 15539948041, signed replay artifacts 15539498361/15542186557. Local raw Ed25519 and SHA256 verified nine distinct packets (four original, four replay, one original account-lock rejection). Original rejected EC-00034 unsigned footprint reproduced 68 resolved keys; 29 eligible six-hop footprints, 21 <=64; new EC-00029 estimated59 keys, selected 4/5/6 IDs EC-00037/98/29 cover all seven venues, not yet signed for new selection. #329 DLMM capacity artifact 15540137627: 39 new complete samples, 29 routes, two previously unpriced routes, 2/3 signed+rollback and native parity, zero positive estimated net; five-hop EC-00108 permissioned activation preparation blocked. #329 PumpSwap experiment 15540399368 2/3 accepted, two route parity, short-buy protocol ATA absent. Neither archival replay proves new opportunities or live profit.

#327 rehearsal 46746574930 failed all three jobs at selection equality assertion before signing. Fix preserves the historical selection for exactly the pinned #327 inventory/report digest pair while fresh and #331 source retain footprint-aware selection; no acceptance weakened. Added explicit capacity policy binding to coverage audit. Previous unpushed commits 5bdb1fa3 and ee890bf0 integrated in this staging batch: versioned V2 integer native dust targeting via existing CPMM inverse model and measured native Orca/CLMM/AMM v4 leg probes, measured prefix mapping and complete native-chain validation. Up to three complete contextual read recaptures on fresh Clock divergence; never mix snapshots or loosen the existing zero/one-slot gate. Original #331 artifact has 290 dust-blocked samples in 43 routes (148 CPMM,116 Orca,18 AMM v4,8 CLMM); new pinned #331 native dust workflow reuses existing archive pricing, signing and independent audit, preserves old common sample equality and isolates new sample evidence. New #331 footprint-aware control replay uses original source/report/audit digests and retains accepted/rejected/preparation evidence. New exact-SHA CI not established yet. No native fee/curve formula changes, full local checkout unavailable; three x1000 production requirement incomplete. PR remains f9ca1a6a pending validation. No broadcast.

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

