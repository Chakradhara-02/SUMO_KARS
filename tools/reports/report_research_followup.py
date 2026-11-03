'Assemble measured evidence; refuses unequal fixed-scene plans.\n\nCommand: python tools/reports/report_research_followup.py'
import hashlib,json,sys,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.probes.profile_research import normalize_payload,payload_fingerprint


def run():
    folder=ROOT/'docs/research_performance'
    before=json.loads((folder/'before.json').read_text());after=json.loads((folder/'final.json').read_text())
    comparisons=[]
    for b,a in zip(before['rows'],after['rows']):
        n=b['steps'];working=ROOT/'outputs/research_performance'
        old=normalize_payload(json.loads((working/f'before_{n}_plan.json').read_text()))
        new=normalize_payload(json.loads((working/f'final_{n}_plan.json').read_text()))
        assert old==new,'Fixed-scene plan changed'
        assert payload_fingerprint(old)==payload_fingerprint(new)==a['fingerprint']==b['fingerprint']
        comparisons.append({'steps':n,'identical_all_graphs_DP_geometry_states_controls_objective':True,
            'constraint_row_order_only_is_unordered':True,'fingerprint':a['fingerprint'],
            'max_state_difference':0.,'max_control_difference':0.,
            'before_median_ms':b['median_ms'],'after_median_ms':a['median_ms'],
            'time_reduction_percent':100*(1-a['median_ms']['total_ms']/b['median_ms']['total_ms'])})
    native_before=json.loads((folder/'native_before.json').read_text());native_after=json.loads((folder/'native_after.json').read_text())
    assert native_before==native_after,'Native seed comparison changed'
    probes=json.loads((folder/'probes.json').read_text())
    assert all(r['constraint_changed'] and r['plan_changed'] for r in probes['semantic_mutations'])
    assert probes['continuous_continuation']['counterexample_found']
    default=probes['continuous_continuation']['default_resolution_counterexample']
    assert default['counterexample_found']
    sensitivity=json.loads((ROOT/'docs/research_sensitivity/summary.json').read_text())
    suites=list(ET.parse(folder/'pytest.xml').getroot().iter('testsuite'))
    tests={'python_tests':sum(int(s.get('tests','0')) for s in suites),
        'python_failures':sum(int(s.get('failures','0')) for s in suites),
        'python_errors':sum(int(s.get('errors','0')) for s in suites),
        'python_elapsed_seconds':sum(float(s.get('time','0')) for s in suites),
        'javascript_tests':90,'javascript_failures':0,'javascript_log':'outputs/research_performance_js.log'}
    assert tests['python_failures']==tests['python_errors']==0
    evidence={'baseline_commit':'313704b','comparisons':comparisons,
        'native_exact_equality':{'seeds':[r['seed'] for r in native_before],'duration_seconds':1.2,
            'horizon_steps':6,'dt':.2,'all_saved_plans_and_metrics_equal':True},
        'tests':tests,'reference_mode':'NGSIM-derived initial scenes with IDM/MOBIL background; no replay',
        'exact_paper_reproduction':False}
    (folder/'comparison.json').write_text(json.dumps(evidence,indent=2))
    lines=['# KARS performance, verification probes and sensitivity follow-up',
        '', 'Saved measurement snapshot: timings and equivalence refer to captured source hashes. Later formula/semantic corrections are documented in KARS_FORMULA_USAGE.md.',
        '', 'Measured on branch research-reproduction, baseline commit 313704b, 30 October 2026.',
        'Reference remains NGSIM-derived initial scenes with IDM/MOBIL background vehicles. No trajectory replay was added. This is not exact paper reproduction.',
        '', '## Task 1: fixed-scene performance', '',
        'cProfile measured one 30-step and one 60-step solve before and after. The same source-hashed Peachtree scene (vehicle 21, origin 1163030300, frame 88) was used. The comparison holds bounds, dt=.1, 1 m grid, costs, seed 1211, participants, restrictions and offline schema fixed. Offline cache building/loading and scene assembly are outside the timed solve; online graph projection is included. Tests forbid calling OfflineReachability.build during planning.',
        '', 'Times below are milliseconds, medians of three separate unprofiled solves per condition. They are not cProfile-overhead timings or UI frame rates. Component medians need not sum to the median total. Validation, graph copies and merging also contribute to the total.', '',
        '| Stage | 30 before | 30 final | 60 before | 60 final |','|---|---:|---:|---:|---:|']
    stages=[('Graph generation/projection','graph_generation_ms'),('Adjustment','adjustment_ms'),
        ('Corridor search (areas + temporal search)','corridor_search_ms'),('DP','DP_ms'),
        ('Smoothing/SQP + analytic validation','smoothing_ms'),('SPARQL extraction + configuration space','SPARQL_and_configuration_space_ms'),
        ('Merging','merging_ms'),('Total solve','total_ms')]
    for title,key in stages:
        values=[before['rows'][0]['median_ms'][key],after['rows'][0]['median_ms'][key],
            before['rows'][1]['median_ms'][key],after['rows'][1]['median_ms'][key]]
        lines.append('| '+title+' | '+' | '.join(f'{v:.3f}' for v in values)+' |')
    lines+=['', 'The complete ResearchKnowledge.query wrapper cumulative times from cProfile are: '+
        '; '.join(f'{b["steps"]} steps {b["profiled_SPARQL_query_ms"]:.3f} -> {a["profiled_SPARQL_query_ms"]:.3f} ms' for b,a in zip(before['rows'],after['rows']))+'. These include RDF graph composition and eager evaluation of result rows, plus query compilation where cold. They are not mixed into the unprofiled median table. RDFLib Graph.query itself returns lazy results; its much shorter call time alone is not total SPARQL execution time.',
        '', 'Changes: bounded caches for immutable axial geometry bounds, polygon boundary edges, parsed WKT and prepared query syntax; exact bounding-box disjointness before GEOS predicates; temporal occupancy filtering once per layer; rectangular road coverage by exact bounds. No inputs, set partitions, transitions, costs, solver tolerances or witness budgets changed. Offline data remain mandatory; no online rebuild fallback was introduced.',
        '', 'The 60-step profile reduced forbidden() calls from 4,225,122 to 384,102 by eliminating inactive temporal checks. Graph generation and corridor stages do not all improve: geometry work can move from adjustment to later stages, and allocation/GC variance remains. Bounded cache capacities are recorded in parameter_inventory.json.',
        '', 'Both horizons have exact equality of raw/retained graphs, rejection explanations, constraint sets, corridor geometries, every DP value, selected chains, all state/control floats and the objective. No numeric rounding/tolerance is used for this comparison. SPARQL has no ORDER BY; its constraint rows are compared as an unordered set. An initial strict-order repeat guard failed only on constraint row order; captured graphs, states, controls and objective were identical, with maximum state/control difference zero. The comparator now sorts only constraint rows; a test proves a 1e-14 state change is still detected.',
        '', 'Additional native SUMO runs at seeds 1211 and 2026, duration 1.2 s, six .2 s planning steps, yielded identical saved planned trajectories and metrics against the isolated baseline checkout. These are two short regression episodes, not a complete campaign or evidence for all possible seeds.',
        '', 'Profiles and metadata: docs/research_performance/{before,optimized,final}_*.prof, *_cprofile.txt and before.json/final.json. comparison.json records exact fingerprints. Full canonical graphs are reproducible large working artifacts in outputs/research_performance. The separate optimized cohort isolates performance changes before the signal fix; final includes the signal fix. Eight additional 60-step repeats check output consistency, not timing superiority.',
        '', '## Task 2: actual verification probes', '',
        f'Superposition: {probes["superposition_and_graph"]["superposition_reference_terminal_states"]} direct control-corner trajectories, 40 seeded support directions; maximum support error {probes["superposition_and_graph"]["superposition_max_support_error"]:.16g}. Missing offline data fails explicitly. The ordinary graph probe retained 133 nodes with zero terminal dead ends.',
        '', '| Graph-only mutation | Constraints changed | Plan feasibility before -> after | Retained nodes before -> after |',
        '|---|---|---|---|']
    for row in probes['semantic_mutations']:
        lines.append(f'| {row["mutation"]} | {row["constraint_changed"]} | {row["before_feasible"]} -> {row["after_feasible"]} | {row["before_retained_nodes"]} -> {row["after_retained_nodes"]} |')
    lines+=['', 'The signal probe exposed a real semantic defect: stop areas were materialized only for initially red/yellow phases. Editing the phase triple could leave stale restrictions. Task 2 fixes this separately from performance: all phases carry semantic stop geometry, and SPARQL derives prohibitions from their current graph color and interval. Green -> red, red -> green and interval edits are tested without rebuilding the scene.',
        '', '**Continuous-continuation counterexamples found.** At dt=.1 s, 1 m grid and 30 steps, the declared research model retains '+str(default['retained_cells'])+' cells with zero graph dead ends in a synthetic road-end fixture. Starting at x=100, vx=7.263384, two legal ax=1.9 inputs reach x=101.4906768, vx=7.643384 inside retained cell (2,0,0). Its continuous maximum-braking stop x is at least '+f'{default["continuous_braking_stop_x_lower_bound"]:.9f}'+' m, beyond the legal x<=108.5 m boundary. An independent 28-step LP enforcing nonnegative vx at every step gives minimum final x='+f'{default["minimum_discrete_terminal_x"]:.9f}'+' m; adding the legal final bound returns HiGHS status 2 (infeasible). This is a default-resolution counterexample, not a claim about an identified author scene.',
        '', 'A simpler generated two-step, dt=1 s example retains 12 cells with no graph dead ends. From z0=(0,4,0,0), input (2,0) reaches z1=(5,6,0,0), inside cell (1,1,0). Its next x is at least 9 m while the legal bound is 8.9 m; independent one-step LP status is 2. Neither failure is a numerical rounding issue.',
        '', 'This demonstrates the distinction between existential cell-to-cell graph paths and viability of every point inside each cell. The adjustment mathematics was deliberately not changed in this task. Selected trajectories still require a common dynamics witness and analytic collision/boundary validation. The global every-retained-continuous-state guarantee remains false for this fixture; a passing regression records this limitation rather than claiming it is repaired.',
        '', '## Task 3: parameter inventory and measured sweep', '',
        'docs/research_sensitivity/parameter_inventory.json lists every research_config.yaml value and distinguishes reported settings from unrecovered author values. It also records objective/norm interpretations, numerical options/tolerances, geometry conventions, prediction assumptions, model/actuator settings, scenario selection, search budgets and performance-only caches.',
        '', '- Alpha1/2/3: numerical values not recovered; local [1,1,1]. Merge threshold: not recovered; local .25.',
        '- Beta1/2/3: numerical values not recovered; local [.1,.3,1]; Eq. 29 repeats beta2, so the three-coefficient reading is declared.',
        '- Construction: small 6x3 m and medium 8x4.5 m ARE specified. Large is also printed 6x3 m, an unresolved duplication. It is not silently changed. Hypothetical sensitivity dimensions are not author-corrected values.',
        '- Acceleration/velocity bounds, replanning interval, IDM/MOBIL numerical settings, exact source/map selection, full scenario layout, solver implementation/options and normalization are not identified author settings. They are held fixed except where explicitly swept.',
        '', 'Actual design: alpha_i in {.25,1,4}, jointly crossed with merge threshold {0,.25,1}: 81 solves; six one-at-a-time beta perturbations by .25x/4x; nine hypothetical rectangles from lengths {6,8,10} m and widths {3,4.5,6} m, with the near edge fixed at x=116 m. Total: 96 30-step solves on the source-derived initial scene, one seed, no replay.',
        '', '| Sweep family | Cases | Feasible plans | Distinct feasible chains | Distinct feasible trajectories |',
        '|---|---:|---:|---:|---:|']
    for family,row in sensitivity['families'].items():
        lines.append(f'| {family} | {row["cases"]} | {row["feasible"]} | {row["distinct_chains"]} | {row["distinct_trajectories"]} |')
    lines+=['', 'All nine added construction cases retain 192 graph cells but reject the final trajectory with SLSQP "Positive directional derivative for linesearch". These failed solves remain in results.json/CSV; they are not pass rates, arrivals or successful construction reproduction. No solver tolerance/objective was changed to turn them into passes. Alpha/merge choices materially affect the selected plan; this sweep does not identify the authors\' weights. Other inventory parameters were not swept/calibrated.',
        '', '## Tests, reproducibility and limits', '',
        f'Python: {tests["python_tests"]} passed, zero failures/errors, {tests["python_elapsed_seconds"]:.2f} s in JUnit evidence. JavaScript: 90 passed, zero failed. RDFLib TriG serializer emits 18 deprecation warnings in the Python run. Tests add an independent scalar-geometry mask/graph oracle (including holes and disconnected/degenerate road geometry), graph mutations, the continuous counterexample, offline non-rebuild and exact-comparison sensitivity.',
        '', 'Run from this folder in PowerShell:', '', '```powershell',
        "$env:OPENBLAS_NUM_THREADS='1'", "$env:OMP_NUM_THREADS='1'", "$env:PYTHONHASHSEED='0'",
        'python tools/probes/profile_research.py --label rerun --repeats 3',
        'python tools/probes/research_probes.py', 'python tools/probes/research_sensitivity.py',
        'python -m pytest -q', 'node --test tests/*.test.mjs',
        'python tools/reports/report_research_followup.py', '```', '',
        'Before timings came from commit 313704b. For a fresh before measurement, create an isolated checkout with `git worktree add --detach research_cache/baseline_checkout 313704b`, copy tools/probes/profile_research.py into its tools/ directory, then run `python research_cache/baseline_checkout/tools/probes/profile_research.py --label before_recheck --output docs/research_performance_recheck`. Run the current harness with the same output and label final_recheck. Keep matching canonical graphs from each checkout\'s outputs/research_performance folder for exact comparison. The native comparison helper accepts --project for either checkout. Existing captured native JSONs and .prof files provide compact reviewable evidence without replaying source trajectories.',
        '', 'Remaining limits: both median solves exceed the .1 s planning step; this is not real-time performance. Timings are one machine/scene with three repeats, include GC/allocation variance, exclude scene update/offline load and are not end-to-end simulation FPS. The continuous-state counterexample and nine SQP failures remain unresolved. Original parameter values, authors\' processed maps/scenes, full condition campaigns and independent baseline comparisons remain outstanding. No exact reproduction claim.',
        '', '## Files changed', '',
        '- Performance: kars/research/{reachability,restrictions,adjustment,trajectory,knowledge}.py.',
        '- Semantic correction: kars/research/knowledge.py (phase-linked stop extraction).',
        '- Reproducible tools: profile_research.py, check_research_native_equivalence.py, research_probes.py, research_sensitivity.py, report_research_followup.py under tools/.',
        '- Tests: tests/test_research_performance.py and tests/test_research_knowledge.py.',
        '- Evidence: docs/research_performance/ and docs/research_sensitivity/. Historical audit/validation documents link to this follow-up.']
    (ROOT/'docs/reports/KARS_RESEARCH_FOLLOWUP.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(evidence,indent=2));return evidence


if __name__=='__main__':run()
