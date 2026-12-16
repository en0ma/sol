import unittest
from copy import deepcopy
from arb.m5_economic_campaign import candidate_routes, rank_positive, GRID, BASE, SAFE, WSOL


def route(mint, hops, label):
    mints = [mint] + [label+str(i) for i in range(hops-1)] + [mint]
    return {"start_mint":mint,"hops":hops,"legs":[
        dict(venue="orca",pool=label+"p"+str(i),input=mints[i],output=mints[i+1])
        for i in range(hops)],**SAFE}


def row(rid, mint, net, *, amount=BASE):
    samples=[]
    for a in GRID:
        n=net if a==amount else -1
        cost=2
        samples.append(dict(amount=a,status="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",output=a+n+cost,
            gross=n+cost,estimated_message_fee=cost,estimated_net=n,net_profit_verified=False,**SAFE))
    return dict(id=rid,start_mint=mint,source_slot=42,manifest_sha256="x"*64,net_profit_verified=False,
        size_plan=dict(status="PRIMARY_CONTEXTUAL_SIZE_RESEARCH_ONLY",start_mint=mint,source_slot=42,
            manifest_sha256="x"*64,requested_input=BASE,grid=list(GRID),samples=samples,
            initial_signed_input=amount if net>0 else BASE,positive_estimated_net_samples=int(net>0),
            pricing_clock={"source_slot":42},signed_results_used=False,priority_cost_included=False,
            account_funding_included=False,net_profit_verified=False,**SAFE),**SAFE)


class EconomicCampaignTests(unittest.TestCase):

    def test_explicit_dlmm_bin_policy_scopes_offline_and_resets(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import offline
        from arb.meteora_dlmm_bin_quote import active_dlmm_bin_policy,SDK_ZERO_OUTPUT_STEP_POLICY,sdk_zero_output_step_scope
        with patch("arb.m5_economic_campaign._offline",side_effect=lambda *a,**kw:active_dlmm_bin_policy()):
            self.assertEqual(offline("unused","unused",dlmm_bin_policy=SDK_ZERO_OUTPUT_STEP_POLICY),SDK_ZERO_OUTPUT_STEP_POLICY)
            self.assertIsNone(active_dlmm_bin_policy())
            with sdk_zero_output_step_scope():
                self.assertIsNone(offline("unused","unused"))
                self.assertEqual(active_dlmm_bin_policy(),SDK_ZERO_OUTPUT_STEP_POLICY)
            with self.assertRaises(ValueError):
                offline("unused","unused",historical_baseline=True,dlmm_bin_policy=SDK_ZERO_OUTPUT_STEP_POLICY)
            with self.assertRaises(ValueError):
                offline("unused","unused",dlmm_bin_policy="unknown")

    def test_dlmm_audit_policy_comes_from_persisted_report(self):
        import tempfile,json
        from pathlib import Path
        from unittest.mock import patch
        from arb.m5_economic_campaign import audit_economic_campaign
        from arb.meteora_dlmm_bin_quote import active_dlmm_bin_policy,SDK_ZERO_OUTPUT_STEP_POLICY
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"economic-offline-report.json"
            p.write_text(json.dumps({"dlmm_bin_policy":SDK_ZERO_OUTPUT_STEP_POLICY}))
            with patch("arb.m5_economic_campaign._audit_economic_campaign",side_effect=lambda *a,**kw:active_dlmm_bin_policy()):
                self.assertEqual(audit_economic_campaign(temp,primary_rows=[]),SDK_ZERO_OUTPUT_STEP_POLICY)
                self.assertIsNone(active_dlmm_bin_policy())
                p.write_text(json.dumps({"dlmm_bin_policy":"unrecognized"}))
                with self.assertRaises(ValueError):
                    audit_economic_campaign(temp,primary_rows=[])


    def test_dlmm_capacity_policy_cannot_be_enabled_on_historical_campaign(self):
        from arb.m5_economic_campaign import offline
        with self.assertRaises(ValueError):
            offline("http://127.0.0.1:8899","unused",historical_baseline=True,capacity_refinement=True)

    def test_fresh_flat_model_only_widens_a_source_bound_pump_blocker(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import (
            campaign_contextual_economic_model,FRESH_PUMP_FLAT_NATIVE_POLICY)
        bind={"source_slot":42,"manifest_sha256":"a"*64,"start_mint":"A","input_base_units":10,
              "pricing_clock":{"clock":{"slot":42}},"net_profit_verified":False,**SAFE}
        original={**bind,"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE","blocked_venue":"pumpswap"}
        alternate={**bind,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
            "native_chain":{"quoted_legs":[{"experimental_non_wsol_flat_model":{"pool":"p"}}]},
            "ordinary_economic_ranking_allowed":False,"experimental_non_wsol_flat_pumpswap":True}
        with patch("arb.m5_source_indicative_route_chain.contextual_economic_model",side_effect=[original,alternate]) as q:
            model=campaign_contextual_economic_model({},amount_in=10,native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY)
            self.assertEqual(q.call_count,2)
            self.assertEqual(model["campaign_native_pricing_policy"],FRESH_PUMP_FLAT_NATIVE_POLICY)
            self.assertFalse(model["protocol_exact_verified"])
        with patch("arb.m5_source_indicative_route_chain.contextual_economic_model",return_value=original) as q:
            self.assertEqual(campaign_contextual_economic_model({},amount_in=10),original)
            q.assert_called_once()
        with patch("arb.m5_source_indicative_route_chain.contextual_economic_model",return_value={**original,"blocked_venue":"orca"}) as q:
            campaign_contextual_economic_model({},amount_in=10,native_pricing_policy=FRESH_PUMP_FLAT_NATIVE_POLICY)
            q.assert_called_once()

    def test_experimental_pumpswap_control_selection_covers_directions_without_net_ranking(self):
        from arb.m5_economic_campaign import select_experimental_pump_flat_controls
        def candidate(rid,hops,side,net,amount=10):
            return {"id":rid,"amount":amount,"hops":hops,"complete":True,"estimated_net":net,
                "experimental_legs":[{"pool":rid,"scenario":side}],
                "ordinary_economic_ranking_allowed":False,"net_profit_verified":False,**SAFE}
        sell="SELL_QUOTE_OUTPUT_COMPONENT_CEIL"
        buy="BUY_NET_QUOTE_PLUS_COMPONENT_CEIL_MINUS_ONE"
        rows=[candidate("A",6,sell,-100),candidate("B",4,sell,1000),
              candidate("C",5,buy,None),candidate("D",2,sell,-200),candidate("E",3,buy,-1)]
        chosen=select_experimental_pump_flat_controls(rows)
        self.assertEqual([r["id"] for r in chosen],["A","C","D","E"])
        self.assertEqual(chosen,select_experimental_pump_flat_controls(rows[::-1]))
        self.assertEqual(len({r["id"] for r in chosen}),4)
        self.assertTrue(all(not r["ordinary_economic_ranking_allowed"] for r in chosen))
        with self.assertRaises(ValueError):
            select_experimental_pump_flat_controls(rows+[rows[0]])

    def test_bounded_concurrent_capture_preserves_order_and_worker_cache(self):
        from arb.m5_economic_campaign import ordered_capture_batches
        from threading import Lock
        import time
        active=0;peak=0;lock=Lock();cache_ids={}
        def work(i,cache):
            nonlocal active,peak
            with lock:
                active+=1;peak=max(peak,active)
                cache_ids[i]=id(cache)
            time.sleep(0.005 if i%2 else 0.02)
            cache[i]=i
            with lock:active-=1
            return i
        self.assertEqual(list(ordered_capture_batches(5,workers=2,deadline=1,work=work,now=lambda:0)),[[0,1],[2,3],[4]])
        self.assertEqual(peak,2)
        self.assertLessEqual(len(set(cache_ids.values())),2)
        self.assertEqual(list(ordered_capture_batches(5,workers=2,deadline=1,work=work,now=lambda:1)),[])
        with self.assertRaises(ValueError):list(ordered_capture_batches(5,workers=5,deadline=1,work=work))

    def test_rolling_capture_reuses_idle_worker_before_slow_first_route(self):
        from arb.m5_economic_campaign import ordered_capture_batches
        from threading import Event
        started_third=Event()
        def work(i,cache):
            if i==0:
                if not started_third.wait(2):
                    raise RuntimeError("idle capture worker was stranded")
            elif i==2:
                started_third.set()
            return i
        batches=list(ordered_capture_batches(7,workers=2,deadline=1,work=work,now=lambda:0))
        self.assertEqual(batches,[[0,1],[2,3],[4,5],[6]])

    def test_rolling_capture_drains_submitted_work_after_deadline(self):
        from arb.m5_economic_campaign import ordered_capture_batches
        from threading import Event
        expired=Event()
        def work(i,cache):
            expired.set()
            return i
        batches=list(ordered_capture_batches(10,workers=2,deadline=1,work=work,
                    now=lambda:int(expired.is_set())))
        attempted=[i for batch in batches for i in batch]
        self.assertIn(len(attempted),(1,2))
        self.assertEqual(attempted,list(range(len(attempted))))

    def test_capture_checkpoint_cannot_be_accepted_until_finalized(self):
        import tempfile,json
        from pathlib import Path
        from arb.m5_economic_campaign import capture_inventory_checkpoint,validate_source_inventory
        report={"status":"ECONOMIC_SOURCE_RESEARCH_ONLY","candidate_count":2,
            "excluded_from_primary_inventory":True,"routes":[],**SAFE}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            capture_inventory_checkpoint(root,report,completed=False,elapsed=1)
            raw=json.loads((root/"economic-source-inventory.json").read_text())
            with self.assertRaises(ValueError):validate_source_inventory(raw)
            capture_inventory_checkpoint(root,report,completed=True,elapsed=2)
            self.assertEqual(validate_source_inventory(json.loads((root/"economic-source-inventory.json").read_text())),[])
            self.assertEqual(list(root.glob(".*")),[])

    def test_capture_journal_binds_attempts_and_fixture_partition(self):
        import tempfile,json,hashlib
        from pathlib import Path
        from arb.m5_economic_campaign import verify_capture_journal
        rows=[{"id":"EC-00000","status":"SOURCE_CAPTURED","fixture":"economic-source-00000.json"},
              {"id":"EC-00001","status":"SOURCE_CAPTURE_BLOCKED","fixture":"economic-source-00001.json"}]
        raw=b"".join((json.dumps(r,sort_keys=True,separators=(",",":"))+"\n").encode() for r in rows)
        source={"capture_schedule":"BOUNDED_ORDERED_BATCHES_WORKER_LOCAL_PREFLIGHT",
            "capture_workers":2,"source_capture_checkpoint_interval":16,
            "capture_journal_sha256":hashlib.sha256(raw).hexdigest(),"routes":rows}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"economic-source-attempts.jsonl"
            self.assertIsNone(verify_capture_journal(root,{}))
            p.write_bytes(raw)
            (root/rows[0]["fixture"]).write_text("{}")
            self.assertEqual(verify_capture_journal(root,source)["attempts"],2)
            p.write_bytes(raw[:-1])
            with self.assertRaises(ValueError):verify_capture_journal(root,source)
            p.write_bytes(raw)
            with self.assertRaises(ValueError):verify_capture_journal(root,{**source,"routes":rows[::-1]})
            (root/rows[1]["fixture"]).write_text("{}")
            with self.assertRaises(ValueError):verify_capture_journal(root,source)

    def test_length_interleave_and_primary_exclusion(self):
        old=route("A",3,"old")
        primary=[dict(mints=["A"]+[l["output"] for l in old["legs"]],
            venues=[l["venue"] for l in old["legs"]],pools=[l["pool"] for l in old["legs"]])]
        def search(pools,**kw):
            self.assertIsNone(kw["maximum_pools"])
            self.assertTrue(kw["per_anchor"])
            self.assertEqual(kw["anchor_order"],[WSOL,"A"])
            h=kw["max_hops"]
            for m in ("A",WSOL):
                yield m,([old] if h==3 and m=="A" else [])+[route(m,h,str(h)+m)],{"stop_reason":None}
        selected,stats=candidate_routes([{}]*2200,primary,search=search,anchors=["A",WSOL],deadline=1,now=lambda:0)
        self.assertEqual([r["hops"] for r in selected],[2,3,4,5,6]*2)
        self.assertEqual([r["start_mint"] for r in selected],[WSOL]*5+["A"]*5)
        self.assertNotIn(old,selected)
        self.assertEqual(stats["per_length"]["2"]["routes"],2)
        self.assertEqual({r["legs"][0]["input"] for r in selected if r["hops"]==2},{"A",WSOL})
        self.assertEqual(stats["primary_routes_excluded"],1)

    def test_wsol_sample_all_precedes_other_starts_with_length_interleave(self):
        def search(pools,**kw):
            h=kw["max_hops"]
            for m in (WSOL,"A","B"):
                yield m,[route(m,h,str(h)+m+str(i)) for i in range(4)],{"stop_reason":None}
        selected,stats=candidate_routes([],[],search=search,anchors=["A","B",WSOL],
            deadline=1,now=lambda:0)
        self.assertEqual(len(selected),60)
        self.assertEqual([r["hops"] for r in selected[:20]],[2,3,4,5,6]*4)
        self.assertTrue(all(r["start_mint"]==WSOL for r in selected[:20]))
        self.assertEqual([r["start_mint"] for r in selected[20:30]],["A"]*5+["B"]*5)
        self.assertIsNone(stats["candidate_pool_count_limit"])
        self.assertEqual(stats["per_anchor_cycle_sample"],4)

    def test_unequal_wsol_counts_still_complete_global_first_phase(self):
        def search(pools,**kw):
            h=kw["max_hops"]
            for m in ("A",WSOL):
                count=4 if m==WSOL and h in (4,6) else 1
                yield m,[route(m,h,str(h)+m+str(i)) for i in range(count)],{"stop_reason":None}
        selected,stats=candidate_routes([],[],search=search,anchors=["A",WSOL],
            deadline=1,now=lambda:0)
        self.assertEqual([r["hops"] for r in selected[:11]],[2,3,4,5,6,4,6,4,6,4,6])
        self.assertEqual([r["start_mint"] for r in selected], [WSOL]*11+["A"]*5)
        self.assertEqual([r["hops"] for r in selected[11:]],[2,3,4,5,6])
        self.assertEqual(stats["per_length"]["4"]["routes"],5)

    def test_diverse_capture_keeps_all_routes_and_balances_first_venue(self):
        from arb.m5_economic_campaign import diverse_capture_order
        routes=[route(m,2,m+str(i)) for m in ("A","B","C",WSOL) for i in range(2)]
        for r in routes:
            if r["start_mint"]=="C":
                r["legs"][0]["venue"]="raydium_clmm"
            elif r["start_mint"]=="B":
                r["legs"][0]["venue"]="meteora_dlmm"
        ordered=diverse_capture_order(routes,[])
        self.assertEqual(len(ordered),len(routes))
        self.assertEqual({str(r) for r in ordered},{str(r) for r in routes})
        self.assertEqual(ordered,diverse_capture_order(list(reversed(routes)),[]))
        self.assertEqual([r["start_mint"] for r in ordered[:2]],[WSOL,WSOL])
        self.assertEqual(len({r["start_mint"] for r in ordered[2:5]}),3)
        self.assertEqual(len({r["start_mint"] for r in ordered[5:]}),3)
        self.assertNotEqual(ordered[2]["legs"][0]["venue"],ordered[0]["legs"][0]["venue"])

    def test_economic_clock_selection_never_rewinds_and_requires_replay_evidence(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import economic_clock_selection,verify_economic_clock_selection
        target={"clock":{"slot":100,"unix_timestamp":42},"source_slot":99,**SAFE}
        with patch("arb.dlmm_offline_clock.contextual_replay_target",return_value=target),patch(
                "arb.dlmm_offline_clock.audit_contextual_replay_clock",
                return_value={"source_pricing_clock":target}) as audit:
            f={}
            forward=economic_clock_selection(f,{"slot":99,"unix_timestamp":100})
            self.assertTrue(forward["use_contextual_replay"])
            self.assertEqual(verify_economic_clock_selection(f,{"clock_selection":forward},{}),forward)
            audit.assert_called_once()
            ahead=economic_clock_selection(f,{"slot":101,"unix_timestamp":1})
            self.assertFalse(ahead["use_contextual_replay"])
            self.assertEqual(verify_economic_clock_selection(f,{"clock_selection":ahead},{}),ahead)
            with self.assertRaisesRegex(ValueError,"unexpected contextual"):
                verify_economic_clock_selection(f,{"clock_selection":ahead},{"contextual_clock_replay":{}})
            with self.assertRaisesRegex(ValueError,"selection differs"):
                verify_economic_clock_selection(f,{"clock_selection":{**ahead,"use_contextual_replay":True}},{})
    
    def test_deadline_and_empty_anchors(self):
        calls=[]
        def search(*a,**k):
            calls.append(k); yield "A",[route("A",k["max_hops"],str(k["max_hops"]))],{"stop_reason":"CYCLE_LIMIT"}
        self.assertEqual(candidate_routes([],[],search=search,anchors=[],deadline=1,now=lambda:0)[0],[])
        self.assertEqual(candidate_routes([],[],search=search,anchors=["A"],deadline=0,now=lambda:0)[0],[])
        self.assertEqual(calls,[])

    def test_rank_only_positive_and_within_mint(self):
        rows=[row("a","A",1),row("b","A",10,amount=300000),row("c","B",1000000),row("d","B",0)]
        ranked=rank_positive(rows)
        self.assertEqual([r["id"] for r in ranked],["b","c","a"])
        self.assertEqual(ranked[0]["amount"],300000)

    def test_fixture_decode_scope_rechecks_manifest_and_isolates_mutation(self):
        from unittest.mock import patch
        from arb.fixture_quote_execution_pipeline import fixture_decode_scope,extract_pool_states
        f={"route_mints":["A","B","A"],"state_account_manifest_sha256":"x"*64}
        other=deepcopy(f)
        rows=[{"decoded_pool_state":{"reserve":10}}]
        with patch("arb.fixture_quote_execution_pipeline.verify") as verify,patch(
                "arb.fixture_quote_execution_pipeline._decode_verified_pool_states",return_value=rows) as decode:
            with fixture_decode_scope(f):
                first=extract_pool_states(f)
                first[0]["decoded_pool_state"]["reserve"]=99
                self.assertEqual(extract_pool_states(f),rows)
                self.assertEqual(decode.call_count,1)
                self.assertEqual(verify.call_count,2)
                extract_pool_states(other)
                self.assertEqual(decode.call_count,2)
                f["route_mints"][1]="C"
                with self.assertRaises(ValueError):extract_pool_states(f)
                f["route_mints"][1]="B"
                verify.side_effect=ValueError("bad manifest")
                with self.assertRaises(ValueError):extract_pool_states(f)
                verify.side_effect=None
            extract_pool_states(f)
            self.assertEqual(decode.call_count,3)

    def test_signed_economic_reconciliation_binds_selected_positive_model(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import reconcile_economic_signed_model
        plan=row("a","A",10)["size_plan"]
        sample=next(s for s in plan["samples"] if s["amount"]==BASE)
        fixture={"state_accounts_observed_slot":42,"state_account_manifest_sha256":"x"*64,**SAFE}
        core={"planned_inputs":[BASE,30],"positive_post_balances":[0,0,BASE-1],**SAFE}
        candidate={"start_mint":"A","amount":BASE,"modeled_net":10,**SAFE}
        model={"status":sample["status"],"output_base_units":sample["output"],"gross_delta":sample["gross"],
            "estimated_message_fee_base_units":sample["estimated_message_fee"],
            "estimated_net_delta":sample["estimated_net"],"pricing_clock":plan["pricing_clock"],
            "manifest_sha256":plan["manifest_sha256"],"source_slot":42,"start_mint":"A"}
        with patch("arb.m5_source_indicative_route_chain.contextual_economic_model",return_value=model) as quote,patch(
                "arb.m5_source_indicative_route_chain.compare_signed_time_models",return_value={"status":"time model"}):
            result=reconcile_economic_signed_model(fixture,SAFE,core,candidate,plan)
            self.assertEqual(result["signed_gross"],-1)
            self.assertEqual(result["signed_gross_less_original_fee_scenario"],-3)
            self.assertFalse(result["net_profit_verified"])
            with self.assertRaises(ValueError):
                reconcile_economic_signed_model(fixture,SAFE,core,{**candidate,"modeled_net":11},plan)
            quote.return_value={**model,"output_base_units":999}
            with self.assertRaises(ValueError):
                reconcile_economic_signed_model(fixture,SAFE,core,candidate,plan)

    def test_native_boundary_refinement_without_positive_gross(self):
        from arb.m5_economic_campaign import refinement_amounts
        complete=lambda amount:{"amount":amount,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY","gross":-1}
        blocked=lambda amount:{"amount":amount,"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE",
            "gross":None,"reason":"NATIVE_ROUTE_MODEL_BLOCKED"}
        samples=[blocked(100),complete(1000),complete(10000),blocked(100000)]
        extras=refinement_amounts(samples,upper=50000)
        self.assertEqual(len(extras),8)
        self.assertIn(316,extras)
        self.assertIn(22360,extras)
        self.assertTrue(all(100<a<1000 or 10000<a<50000 for a in extras))
        self.assertEqual(refinement_amounts([complete(100),complete(1000)],upper=1000),[])
        self.assertEqual(refinement_amounts([complete(100),{**blocked(1000),
            "reason":"CONTEXTUAL_CLOCK_MODEL_UNAVAILABLE"}],upper=1000),[])
        self.assertEqual(refinement_amounts(samples,upper=100),[])

    def test_positive_peak_refinement_selects_only_unsampled_neighbor_sizes(self):
        from arb.m5_economic_campaign import positive_peak_proposal
        def sample(a,n):
            return {"amount":a,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                    "estimated_net":n}
        s=[sample(100,1),sample(200,20),sample(300,-1)]
        q=positive_peak_proposal(s,300)
        self.assertEqual(q["best_observed_amount"],200)
        self.assertEqual(q["additional_amounts"],[125,150,175,225,250,275])
        self.assertIsNone(positive_peak_proposal(s,150))
        self.assertIsNone(positive_peak_proposal([sample(1,-1)],10))
        next_s=sorted(s+[sample(a,30 if a==225 else 0) for a in q["additional_amounts"]],
            key=lambda s:s["amount"])
        q2=positive_peak_proposal(next_s,300)
        self.assertEqual(q2["best_observed_amount"],225)
        self.assertTrue(set(q2["additional_amounts"]).isdisjoint(x["amount"] for x in next_s))
        self.assertTrue(all(200<a<250 for a in q2["additional_amounts"]))
        self.assertFalse(q2["interpolated_prices_used"])

    def test_all_blocked_prefix_progress_refines_without_promoting_partial_output(self):
        from arb.m5_economic_campaign import refinement_amounts
        def sample(amount,completed):
            return {"amount":amount,"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE",
                "gross":None,"estimated_net":None,"output":None,
                "reason":"NATIVE_ROUTE_MODEL_BLOCKED",
                "blocked_native_prefix":{"completed_legs":completed,
                    "blocked_leg_input":amount,"full_route_quoted":False,**SAFE}}
        base=[sample(10,0),sample(100,2),sample(1000,1)]
        refined=refinement_amounts(base,upper=1000)
        self.assertIn(31,refined)
        self.assertIn(316,refined)
        self.assertLessEqual(len(refined),8)
        self.assertEqual(refinement_amounts([sample(10,0),sample(100,0)],upper=100),[])
        base[1]["blocked_native_prefix"]["full_route_quoted"]=True
        with self.assertRaisesRegex(ValueError,"invalid economic blocked"):
            refinement_amounts(base,upper=1000)

    def test_refinement_retains_base_samples_and_ranks_only_costed_net(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import (economic_size_plan,refinement_amounts,
            validate_refined_grid,denominated_amounts,SIZE_GRID_POLICY)
        grid={"amounts":list(GRID),"additional_size_bound_base_units":150000}
        orig=row("a","A",-1)["size_plan"]
        for s in orig["samples"]:
            if s["amount"]==BASE:
                s.update(output=BASE+321,gross=321,estimated_message_fee=35879,estimated_net=-35558)
            else:
                s.update(output=s["amount"]-1,gross=-1,estimated_message_fee=35879,estimated_net=-35880)
        extra=refinement_amounts(orig["samples"],upper=150000)
        self.assertTrue(extra)
        self.assertLessEqual(len(extra),8)
        self.assertTrue(all(a<=150000 and a not in GRID for a in extra))
        def price(fixture,*,amount_in,amounts,retain_blocked_prefix=False):
            if amounts==list(GRID):
                return deepcopy(orig)
            p=deepcopy(orig)
            p["grid"]=amounts
            p["samples"]=[deepcopy(next(s for s in orig["samples"] if s["amount"]==BASE))
                if a==BASE else dict(amount=a,status="PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                    output=a+7,gross=7,estimated_message_fee=None,estimated_net=None,
                    net_profit_verified=False,**SAFE) for a in amounts]
            return p
        with patch("arb.m5_source_indicative_route_chain.primary_economic_size_plan",side_effect=price):
            plan,meta=economic_size_plan({},grid)
        self.assertEqual([s for s in plan["samples"] if s["amount"] in GRID],orig["samples"])
        self.assertEqual(plan["positive_estimated_net_samples"],0)
        self.assertEqual(plan["initial_signed_input"],BASE)
        r=row("a","A",-1)
        r.update(size_grid=grid,size_plan=plan,size_refinement=meta)
        self.assertEqual(validate_refined_grid(r,list(GRID)),sorted([*GRID,*extra]))
        r["size_refinement"]["additional_amounts"].append(1)
        with self.assertRaises(ValueError):validate_refined_grid(r,list(GRID))
        self.assertEqual(refinement_amounts(orig["samples"],upper=0),[])

    def test_separate_fee_acquisition_does_not_change_signing_rank(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import economic_fee_acquisition_research
        from arb.blockzilla_size_plan import MESSAGE_FEE_SCENARIO
        r=row("a","A",100);plan=r["size_plan"]
        plan["positive_estimated_net_samples"]=0
        plan["initial_signed_input"]=BASE
        plan["pricing_clock"]={"clock":{"unix_timestamp":100}}
        for s in plan["samples"]:
            s.update(estimated_message_fee=None,estimated_net=None)
        fixture={"route_mints":["A",WSOL,"A"],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"x"*64,**SAFE}
        evidence={"modeled_start_mint_fee_units":1,"source_fee_lamports":2*MESSAGE_FEE_SCENARIO,
            "modeled_acquired_lamports":2*MESSAGE_FEE_SCENARIO+1,"pricing_clock":plan["pricing_clock"],
            "source_slot":42,"manifest_sha256":"x"*64,"start_mint":"A",
            "paid_fee_verified":False,"protocol_exact_verified":False,**SAFE}
        with patch("arb.m5_signed_start_mint_economics.source_fee_acquisition_scenario",return_value=evidence):
            scenario=economic_fee_acquisition_research(fixture,plan)
            self.assertGreater(scenario["positive_scenario_samples"],0)
            self.assertFalse(scenario["eligible_for_signing"])
            r["fee_acquisition_research"]=scenario
            self.assertEqual(rank_positive([r]),[])
        with patch("arb.m5_signed_start_mint_economics.source_fee_acquisition_scenario",return_value=None):
            self.assertEqual(economic_fee_acquisition_research(fixture,plan)["status"],
                "FEE_ACQUISITION_NATIVE_MODEL_UNAVAILABLE")

    def test_unknown_cost_never_positive(self):
        r=row("a","A",100)
        p=r["size_plan"]
        for s in p["samples"]:
            s.update(estimated_message_fee=None,estimated_net=None)
        p.update(positive_estimated_net_samples=0,initial_signed_input=BASE)
        self.assertEqual(rank_positive([r]),[])

    def test_tampering_rejected(self):
        original=row("a","A",10)
        for key,value in (("source_slot",43),("initial_signed_input",30000),
                          ("signed_results_used",True),("pricing_clock",None)):
            r=deepcopy(original);r["size_plan"][key]=value
            with self.assertRaises(ValueError):rank_positive([r])
        r=deepcopy(original);r["size_plan"]["samples"][0]["estimated_net"]=1
        with self.assertRaises(ValueError):rank_positive([r])
        with self.assertRaises(ValueError):rank_positive([original,original])

    def test_incomplete_source_inventory_rejected(self):
        from arb.m5_economic_campaign import validate_source_inventory
        r=dict(id="EC-00000",fixture="economic-source-00000.json",status="SOURCE_CAPTURED",
            source_slot=42,fixture_sha256="a"*64,manifest_sha256="b"*64,**SAFE)
        source=dict(status="ECONOMIC_SOURCE_RESEARCH_ONLY",candidate_count=2,routes=[r],
            source_captured=1,unattempted_candidates=1,stop_reason="TIME_BUDGET_REACHED",
            excluded_from_primary_inventory=True,**SAFE)
        self.assertEqual(validate_source_inventory(source),[r])
        for key,value in (("source_captured",0),("unattempted_candidates",0),
                          ("stop_reason",None),("excluded_from_primary_inventory",False)):
            with self.assertRaises(ValueError):validate_source_inventory({**source,key:value})
        with self.assertRaises(ValueError):validate_source_inventory({**source,"routes":[{**r,"id":"EC-00001"}]})

    def test_candidate_manifest_covers_unattempted_and_primary_exclusion(self):
        from arb.m5_economic_campaign import candidate_manifest,validate_candidate_manifest
        rows=[route("A",2,"a"),route("B",6,"b")]
        manifest,checksum=candidate_manifest(rows)
        original=route("C",3,"old")
        primary=[dict(mints=["C"]+[l["output"] for l in original["legs"]],
                      venues=[l["venue"] for l in original["legs"]],
                      pools=[l["pool"] for l in original["legs"]])]
        source=dict(candidate_routes=manifest,candidate_inventory_sha256=checksum,
                    candidate_count=2,routes=[{**manifest[0],"status":"SOURCE_CAPTURE_BLOCKED"}],
                    search=dict(primary_routes_excluded=1,per_length={
                        str(h):{"routes":int(h in (2,6))} for h in range(2,7)}))
        self.assertEqual(validate_candidate_manifest(source,primary),manifest)
        for key,value in (("candidate_count",1),("candidate_inventory_sha256","0"*64)):
            with self.assertRaises(ValueError):validate_candidate_manifest({**source,key:value},primary)
        changed=deepcopy(source);changed["routes"][0]["legs"][0]["pool"]="tampered"
        with self.assertRaises(ValueError):validate_candidate_manifest(changed,primary)
        with self.assertRaises(ValueError):candidate_manifest([rows[0],rows[0]])
        overlap=[dict(mints=["A"]+[l["output"] for l in rows[0]["legs"]],
                      venues=[l["venue"] for l in rows[0]["legs"]],
                      pools=[l["pool"] for l in rows[0]["legs"]])]
        with self.assertRaisesRegex(ValueError,"duplicates original"):
            validate_candidate_manifest(source,overlap)

    def test_pricing_coverage_distinguishes_blocked_from_complete(self):
        from arb.m5_economic_campaign import pricing_coverage
        captured=[dict(id="a",hops=2),dict(id="b",hops=4),dict(id="c",hops=6)]
        priced={**row("a","A",1),"hops":2}
        blocked={**row("b","B",0),"hops":4,"size_plan":None}
        report=pricing_coverage(captured,[priced,blocked])
        self.assertEqual((report["pricing_attempted_candidates"],report["priced_candidates"],
            report["unpriced_candidates"],report["unattempted_pricing_candidates"]),(2,1,2,1))
        self.assertEqual(report["pricing_coverage_by_hops"]["2"]["positive"],1)
        with self.assertRaises(ValueError):pricing_coverage(captured,[blocked])

    def test_explicit_graph_anchor_order(self):
        from arb.opportunity_graph import cycles
        pools=[dict(venue="orca",address="p1",mints=["A","B"],verified=True),
               dict(venue="raydium_cpmm",address="p2",mints=["A","B"],verified=True)]
        result=list(cycles(pools,anchors=["A","B"],anchor_order=["B","A"],
                         min_hops=2,max_hops=2,per_anchor=True))
        self.assertEqual([x[0] for x in result],["B","A"])
        self.assertTrue(all(len(x[1])==2 for x in result))
        with self.assertRaises(ValueError):cycles(pools,anchors=["A","B"],anchor_order=["B"],
                         per_anchor=True)

    def test_source_decimal_grid_keeps_controls_and_bounds_additions(self):
        from arb.m5_economic_campaign import denominated_amounts
        sizes=denominated_amounts(9,100_000_000_000)
        self.assertTrue(set(GRID)<=set(sizes))
        self.assertIn(1_000_000_000,sizes)
        self.assertNotIn(10_000_000_000,sizes)
        self.assertLessEqual(len(sizes),16)
        self.assertEqual(denominated_amounts(255,100),list(GRID))
        for decimals,balance in ((True,100),(9,True),(256,100),(9,0)):
            with self.assertRaises(ValueError):denominated_amounts(decimals,balance)

    def test_source_grid_uses_mint_bytes_and_first_vault(self):
        import base64
        from unittest.mock import patch
        from solders.pubkey import Pubkey
        from arb.token_vaults import TOKEN_PROGRAM
        from arb.source_snapshot_manifest import digest
        from arb.m5_economic_campaign import source_size_grid,expected_size_grid
        a,b,vault,pool=[str(Pubkey.new_unique()) for _ in range(4)]
        mint_data=bytearray(82);mint_data[44]=9;mint_data[45]=1
        token=bytearray(165);token[:32]=bytes(Pubkey.from_string(a))
        token[64:72]=(100_000_000_000).to_bytes(8,"little");token[108]=1
        def account(raw):
            return {"owner":TOKEN_PROGRAM,"executable":False,
                    "data":[base64.b64encode(raw).decode(),"base64"]}
        accounts={a:account(mint_data),vault:account(token)};keys=list(accounts)
        fixture={"accounts":accounts,"state_account_addresses":keys,"state_account_count":2,
                 "state_accounts_observed_slot":42,"state_account_manifest_sha256":digest(accounts,keys,42),
                 "route_mints":[a,b,a],**SAFE}
        first={"venue":"orca","address":pool,"mints":[a,b],"decoded_pool_state":{"token_vault_a":vault}}
        with patch("arb.fixture_quote_execution_pipeline.extract_pool_states",return_value=[first]):
            grid=source_size_grid(fixture)
            r={"start_mint":a,"source_slot":42,"manifest_sha256":fixture["state_account_manifest_sha256"],
               "legs":[{"venue":"orca","pool":pool}],"size_grid":grid}
            self.assertEqual(expected_size_grid(r),grid["amounts"])
            self.assertIn(1_000_000_000,grid["amounts"])
            altered={**grid,"mint_decimals":6}
            with self.assertRaises(ValueError):expected_size_grid({**r,"size_grid":altered})
            accounts[vault]["owner"]="not-token"
            fixture["state_account_manifest_sha256"]=digest(accounts,keys,42)
            with self.assertRaises(ValueError):source_size_grid(fixture)

    def test_independent_economic_audit_reopens_captured_inventory(self):
        import hashlib,json,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from arb.m5_economic_campaign import (candidate_manifest,audit_economic_campaign,
            pricing_coverage,denominated_amounts,SIZE_GRID_POLICY)
        manifest,checksum=candidate_manifest([route("A",2,"a")])
        captured={**manifest[0],"status":"SOURCE_CAPTURED","source_slot":42,
                  "fixture_sha256":"1"*64,"manifest_sha256":"x"*64}
        source={"status":"ECONOMIC_SOURCE_RESEARCH_ONLY","excluded_from_primary_inventory":True,
            "candidate_routes":manifest,"candidate_inventory_sha256":checksum,
            "candidate_count":1,"routes":[captured],"unattempted_candidates":0,
            "stop_reason":"CANDIDATES_EXHAUSTED","source_captured":1,
            "search":{"primary_routes_excluded":0,"per_length":{
                str(h):{"routes":int(h==2)} for h in range(2,7)}},**SAFE}
        grid={"policy":SIZE_GRID_POLICY,"start_mint":"A","source_slot":42,
            "manifest_sha256":"x"*64,"first_venue":"orca","first_pool":captured["legs"][0]["pool"],
            "input_vault":"v","input_vault_base_units":50,"mint_decimals":9,
            "additional_size_bound_base_units":0,"amounts":denominated_amounts(9,50),
            "liquidity_bound_verified":False,**SAFE}
        pricing={**captured,"size_grid":grid,"size_plan":row(captured["id"],"A",-1)["size_plan"],
                 "net_profit_verified":False}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            raw=json.dumps(source).encode()
            (root/"economic-source-inventory.json").write_bytes(raw)
            report={"status":"ECONOMIC_CAMPAIGN_OFFLINE_RESEARCH_ONLY",
                "source_inventory_sha256":hashlib.sha256(raw).hexdigest(),
                "candidate_inventory_sha256":checksum,"source_captured":1,
                "primary_exclusion_rechecked":True,"excluded_from_primary_inventory":True,
                "net_profit_verified":False,"pricing_rows":[pricing],"attempts":[],
                "ranked_positive":[],"positive_modeled_candidates":0,"independently_accepted":0,
                "distinct_packet_signatures":0,"packet_signatures":[],
                "positive_estimated_net_accepted":0,"unattempted_positive_candidates":0,
                **pricing_coverage([captured],[pricing]),**SAFE}
            results=root/"independent-results";results.mkdir()
            path=results/"economic-offline-report.json"
            path.write_text(json.dumps(report))
            with patch("arb.m5_economic_campaign._fixture",return_value={
                "route_mints":["A",captured["legs"][0]["output"],"A"]}),patch(
                "arb.m5_economic_campaign.audit_economic_fee_topology",return_value={"status":"NOT_CAPTURED"}),patch(
                "arb.m5_economic_campaign.source_size_grid",return_value=grid),patch(
                "arb.m5_source_indicative_route_chain.primary_economic_size_plan",
                return_value=pricing["size_plan"]):
                audit=audit_economic_campaign(root,primary_rows=[],results_directory=results)
                self.assertEqual(audit["captured_fixtures_rechecked"],1)
                self.assertEqual(audit["size_plans_recomputed"],1)
                self.assertEqual(audit["fee_topology_status_counts"],{"NOT_CAPTURED":1})
                self.assertEqual(audit["independently_accepted"],0)
                self.assertTrue((results/"economic-independent-audit.json").is_file())
                for key,value in (("positive_modeled_candidates",1),("source_inventory_sha256","bad"),
                                  ("priced_candidates",0),("distinct_packet_signatures",1)):
                    path.write_text(json.dumps({**report,key:value}))
                    with self.assertRaises(ValueError):
                        audit_economic_campaign(root,primary_rows=[],results_directory=results)
                path.write_text(json.dumps(report))
                (results/"receipt-EC-99999.json").write_text("{}")
                with self.assertRaisesRegex(ValueError,"receipt inventory"):
                    audit_economic_campaign(root,primary_rows=[],results_directory=results)

    def test_economic_rejected_packet_binding_and_signature_partition(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import audit_economic_rejected_packet,reserve_economic_rejected_signature
        original={"source_slot":42,"manifest_sha256":"x"*64,"start_mint":"A",
            "legs":[{"venue":"orca","pool":"p","input":"A","output":"B"},
                    {"venue":"raydium_cpmm","pool":"q","input":"B","output":"A"}]}
        fixture={"route_mints":["A","B","A"],"route_pool_addresses":["p","q"],
                 "route_venues":["orca","raydium_cpmm"]}
        receipt={"state_accounts_observed_slot":42,"state_account_manifest_sha256":"x"*64,
                 "signed_transaction_signature":"rejected",**SAFE}
        error=ValueError("signed atomic simulation failed: {'InstructionError': [1, {'Custom': 2505}]}")
        with patch("arb.m5_three_hop_atomic_inventory.recorded_positive_failure",return_value=error):
            evidence=audit_economic_rejected_packet(receipt,fixture,original,100)
            self.assertEqual(evidence["failure"]["program_error_code"],2505)
            self.assertEqual(evidence["signature"],"rejected")
            self.assertFalse(evidence["independent_svm_replay"])
            with self.assertRaises(ValueError):audit_economic_rejected_packet(receipt,{**fixture,"route_pool_addresses":["q","p"]},original,100)
            with self.assertRaises(ValueError):audit_economic_rejected_packet({**receipt,"state_accounts_observed_slot":43},fixture,original,100)
        seen=set()
        reserve_economic_rejected_signature(evidence,set(),seen)
        self.assertEqual(seen,{"rejected"})
        with self.assertRaises(ValueError):reserve_economic_rejected_signature(evidence,set(),seen)
        with self.assertRaises(ValueError):reserve_economic_rejected_signature(evidence,{"rejected"},set())
        with patch("arb.m5_three_hop_atomic_inventory.recorded_positive_failure",return_value=None):
            self.assertIsNone(audit_economic_rejected_packet(receipt,fixture,original,100))

    def test_account_lock_rejection_uses_existing_wire_and_source_auditors(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import audit_economic_rejected_packet,reserve_economic_rejected_signature
        original={"source_slot":42,"manifest_sha256":"x"*64,"start_mint":"A","hops":2,
            "legs":[{"venue":"orca","pool":"p","input":"A","output":"B"},
                    {"venue":"raydium_cpmm","pool":"q","input":"B","output":"A"}]}
        fixture={"route_mints":["A","B","A"],"route_pool_addresses":["p","q"],
                 "route_venues":["orca","raydium_cpmm"]}
        receipt={"state_accounts_observed_slot":42,"state_account_manifest_sha256":"x"*64,
            "status":"SIGNED_ACCOUNT_LOCK_LIMIT_REJECTED","runtime_account_lock_rejected":True,
            "positive_error":"TooManyAccountLocks","execution_environment":"ISOLATED_SURFPOOL_OFFLINE",
            "signed_packet_crypto_bound":True,"initial_balances_base_units":[100,0,0],
            "legs":2,"planned_inputs":[100,99],**SAFE}
        with patch("arb.m5_independent_signed_wire_verifier._packet",return_value={
                "signature":"lock","packet_sha256":"a"*64,"packet_length":672}) as wire:
            with patch("arb.blockzilla_multihop.audit_account_lock_rejection",return_value={
                    "runtime_error":"TooManyAccountLocks","resolved_account_key_count":68}) as source:
                evidence=audit_economic_rejected_packet(receipt,fixture,original,100)
                wire.assert_called_once_with(receipt,"positive")
                source.assert_called_once_with(receipt,fixture,original,100)
                self.assertEqual(evidence["signature"],"lock")
                self.assertEqual(evidence["resolved_account_key_count"],68)
                self.assertFalse(evidence["independent_svm_replay"])
                reserved=set()
                reserve_economic_rejected_signature(evidence,set(),reserved)
                self.assertEqual(reserved,{"lock"})
                with self.assertRaises(ValueError):
                    reserve_economic_rejected_signature(evidence,set(),reserved)
                with self.assertRaises(ValueError):
                    audit_economic_rejected_packet({**receipt,"planned_inputs":[100,0]},fixture,original,100)
                source.side_effect=ValueError("source binding")
                with self.assertRaisesRegex(ValueError,"source binding"):
                    audit_economic_rejected_packet(receipt,fixture,original,100)

    def test_economic_comparison_binds_audit_and_retains_all_samples(self):
        import hashlib,json
        from unittest.mock import patch
        from arb.m5_economic_campaign import compare_economic_replay
        r=row("a","A",-1)
        r.update(fixture_sha256="f"*64,legs=[],hops=2)
        for sample in r["size_plan"]["samples"]:
            sample["reason"]=None
        before={"historical_source_identity":{"run":1},"source_inventory_sha256":"s",
            "candidate_inventory_sha256":"c","source_captured":1,"pricing_rows":[r],
            "ranked_positive":[],"independently_accepted":0,"packet_signatures":[]}
        after=deepcopy(before)
        raw=json.dumps(before).encode()
        def audit(payload):
            return {"status":"ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED",
                "offline_report_sha256":hashlib.sha256(payload).hexdigest(),
                "historical_source_identity":{"run":1},"captured_fixtures_rechecked":1,
                "candidate_inventory_sha256":"c","source_inventory_sha256":"s",
                "positive_modeled_candidates":0,"independently_accepted":0,"packet_signatures":[],
                "independent_svm_replay":False,"net_profit_verified":False,**SAFE}
        with patch("arb.m5_economic_campaign.HISTORICAL_EXPANDED_REPORT_SHA256",hashlib.sha256(raw).hexdigest()):
            payload=json.dumps(after).encode()
            result=compare_economic_replay(raw,payload,audit(payload))
            self.assertEqual(result["unchanged_common_samples"],8)
            self.assertEqual(result["additional_samples"]["samples"],0)
            self.assertFalse(result["fresh_source_capture"])
            with self.assertRaises(ValueError):compare_economic_replay(raw,payload,{**audit(payload),"offline_report_sha256":"bad"})
            after["pricing_rows"][0]["size_plan"]["samples"].pop()
            payload=json.dumps(after).encode()
            with self.assertRaisesRegex(ValueError,"lost original sample"):
                compare_economic_replay(raw,payload,audit(payload))

    def test_economic_prefix_reuses_native_packet_audit_and_original_identity(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import audit_economic_prefix
        original={"start_mint":"A","source_slot":42,"manifest_sha256":"x"*64,
            "legs":[{"venue":"orca","pool":"p","output":"B"},
                    {"venue":"meteora_dlmm","pool":"q","output":"A"}]}
        fixture={"route_mints":["A","B","A"],"route_venues":["orca","meteora_dlmm"],
            "route_pool_addresses":["p","q"],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"x"*64}
        with patch("arb.m5_signed_prefix_failure.audit_prefix_failure",return_value={"signature":"s"}) as audit:
            self.assertEqual(audit_economic_prefix({},fixture,original,100),{"signature":"s"})
            audit.assert_called_once_with({},fixture,100)
            for field,value in (("route_pool_addresses",["q","p"]),("state_accounts_observed_slot",43),
                                ("route_mints",["A","C","A"]),("state_account_manifest_sha256","bad")):
                with self.assertRaises(ValueError):
                    audit_economic_prefix({},{**fixture,field:value},original,100)
            audit.assert_called_once()

    def test_cross_campaign_signature_partition_rejects_replay(self):
        from arb.m5_economic_campaign import audit_signature_partition
        primary=[dict(shard=i,verified=1,independently_audited=1,
            distinct_packet_signatures=[f"p{i}",f"n{i}"],
            distinct_rejected_retry_packet_signatures=[f"r{i}"]) for i in range(10)]
        economic=dict(status="ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED",
            independently_accepted=1,packet_signatures=["ep","en"],
            net_profit_verified=False,independent_svm_replay=False,**SAFE)
        result=audit_signature_partition(primary,economic)
        self.assertEqual(result["distinct_audited_packet_count"],32)
        self.assertFalse(result["net_profit_verified"])
        primary[0]["distinct_final_rejected_packet_signatures"]=["terminal"]
        self.assertEqual(audit_signature_partition(primary,economic)["distinct_audited_packet_count"],33)
        economic["rejected_packet_signatures"]=["er"]
        self.assertEqual(audit_signature_partition(primary,economic)["distinct_audited_packet_count"],34)
        with self.assertRaisesRegex(ValueError,"reuses rejected"):audit_signature_partition(primary,{**economic,"rejected_packet_signatures":["ep"]})
        with self.assertRaisesRegex(ValueError,"reuses primary"):audit_signature_partition(primary,{**economic,"rejected_packet_signatures":["r0"]})
        primary[1]["distinct_rejected_prefix_packet_signatures"]=["prefix"]
        self.assertEqual(audit_signature_partition(primary,economic)["distinct_audited_packet_count"],35)
        economic["rejected_prefix_packet_signatures"]=["eprefix"]
        self.assertEqual(audit_signature_partition(primary,economic)["distinct_audited_packet_count"],36)
        for reused in ("p0","prefix","r4","terminal"):
            with self.assertRaisesRegex(ValueError,"reuses primary"):
                audit_signature_partition(primary,{**economic,"rejected_prefix_packet_signatures":[reused]})
        for reused in ("ep","er"):
            with self.assertRaisesRegex(ValueError,"reuses rejected"):
                audit_signature_partition(primary,{**economic,"rejected_prefix_packet_signatures":[reused]})
        for replay in ("p0","n9","r4","terminal","prefix"):
            with self.assertRaisesRegex(ValueError,"reuses primary"):
                audit_signature_partition(primary,{**economic,"packet_signatures":[replay,"en"]})
        bad=deepcopy(primary);bad[4]["distinct_packet_signatures"][0]="r3"
        with self.assertRaisesRegex(ValueError,"duplicate packet"):
            audit_signature_partition(bad,economic)
        with self.assertRaises(ValueError):audit_signature_partition(primary[:-1],economic)
        with self.assertRaises(ValueError):audit_signature_partition(primary,{**economic,"independently_accepted":True})

    def test_historical_economic_compatibility_pinned_to_source_and_primary(self):
        import hashlib,json
        from unittest.mock import patch
        from arb.m5_economic_campaign import historical_source_identity,audit_historical_fee_partition
        raw=b"original historical inventory bytes";primary=[{"id":"original"}]
        source_hash=hashlib.sha256(raw).hexdigest()
        primary_hash=hashlib.sha256(json.dumps(primary,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self.assertIsNone(historical_source_identity(raw,primary,False))
        with self.assertRaises(ValueError):historical_source_identity(raw,primary,True)
        with patch("arb.m5_economic_campaign.HISTORICAL_ECONOMIC_SOURCE_SHA256",source_hash),patch(
            "arb.m5_economic_campaign.HISTORICAL_PRIMARY_ROWS_SHA256",primary_hash):
            binding=historical_source_identity(raw,primary,True)
            self.assertFalse(binding["fresh_source_capture"])
            self.assertFalse(binding["original_fee_topology_sample_available"])
            with self.assertRaises(ValueError):historical_source_identity(raw+b" ",primary,True)
            with self.assertRaises(ValueError):historical_source_identity(raw,[],True)
        self.assertEqual(audit_historical_fee_partition({})["status"],"HISTORICAL_FEE_NOT_CAPTURED")
        envelope={"status":"FEE_ONLY_CONTEXTUAL_SOURCE_CAPTURED","conversion_quoted":False,**SAFE}
        with patch("arb.m5_fee_conversion_source.verify_fee_capture",return_value={
                "state_account_manifest_sha256":"x"*64}) as verify:
            result=audit_historical_fee_partition({"fee_conversion_source":envelope})
            self.assertEqual(result["fee_manifest_sha256"],"x"*64)
            self.assertFalse(result["original_topology_selection_verified"])
            verify.assert_called_once()
        with self.assertRaises(ValueError):audit_historical_fee_partition({"fee_conversion_source":{
            **envelope,"status":"FEE_ONLY_PATH_UNAVAILABLE","fixture":{}}})

    def test_economic_fee_topology_binds_original_selected_path(self):
        from arb.m5_economic_campaign import audit_economic_fee_topology
        from arb.m5_fee_conversion_paths import FeeConversionIndex
        from arb.m5_fee_conversion_source import bind_fee_capture
        from arb.source_snapshot_manifest import digest
        # Synthetic manifest fixture, not execution evidence.
        pools=[dict(venue="orca",address="direct",mints=[WSOL,"A"],verified=True),
               dict(venue="orca",address="other",mints=[WSOL,"A"],verified=True)]
        plan=FeeConversionIndex(pools).candidates("A",[],diverse=True)
        accounts={k:{"test":k} for k in ("parent",WSOL,"A","direct","other")}
        parent={"source":"READ_ONLY_MAINNET_BACKED_SURFPOOL","route_mints":["A","B","A"],
            "state_accounts_observed_slot":42,"state_account_count":1,"state_account_addresses":["parent"],
            "state_account_manifest_sha256":digest(accounts,["parent"],42),
            "accounts":{"parent":accounts["parent"]},**SAFE}
        prepared={"status":"FEE_ONLY_PATH_PREPARED","candidate_index":0,
            "route_mints":[WSOL,"A"],"route_pool_addresses":["direct"],"route_venues":["orca"],
            "leg_evidence_by_index":[{"pool":"direct","venue":"orca","auxiliary":{}}],
            "required_addresses":["direct",WSOL,"A"],"optional_addresses":[],
            "combined_addresses":["parent","direct",WSOL,"A"],"preflight_failures":[],**SAFE}
        parent["fee_conversion_source"]=bind_fee_capture(parent,prepared,accounts,validate_fixture=lambda f:None)
        r={"id":"EC-00000","start_mint":"A","source_slot":42,
            "fixture_sha256":"a"*64,"fee_conversion_path_candidates":plan}
        self.assertEqual(audit_economic_fee_topology(r,parent)["status"],"CAPTURED_CLOCK_UNAVAILABLE")
        # With a valid retained Clock the audit must invoke the actual
        # supplemental pricing path rather than report a false Clock blocker.
        from unittest.mock import patch
        clock={"source_slot":42,"clock":{"unix_timestamp":1000},**SAFE}
        with patch("arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
                "arb.m5_signed_start_mint_economics.source_native_fee_conversion",
                return_value=(None,None,"native quote blocked")) as quote:
            result=audit_economic_fee_topology(r,parent)
            self.assertEqual(result["status"],"CAPTURED_NATIVE_QUOTE_BLOCKED")
            quote.assert_called_once()
            self.assertTrue(quote.call_args.kwargs["supplemental_only"])
            self.assertEqual(quote.call_args.kwargs["observed_unix"],1000)
            self.assertIsNone(result["modeled_fee"])
        wrong=deepcopy(r);wrong["fee_conversion_path_candidates"]["paths"].reverse()
        with self.assertRaisesRegex(ValueError,"differs from original topology"):
            audit_economic_fee_topology(wrong,parent)
        wrong=deepcopy(r);wrong["fee_conversion_path_candidates"]["candidate_count"]=3
        with self.assertRaises(ValueError):audit_economic_fee_topology(wrong,parent)
        with self.assertRaises(ValueError):audit_economic_fee_topology({"id":"EC-00000"},parent)



class ContextualEconomicReplayGuardTests(unittest.TestCase):
    def test_replay_requires_local_isolation_before_loading_or_signing(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import signed_contextual_economic_replay
        with patch.dict("os.environ",{"SURFPOOL_EXPLICITLY_OFFLINE":"1","SURFPOOL_DATASOURCE_RPC_URL":"remote"}),patch(
                "arb.next_ten_signed_atomic_offline.run_four_to_six_venue") as runner:
            with self.assertRaisesRegex(ValueError,"isolated offline"):
                signed_contextual_economic_replay("http://127.0.0.1:8899",{}, {},1,
                    model={},retain_receipt=lambda r:None)
            runner.assert_not_called()

if __name__=="__main__":unittest.main()


class NonpositiveCoverageSelectionTests(unittest.TestCase):
    def test_hop_coverage_is_not_cross_mint_profit_ranking(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import select_nonpositive_coverage_controls,BASE
        def row(rid,hops,venues,start="A",net=-1):
            mints=[start]+[rid+str(i) for i in range(hops-1)]+[start]
            return {"id":rid,"hops":hops,"source_slot":100,
                "fixture_sha256":"a"*64,"manifest_sha256":"b"*64,"start_mint":start,
                "legs":[{"venue":venues[i],"pool":rid+str(i),"input":mints[i],
                         "output":mints[i+1]} for i in range(hops)],
                "size_plan":{"samples":[{"amount":BASE,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                       "output":BASE-1,"estimated_net":net}]}}
        rows=[row("a",4,["orca"]*4),row("b",4,["pumpswap"]*4,"B",-1000000),
              row("c",5,["orca","raydium_cpmm","raydium_clmm","orca","orca"]),
              row("d",6,["meteora_dlmm","meteora_damm_v2","raydium_amm_v4"]*2,"C"),
              row("e",4,["orca"]*4,"D",1)]
        with patch("arb.m5_economic_campaign.rank_positive",return_value=[{"id":"e"}]):
            result=select_nonpositive_coverage_controls(rows)
            self.assertEqual([r["id"] for r in result["selected"]],["b","c","d"])
            self.assertEqual(len(result["covered_venues"]),7)
            self.assertFalse(result["cross_mint_net_ranked"])
            self.assertEqual(result,select_nonpositive_coverage_controls(rows[::-1]))


    def test_six_hop_prefers_known_fit_preserves_all_candidates(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import select_nonpositive_coverage_controls,BASE
        def row(rid):
            mints=["A"]+[rid+str(i) for i in range(5)]+["A"]
            return {"id":rid,"hops":6,"source_slot":100,"fixture_sha256":"a"*64,
                "manifest_sha256":"b"*64,"start_mint":"A",
                "legs":[{"venue":"orca","pool":rid+str(i),"input":mints[i],
                         "output":mints[i+1]} for i in range(6)],
                "size_plan":{"samples":[{"amount":BASE,"status":"PRIMARY_SOURCE_ECONOMIC_MODEL_ONLY",
                                         "output":BASE-1,"estimated_net":-1}]}}
        def fp(count):
            return {"source_slot":100,"manifest_sha256":"b"*64,"preferred_key_budget":64,
                "resolved_account_key_estimate":count,
                "status":"SOURCE_UNSIGNED_INSTRUCTION_KEY_UNION" if count is not None else
                    "SOURCE_FOOTPRINT_RUNTIME_ACCOUNTS_UNAVAILABLE",
                **({"within_preferred_key_budget":count<=64} if count is not None else {}),**SAFE}
        rows=[row("a"),row("b"),row("c")]
        footprints={"a":fp(68),"b":fp(None),"c":fp(60)}
        with patch("arb.m5_economic_campaign.rank_positive",return_value=[]):
            result=select_nonpositive_coverage_controls(rows,six_hop_footprints=footprints)
            self.assertEqual(result["selected"][0]["id"],"c")
            self.assertEqual(result["eligible_counts_by_hops"]["6"],3)
            self.assertEqual(set(result["six_hop_footprints"]),{"a","b","c"})
            self.assertEqual(select_nonpositive_coverage_controls(rows[:2],
                six_hop_footprints={k:footprints[k] for k in ("a","b")})["selected"][0]["id"],"b")
            self.assertEqual(select_nonpositive_coverage_controls(rows[:1],
                six_hop_footprints={"a":footprints["a"]})["selected"][0]["id"],"a")
            with self.assertRaises(ValueError):
                select_nonpositive_coverage_controls(rows,six_hop_footprints={"a":fp(68)})
            with self.assertRaises(ValueError):
                select_nonpositive_coverage_controls(rows,six_hop_footprints={
                    **footprints,"c":{**fp(60),"manifest_sha256":"wrong"}})


class FreshCoverageBindingTests(unittest.TestCase):
    def test_original_packet_groups_must_be_disjoint(self):
        from arb.m5_economic_campaign import verified_economic_packet_partition
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        report={"packet_signatures":["a","b"],"rejected_packet_signatures":["c"],
                "rejected_prefix_packet_signatures":["d"],"independently_accepted":1}
        audit={**report,"status":"ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED",
            "net_profit_verified":False,"independent_svm_replay":False,**safe}
        self.assertEqual(verified_economic_packet_partition(report,audit),{"a","b","c","d"})
        for bad in ({**audit,"rejected_prefix_packet_signatures":["a"]},
                    {**audit,"independently_accepted":2},{**audit,"net_profit_verified":True}):
            with self.assertRaises(ValueError):
                verified_economic_packet_partition(report,bad)
        both={**report,"rejected_prefix_packet_signatures":["c"]}
        with self.assertRaisesRegex(ValueError,"partition differs"):
            verified_economic_packet_partition(both,{**audit,**both})


class FreshCoveragePartitionTests(unittest.TestCase):
    def test_three_campaign_signature_partition(self):
        from arb.m5_economic_campaign import audit_signature_partition
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        primary=[{"shard":i,"verified":1,"independently_audited":1,
                  "distinct_packet_signatures":[f"a{i}",f"b{i}"],
                  "distinct_rejected_retry_packet_signatures":[]} for i in range(10)]
        economic={"status":"ECONOMIC_CAMPAIGN_ARTIFACTS_INDEPENDENTLY_RECHECKED",
            "independently_accepted":1,"packet_signatures":["e1","e2"],
            "source_inventory_sha256":"s","offline_report_sha256":"r",
            "independent_svm_replay":False,"net_profit_verified":False,**safe}
        coverage={"status":"FRESH_LONG_HOP_COVERAGE_INDEPENDENTLY_RECHECKED",
            "binding":{"source_inventory_sha256":"s","offline_report_sha256":"r"},
            "independently_accepted":1,"packet_signatures":["c1","c2"],
            "rejected_packet_signatures":["c3"],"rejected_prefix_packet_signatures":["c4"],
            "distinct_new_packets":4,"excluded_from_primary_inventory":True,
            "excluded_from_positive_economic_inventory":True,
            "independent_svm_replay":False,"net_profit_verified":False,**safe}
        result=audit_signature_partition(primary,economic,coverage)
        self.assertEqual(result["distinct_audited_packet_count"],26)
        self.assertEqual(result["fresh_long_hop_accepted_packet_count"],2)
        with self.assertRaisesRegex(ValueError,"reuses primary"):
            audit_signature_partition(primary,economic,{**coverage,"packet_signatures":["a0","c2"]})


class Archived331ReplayPartitionTests(unittest.TestCase):
    def test_all_replays_must_be_disjoint_from_both_originals(self):
        from arb.m5_primary_331_replay import reserve_replay_partition
        originals={"a","b","c","d"}
        pairs={"EC-00032":({"a","b"},{"packet_signatures":["a","b","e","f"]}),
               "EC-00094":({"c","d"},{"packet_signatures":["c","d","g","h"]})}
        self.assertEqual(reserve_replay_partition(originals,pairs),set("abcdefgh"))
        for invalid in (["c","d","a","h"],["c","d","e","h"],["c","d","g","g"]):
            with self.assertRaises(ValueError):
                reserve_replay_partition(originals,{**pairs,"EC-00094":({"c","d"},
                    {"packet_signatures":invalid})})
        with self.assertRaises(ValueError):
            reserve_replay_partition(originals,{"EC-00032":pairs["EC-00032"]})


class NativeDustProbeTests(unittest.TestCase):
    def test_bounded_integer_probes(self):
        from arb.m5_source_indicative_route_chain import native_dust_probe_amounts
        self.assertEqual(native_dust_probe_amounts(2,35),[4,8,32,35])
        self.assertEqual(native_dust_probe_amounts(10,10),[])
        self.assertEqual(native_dust_probe_amounts(2**64-2,2**64-1),[2**64-1])
        for a,b in ((0,10),(10,9),(True,10),(1,2**64)):
            with self.assertRaises(ValueError):native_dust_probe_amounts(a,b)

class NativeRangeProbeTests(unittest.TestCase):
    def test_range_probes_stay_integer_and_bound_to_retained_input(self):
        from arb.m5_source_indicative_route_chain import native_range_probe_amounts,native_range_blocked
        self.assertEqual(native_range_probe_amounts(8,8),[1,2,4])
        self.assertEqual(native_range_probe_amounts(1,1),[])
        self.assertEqual(native_range_probe_amounts(1,8,ambiguous_dust=True),[2,4,8])
        self.assertTrue(native_range_blocked("orca","Orca source arrays exhausted before exact input"))
        self.assertFalse(native_range_blocked("orca","invalid source account owner"))
        self.assertFalse(native_range_blocked("meteora_damm_v2","unsupported source owner"))
        with self.assertRaises(ValueError):
            native_range_probe_amounts(0,8)

    def test_range_refinement_requires_complete_native_chain(self):
        from unittest.mock import patch
        from arb.m5_source_indicative_route_chain import source_native_dust_refinement
        safe={"actionable":False,"broadcast":False,"live_execution_approved":False}
        fixture={"route_venues":["orca","raydium_cpmm"],"route_pool_addresses":["p","q"],
            "route_mints":["A","B","A"],"state_accounts_observed_slot":42,
            "state_account_manifest_sha256":"a"*64,**safe}
        sample={"amount":100,"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE",
            "blocked_native_prefix":{"blocked_venue":"orca","completed_legs":0,"blocked_pool":"p",
            "blocked_leg_input_mint":"A","blocked_leg_input":100,
            "native_reason":"Orca source arrays exhausted before exact input","full_route_quoted":False,**safe}}
        clock={"source_slot":42,"clock":{"slot":42,"unix_timestamp":100},**safe}
        rows=[{"venue":"orca","address":"p","snapshot_slot":42},
            {"venue":"raydium_cpmm","address":"q","snapshot_slot":42}]
        def leg_quote(fixture,*,leg_index,amount_in,observed_unix):
            return {"pool":"p","venue":"orca","source_slot":42,
                "quote_status":"SOURCE_BOUND_INDICATIVE","predicted_output_base_units":amount_in//2,**safe}
        def native_chain(fixture,*,amount_in,**kwargs):
            output=amount_in//2
            trace=[{"index":0,"venue":"orca","pool":"p","source_slot":42,
                "input_base_units":amount_in,"output_base_units":output}]
            common={"quoted_legs":trace,"net_profit_verified":False,"signed_simulation_verified":False,**safe}
            if amount_in!=50:
                return {"status":"NATIVE_ROUTE_INDICATIVE_BLOCKED",**common}
            trace.append({"index":1,"venue":"raydium_cpmm","pool":"q","source_slot":42,
                "input_base_units":output,"output_base_units":output-1})
            return {"status":"SOURCE_BOUND_INDICATIVE_CHAIN_NOT_EXECUTION_VERIFIED","output_base_units":output-1,
                "gross_delta_start_mint_base_units":output-1-amount_in,**common}
        with patch("arb.source_snapshot_manifest.verify"),patch(
                "arb.next_ten_fork_pool_probe.contextual_pricing_clock",return_value=clock),patch(
                "arb.m5_source_indicative_route_chain.extract_pool_states",return_value=rows),patch(
                "arb.m5_source_indicative_route_chain.quote_leg",side_effect=leg_quote),patch(
                "arb.m5_source_indicative_route_chain.research_chain",side_effect=native_chain):
            plan=source_native_dust_refinement(fixture,[sample],upper=100,range_only=True)
            self.assertEqual(plan["additional_amounts"],[50])
            self.assertEqual(plan["legs"][0]["selected_amounts"][0]["native_terminal"],24)
            self.assertFalse(plan["net_profit_verified"])


class DammDirectionEconomicOrderingTests(unittest.TestCase):
    def test_direction_preference_retains_candidates_and_reverse(self):
        from arb.m5_economic_campaign import diverse_capture_order,primary_zero_range_directions
        primary=[{"mints":["A","X","A"],"venues":["meteora_damm_v2","orca"],
                  "pools":["bad","return"],"source_cliff_hints":[{
                    "status":"SOURCE_CAPTURED_DAMM_DIRECTION_HAS_ZERO_RANGE_OUTPUT",
                    "venue":"meteora_damm_v2","pool":"bad","leg_index":0,
                    "input_mint":"A","output_mint":"X","gross_output_capacity":"0",
                    "source_slot":42,"manifest_sha256":"a"*64,**SAFE}]}]
        blocked=route("A",2,"bad")
        blocked["legs"][0].update(venue="meteora_damm_v2",pool="bad",output="X")
        blocked["legs"][1]["input"]="X"
        other=route("A",2,"other")
        reverse=route("X",2,"reverse")
        reverse["legs"][0].update(venue="meteora_damm_v2",pool="bad",output="A")
        reverse["legs"][1]["input"]="A"
        routes=[blocked,other,reverse]
        ordered=diverse_capture_order(routes,primary,prefer_source_directions=True)
        self.assertLess(ordered.index(other),ordered.index(blocked))
        self.assertLess(ordered.index(reverse),ordered.index(blocked))
        self.assertEqual(len(ordered),3)
        self.assertEqual(ordered,diverse_capture_order(list(reversed(routes)),primary,prefer_source_directions=True))
        self.assertEqual(primary_zero_range_directions(primary),frozenset({("meteora_damm_v2","bad","A")}))
        primary[0]["source_cliff_hints"][0]["input_mint"]="X"
        with self.assertRaises(ValueError):
            primary_zero_range_directions(primary)


class DlmmEconomicCapacityOrderingTests(unittest.TestCase):
    def test_empty_direction_is_preference_not_exclusion(self):
        from arb.m5_economic_campaign import primary_fragile_capacity_directions,diverse_capture_order
        from arb.m5_three_hop_atomic_inventory import DLMM_CAPACITY_HINT_POLICY,DLMM_EMPTY_HINT
        row={"mints":["A","X","A"],"venues":["meteora_dlmm","orca"],
             "pools":["thin","return"],"source_dlmm_capacity_policy":DLMM_CAPACITY_HINT_POLICY,
             "source_cliff_hints":[{"status":DLMM_EMPTY_HINT,"leg_index":0,"pool":"thin",
                 "input_mint":"A","gross_output_capacity":"0","matching_orders_blocked":False,
                 "bitmap_path_stop_reason":"BITMAP_COVERAGE_END",
                 "coverage_status":"CAPTURED_DIRECTIONAL_WINDOW_LIMIT",
                 "total_protocol_liquidity_absent_proven":False,
                 "source_slot":42,"manifest_sha256":"a"*64,**SAFE}]}
        blocked=route("A",2,"thin")
        blocked["legs"][0].update(venue="meteora_dlmm",pool="thin",output="X")
        blocked["legs"][1]["input"]="X"
        good=route("A",2,"good")
        reverse=route("X",2,"reverse")
        reverse["legs"][0].update(venue="meteora_dlmm",pool="thin",output="A")
        reverse["legs"][1]["input"]="A"
        ordered=diverse_capture_order([blocked,good,reverse],[row],prefer_capacity_directions=True)
        self.assertEqual(len(ordered),3)
        self.assertLess(ordered.index(good),ordered.index(blocked))
        self.assertLess(ordered.index(reverse),ordered.index(blocked))
        self.assertEqual(primary_fragile_capacity_directions([row]),frozenset({("meteora_dlmm","thin","A")}))
        row["source_cliff_hints"][0]["matching_orders_blocked"]=True
        with self.assertRaises(ValueError):
            primary_fragile_capacity_directions([row])


class ManifestGridPerformanceTests(unittest.TestCase):
    def fixture(self):
        from arb.source_snapshot_manifest import digest
        accounts={"pool":{"data":["AQID","base64"],"owner":"p","executable":False,
                          "lamports":1,"rentEpoch":18446744073709551615}}
        return {"accounts":accounts,"state_account_addresses":["pool"],
                "state_account_count":1,"state_accounts_observed_slot":42,
                "state_account_manifest_sha256":digest(accounts,["pool"],42)}

    def test_scoped_manifest_hashes_once_and_checks_each_account(self):
        from arb import source_snapshot_manifest as m
        from unittest.mock import patch
        f=self.fixture()
        with patch.object(m,"digest",wraps=m.digest) as hashed:
            with m.verified_manifest_scope(f):
                for _ in range(20):
                    self.assertTrue(m.verify(f))
                self.assertEqual(hashed.call_count,1)
                f["accounts"]["pool"]["lamports"]=True
                with self.assertRaises(ValueError):m.verify(f)
                f["accounts"]["pool"]["lamports"]=1
                self.assertTrue(m.verify(f))
                other=deepcopy(f)
                m.verify(other)
                self.assertEqual(hashed.call_count,2)
                f["accounts"]["pool"]["data"][0]="AAAA"
                f["state_account_manifest_sha256"]=m.digest(f["accounts"],["pool"],42)
                with self.assertRaises(ValueError):m.verify(f)
            self.assertTrue(m.verify(f))

    def test_no_shortcut_for_float_or_noncanonical_json_types(self):
        from arb import source_snapshot_manifest as m
        from unittest.mock import patch
        f=self.fixture()
        f["accounts"]["pool"]["value"]=0.0
        f["state_account_manifest_sha256"]=m.digest(f["accounts"],["pool"],42)
        with patch.object(m,"digest",wraps=m.digest) as hashed:
            with m.verified_manifest_scope(f):
                m.verify(f);m.verify(f)
                self.assertEqual(hashed.call_count,2)
                f["accounts"]["pool"]["value"]=-0.0
                with self.assertRaises(ValueError):m.verify(f)

    def test_scope_reset_and_nested_fixture_are_independent(self):
        from arb import source_snapshot_manifest as m
        from unittest.mock import patch
        f=self.fixture();g=deepcopy(f)
        with patch.object(m,"digest",wraps=m.digest) as hashed:
            with m.verified_manifest_scope(f):
                m.verify(f)
                with m.verified_manifest_scope(g):
                    m.verify(g);m.verify(g);m.verify(f)
                m.verify(f)
                self.assertEqual(hashed.call_count,3)
            m.verify(f)
            self.assertEqual(hashed.call_count,4)


class EconomicHeapOrderingTests(unittest.TestCase):
    def test_heap_matches_original_round_order_with_cross_length_updates(self):
        from collections import Counter,defaultdict
        from arb.m5_economic_campaign import diverse_capture_order,identity,WSOL
        import random
        rng=random.Random(813)
        routes=[]
        for h in range(2,7):
            for mint in (WSOL,"A","B","C","D"):
                for i in range(5):
                    r=route(mint,h,f"{mint}-{h}-{i}")
                    r["legs"][0]["venue"]=rng.choice(("orca","meteora_dlmm","raydium_cpmm"))
                    r["legs"][0]["pool"]=f"shared-{mint}-{i%3}"
                    routes.append(r)
        primary=[{"mints":["A","B","A"]}]
        known={"A"}
        groups={h:defaultdict(list) for h in range(2,7)}
        for r in routes:groups[r["hops"]][r["start_mint"]].append(r)
        venues=Counter();directions=Counter();cycles=Counter();expected=[]
        def data(r):
            key=identity(r["legs"])
            return key,frozenset(key),min(key[i:]+key[:i] for i in range(len(key)))
        def score(r):
            key,ds,cycle=data(r)
            return (r["start_mint"] in known,0,venues[key[0][0]],cycles[cycle],
                    sum(directions[d]>0 for d in ds),sum(directions[d] for d in ds),key)
        for direct in (True,False):
            phase={h:{m:list(rs) for m,rs in by.items() if (m==WSOL)==direct}
                   for h,by in groups.items()}
            while any(phase.values()):
                pending={h:set(by) for h,by in phase.items()}
                while any(pending.values()):
                    for h in range(2,7):
                        if not pending[h]:continue
                        best=min((r for m in pending[h] for r in phase[h][m]),key=score)
                        m=best["start_mint"];pending[h].remove(m);phase[h][m].remove(best)
                        if not phase[h][m]:del phase[h][m]
                        key,ds,cycle=data(best)
                        venues[key[0][0]]+=1;cycles[cycle]+=1;directions.update(ds)
                        expected.append(best)
        self.assertEqual(diverse_capture_order(routes,primary),expected)
        rng.shuffle(routes)
        self.assertEqual(diverse_capture_order(routes,primary),expected)


class RetainedPositiveArtifactPinTests(unittest.TestCase):
    def test_digest_checked_before_json_parse(self):
        import tempfile
        import hashlib
        from pathlib import Path
        from arb.m5_retained_positive_replay import read_pinned_json
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"evidence.json"
            raw=b'{"amount":3162}'
            digest=hashlib.sha256(raw).hexdigest()
            path.write_bytes(raw)
            self.assertEqual(read_pinned_json(path,digest),{"amount":3162})
            path.write_bytes(b'{"amount":3163}')
            with self.assertRaisesRegex(ValueError,"digest differs"):
                read_pinned_json(path,digest)


class AmmV4NativeBoundaryTests(unittest.TestCase):
    def test_inverse_matches_ceil_fee_exhaustive(self):
        from arb.raydium_amm_v4_fee_state import minimum_input_for_native_output
        for reserves in ([11,73],[73,11],[17,17]):
            for mint in ("A","B"):
                i=["A","B"].index(mint)
                for numerator,denominator in ((1,1000),(3,17),(9,10)):
                    for target in (1,2,5):
                        boundary=minimum_input_for_native_output(reserves,["A","B"],mint,target,numerator,denominator)
                        n=boundary["minimum_input"]
                        forward=lambda x:reserves[1-i]*(x-x*numerator//denominator-(x*numerator%denominator!=0))//(
                            reserves[i]+x-x*numerator//denominator-(x*numerator%denominator!=0))
                        self.assertGreaterEqual(forward(n),target)
                        self.assertLess(forward(n-1),target)
                        self.assertEqual(boundary["output_at_boundary"],forward(n))
                        self.assertFalse(boundary["protocol_exact_verified"])
    def test_unreachable_target_or_overflow(self):
        from arb.raydium_amm_v4_fee_state import minimum_input_for_native_output
        self.assertIsNone(minimum_input_for_native_output([1,2],["A","B"],"A",2,1,1000))
        self.assertIsNone(minimum_input_for_native_output([2**64-1,2],["A","B"],"A",1,1,2))
        with self.assertRaises(ValueError):
            minimum_input_for_native_output([1,2],["A","B"],"A",True,1,1000)


class EconomicRefinementPolicyDispatchTests(unittest.TestCase):
    def test_all_policy_versions_dispatch_real_shared_sizing_entry(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import economic_size_plan,economic_refinement_phases
        from arb.m5_source_indicative_route_chain import (
            DUST_CAPACITY_REFINEMENT_POLICY,RANGE_CAPACITY_REFINEMENT_POLICY,
            EXACT_BOUNDARY_REFINEMENT_POLICY,OBSERVED_BOUNDARY_REFINEMENT_POLICY)
        policies=[
            (False,False,False,False,False,False),
            (True,True,False,False,False,False),
            (DUST_CAPACITY_REFINEMENT_POLICY,True,True,False,False,False),
            (RANGE_CAPACITY_REFINEMENT_POLICY,True,True,True,False,False),
            (EXACT_BOUNDARY_REFINEMENT_POLICY,True,True,True,True,False),
            (OBSERVED_BOUNDARY_REFINEMENT_POLICY,True,True,True,True,True)]
        plan=row("EC-00000","A",-2)["size_plan"]
        for sample in plan["samples"]:
            sample.update(output=sample["amount"],gross=0,estimated_net=-2)
        grid={"amounts":plan["grid"],"additional_size_bound_base_units":max(plan["grid"])}
        empty={"eligible_blocked_legs":[],"additional_amounts":[]}
        f={}
        for policy,dlmm,dust,ranges,exact,observed in policies:
            with self.subTest(policy=policy):
                self.assertEqual(economic_refinement_phases(policy),
                    {"dlmm":dlmm,"dust":dust,"range":ranges,"exact_boundaries":exact,"observed_dlmm":observed})
                with patch("arb.m5_source_indicative_route_chain.primary_economic_size_plan",return_value=plan) as native,patch(
                    "arb.m5_source_indicative_route_chain.source_dlmm_capacity_refinement",return_value=empty) as cap,patch(
                    "arb.m5_source_indicative_route_chain.source_native_dust_refinement",return_value=empty) as boundary:
                    actual,meta=economic_size_plan(f,grid,capacity_refinement=policy)
                    self.assertEqual(actual,plan)
                    self.assertIsNone(meta)
                    native.assert_called_once()
                    self.assertEqual(cap.call_count,int(dlmm))
                    if dlmm:
                        self.assertEqual(cap.call_args.kwargs.get("observed_targets",False),observed)
                    self.assertEqual(boundary.call_count,int(dust)+int(ranges))
                    for i,call in enumerate(boundary.call_args_list):
                        self.assertEqual(call.kwargs.get("range_only",False),i==1)
                        self.assertEqual(call.kwargs.get("exact_boundaries",False),exact)
        for invalid in (None,0,1,[],{}, "V6"):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                economic_refinement_phases(invalid)

    def test_refinement_reopens_original_control_and_retains_extra_measured_grid(self):
        from unittest.mock import patch
        from arb.m5_economic_campaign import economic_size_plan,validate_refined_grid
        from arb.m5_source_indicative_route_chain import (
            OBSERVED_BOUNDARY_REFINEMENT_POLICY,DLMM_OBSERVED_CAPACITY_POLICY)
        original=row("EC-00000","A",-2)
        plan=original["size_plan"];bound=max(plan["grid"])
        for sample in plan["samples"]:
            sample.update(output=sample["amount"],gross=0,estimated_net=-2)
        amount=next(n for n in range(1,100) if n not in plan["grid"])
        grid={"amounts":plan["grid"],"additional_size_bound_base_units":bound}
        extra={**plan["samples"][0],"amount":amount,"output":amount,"gross":0,"estimated_net":-2}
        refined={**plan,"grid":sorted([BASE,amount]),"samples":sorted(
            [next(x for x in plan["samples"] if x["amount"]==BASE),extra],key=lambda x:x["amount"])}
        capacity={"policy":DLMM_OBSERVED_CAPACITY_POLICY,"source_slot":original["source_slot"],
            "manifest_sha256":original["manifest_sha256"],"pricing_clock":plan["pricing_clock"],
            "upper_start_input":bound,"eligible_blocked_legs":[0],"additional_amounts":[amount],
            "legs":[{"selected_amounts":[{"amount":amount}]}],"interpolated_prices_used":False,
            "net_profit_verified":False,**SAFE}
        empty={"eligible_blocked_legs":[],"additional_amounts":[]}
        with patch("arb.m5_source_indicative_route_chain.primary_economic_size_plan",side_effect=[plan,refined]),patch(
            "arb.m5_source_indicative_route_chain.source_dlmm_capacity_refinement",return_value=capacity),patch(
            "arb.m5_source_indicative_route_chain.source_native_dust_refinement",return_value=empty):
            merged,meta=economic_size_plan({},grid,capacity_refinement=OBSERVED_BOUNDARY_REFINEMENT_POLICY)
        self.assertEqual(merged["grid"],sorted([*plan["grid"],amount]))
        self.assertEqual(validate_refined_grid({**original,"size_plan":merged,"size_grid":grid,
            "size_refinement":meta},plan["grid"]),merged["grid"])
        tampered=deepcopy(meta)
        tampered["dlmm_capacity_refinement"]["additional_amounts"]=[amount+1]
        with self.assertRaises(ValueError):
            validate_refined_grid({**original,"size_plan":merged,"size_grid":grid,
                "size_refinement":tampered},plan["grid"])


class NativeRefinementComparisonTests(unittest.TestCase):
    def test_policy_comparison_distinguishes_replaced_sizes_and_new_coverage(self):
        from arb.m5_economic_campaign import compare_native_refinement_grids
        base=row("EC-00000","A",-2)["size_plan"]
        old=deepcopy(base);new=deepcopy(base)
        def extra(plan,amount):
            sample={**plan["samples"][0],"amount":amount,"output":amount-1,"gross":-1,
                "estimated_net":-3}
            plan["samples"]=sorted([*plan["samples"],sample],key=lambda r:r["amount"])
            plan["grid"]=[r["amount"] for r in plan["samples"]]
        extra(old,100);extra(new,200)
        comparison=compare_native_refinement_grids(old,new)
        self.assertEqual(comparison["new_complete_amounts"],[200])
        self.assertEqual(comparison["legacy_only_complete_amounts"],[100])
        self.assertEqual(comparison["shared_samples"],len(base["samples"]))
        self.assertTrue(comparison["legacy_route_complete"])
        self.assertTrue(comparison["observed_route_complete"])
        changed=deepcopy(new)
        changed["samples"][1]["output"]+=1
        with self.assertRaises(ValueError):compare_native_refinement_grids(old,changed)
        changed=deepcopy(new);changed["source_slot"]+=1
        with self.assertRaises(ValueError):compare_native_refinement_grids(old,changed)


class DownstreamBoundaryTests(unittest.TestCase):
    def test_targets_require_same_mint_and_leg_identity(self):
        from arb.m5_source_indicative_route_chain import observed_downstream_output_targets
        def sample(n):
            return {"status":"PRIMARY_SOURCE_ECONOMICS_UNAVAILABLE",
                "blocked_native_prefix":{"completed_legs":1,"blocked_pool":"p1",
                    "blocked_venue":"meteora_dlmm","blocked_leg_input_mint":"B",
                    "blocked_leg_input":n,"full_route_quoted":False,**SAFE}}
        opts={"leg_index":0,"venues":["raydium_cpmm","meteora_dlmm"],
              "pools":["p0","p1"],"mints":["A","B","A"]}
        rows=[sample(100),sample(1000)]
        self.assertEqual(observed_downstream_output_targets(rows,**opts),[50,99,100,500,999])
        rows[0]["blocked_native_prefix"]["blocked_leg_input_mint"]="A"
        with self.assertRaises(ValueError):observed_downstream_output_targets(rows,**opts)
    def test_v6_phase_dispatch(self):
        from arb.m5_economic_campaign import economic_refinement_phases
        from arb.m5_source_indicative_route_chain import DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY
        self.assertEqual(economic_refinement_phases(DOWNSTREAM_BOUNDARY_REFINEMENT_POLICY),
            {"dlmm":True,"dust":True,"range":True,"exact_boundaries":True,"observed_dlmm":True})


class RetainedPositiveBaselineTests(unittest.TestCase):
    def test_later_positive_source_is_distinct_and_digest_pinned(self):
        from arb.m5_retained_positive_replay import retained_positive_baseline,DEC15_RUN,DEC15_LATER_RUN
        a=retained_positive_baseline(DEC15_RUN);b=retained_positive_baseline(DEC15_LATER_RUN)
        self.assertEqual(a["output"],b["output"])
        self.assertEqual(a["gross"],b["gross"])
        self.assertEqual(a["net"]-b["net"],b["fee"]-a["fee"])
        self.assertGreater(b["source_slot"],a["source_slot"])
        self.assertNotEqual(a["fixture_sha256"],b["fixture_sha256"])
        self.assertNotEqual(a["manifest_sha256"],b["manifest_sha256"])
        a["digests"].clear()
        self.assertEqual(len(retained_positive_baseline(DEC15_RUN)["digests"]),4)
        for invalid in (True,"49576845841",1):
            with self.assertRaises(ValueError):retained_positive_baseline(invalid)


class NativeQuoteGridMemoizationTests(unittest.TestCase):
    def test_complete_native_quote_memoization_is_scoped_and_mutation_safe(self):
        from arb.fixture_quote_execution_pipeline import fixture_decode_scope,scoped_native_quote
        from arb.source_snapshot_manifest import digest
        from arb.m5_economic_campaign import SAFE
        fixture={"state_account_addresses":["p"],"state_account_count":1,
            "state_accounts_observed_slot":42,"accounts":{"p":{"data":["abc","base64"]}},
            "leg_evidence_by_index":[{"pool":"p","auxiliary":{"tick_arrays":["a"]}}],**SAFE}
        fixture["state_account_manifest_sha256"]=digest(fixture["accounts"],["p"],42)
        calls=[];metrics={}
        def quote():
            calls.append(1)
            return {"quote_status":"SOURCE_BOUND_INDICATIVE","predicted_output_base_units":7,
                "detail":{"native":True},**SAFE}
        key=(0,10,500,True,42)
        with fixture_decode_scope(fixture,memoize_native_quotes=True,native_quote_metrics=metrics):
            first=scoped_native_quote(fixture,key,quote)
            first["detail"]["native"]=False
            self.assertTrue(scoped_native_quote(fixture,key,quote)["detail"]["native"])
            self.assertEqual(len(calls),1)
            fixture["leg_evidence_by_index"][0]["auxiliary"]["tick_arrays"].append("b")
            with self.assertRaisesRegex(ValueError,"fixture changed"):
                scoped_native_quote(fixture,key,quote)
        self.assertEqual(metrics["hits"],1)
        with fixture_decode_scope(fixture,memoize_native_quotes=True):
            scoped_native_quote(fixture,key,quote)
        self.assertEqual(len(calls),2)

    def test_incomplete_quotes_do_not_poison_followup(self):
        from arb.fixture_quote_execution_pipeline import fixture_decode_scope,scoped_native_quote
        from arb.source_snapshot_manifest import digest
        from arb.m5_economic_campaign import SAFE
        fixture={"state_account_addresses":["p"],"state_account_count":1,
            "state_accounts_observed_slot":42,"accounts":{"p":{"data":["abc","base64"]}},**SAFE}
        fixture["state_account_manifest_sha256"]=digest(fixture["accounts"],["p"],42)
        values=iter([{"quote_status":"NATIVE_QUOTE_BLOCKED",**SAFE},
            {"quote_status":"SOURCE_BOUND_INDICATIVE","predicted_output_base_units":3,**SAFE}])
        with fixture_decode_scope(fixture,memoize_native_quotes=True):
            self.assertEqual(scoped_native_quote(fixture,(0,),lambda:next(values))["quote_status"],"NATIVE_QUOTE_BLOCKED")
            self.assertEqual(scoped_native_quote(fixture,(0,),lambda:next(values))["predicted_output_base_units"],3)
            self.assertEqual(scoped_native_quote(fixture,(0,),lambda:self.fail("cache miss"))["predicted_output_base_units"],3)
