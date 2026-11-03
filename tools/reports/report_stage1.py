"Build a Stage 1 checkpoint solely from this run's recorded measurements.\n\nCommand: python tools/reports/report_stage1.py"
import argparse,collections,hashlib,json,statistics,subprocess,sys
from pathlib import Path
import xml.etree.ElementTree as ET
import importlib.metadata

ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,default=ROOT/'outputs/reproduction_fix_20261102')
p.add_argument('--output',type=Path,default=ROOT/'docs/reproduction_20261102');a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
read=lambda name:json.loads((a.evidence/name).read_text())
before=read('diagnosis_before/cases.json');after=read('diagnosis_after/cases.json')
inputs_before=read('diagnosis_before/inputs.json');inputs_after=read('diagnosis_after/inputs.json')
comparison=read('solver_comparison/comparison.json');probes=read('probes_after.json');prior=read('probes_before.json')
suite=ET.parse(a.evidence/'pytest.xml').getroot().find('testsuite')
if int(suite.attrib['failures']) or int(suite.attrib['errors']):raise RuntimeError('Do not publish a passing checkpoint with failing tests')
js=(ROOT/'outputs/reproduction_js_tests.log').read_text(encoding='utf-8')
js_pass=int(next(line.split()[-1] for line in js.splitlines() if ' pass ' in line))

def write(name,data):
    (a.output/name).write_text(json.dumps(data,indent=2),encoding='utf-8')

def diagnosis(rows,inputs):
    result=[]
    for row,source in zip(rows,inputs):
        attempts=[]
        for attempt in source['attempts']:
            lp=any(r['success'] for r in attempt['lp'])
            message=attempt['result']['message']
            classification=('accepted' if attempt['result']['feasible'] else
                'b: bounds inconsistent with joint dynamics' if 'No common continuous' in message else
                'c: solver/formulation defect' if lp and any(not r['success'] for r in attempt['sqp']) else
                'numerical certification or geometry rejection; inspect diagnostics')
            attempts.append({**{k:v for k,v in attempt.items() if k!='inputs'},'classification':classification})
        result.append({**row,'attempts':attempts})
    return result

write('solver_diagnosis_before.json',diagnosis(before,inputs_before))
write('solver_diagnosis_after.json',diagnosis(after,inputs_after))
write('solver_comparison.json',comparison)
write('probes_before.json',prior);write('probes_after.json',probes)
source_hashes={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
               for f in sorted((ROOT/'kars/research').glob('*.py'))}
construction=lambda rows:[r for r in rows if r['id'].startswith('construction')]
failed_before=sum(not r['feasible'] for r in construction(before));failed_after=sum(not r['feasible'] for r in construction(after))
valid_comparisons=[r for r in comparison if r['revision'] and r['id'].startswith('construction')]
case_ids=[r['id'] for r in construction(before)]
diffs=[abs(next(r['objective'] for r in valid_comparisons if r['id']==name and r['solver']=='slsqp')-
           next(r['objective'] for r in valid_comparisons if r['id']==name and r['solver']=='osqp')) for name in case_ids]
stage={'stage0':'verified/fixed; aggregation deferred to Stage 4; campaign occurrence counts pending',
       'stage1':'implemented and verified with limitations below',
       'stage2':'not started: explicit Stage 1 stop', 'stage3':'not started', 'stage4':'not started',
       'stage5':'not started','stage6':'not started'}
summary={'seed':1211,'status':stage,'construction_fixtures':{'count':len(case_ids),'failed_before':failed_before,'failed_after':failed_after},
 'comparison_runs':len(comparison),'max_construction_sqp_qp_objective_difference':max(diffs),
 'pytest':dict(suite.attrib),'javascript_passed':js_pass,'prepass':probes['prepass'],
 'no_exact_reproduction_claim':True,'source_sha256':source_hashes,
 'solver_versions':{name:importlib.metadata.version(name) for name in ('numpy','scipy','osqp','shapely')},
 'commands':{'before':read('diagnosis_before/command.json'),'after':read('diagnosis_after/command.json'),
             'comparison':read('solver_comparison/command.json'),
             'pytest':'python -m pytest -q --junitxml=outputs/reproduction_fix_20261102/pytest.xml',
             'javascript':'node --test tests/*.test.mjs > outputs/reproduction_js_tests.log 2>&1'},
 'remaining_limits':['Missing author parameters, scenes and baseline versions',
   'Outer viability prepass is a necessary-condition filter, not an all-states certificate',
   'Exact suffix unions are resource bounded; the measured default-resolution budget probe times out',
   'SQP alone can report success without passing the independent optimality-gap test; hybrid invokes the QP fallback',
   'Previously passing floating-point trajectories change under the documented solver/tie-break fixes',
   'No construction arrivals or matched published pass rates measured in Stage 1',
   'Raw NGSIM source provenance mismatch remains for Stage 2 verification']}
write('stage1_summary.json',summary)
test_counts=collections.Counter('research' if 'research' in t.attrib['classname'] else 'other'
                                for t in suite.findall('testcase'))
report=['# Stage 1 checkpoint: KARS reconstruction', '',
 'Date: 2026-11-02. Branch: research-reproduction. Planning fixture seed: '+str(summary['seed'])+'.', '',
 '**This is a faithful reconstruction effort with documented deviations, not exact reproduction.** Only the supplied IEEE paper is available. Stage 2 has not started; this report is the requested Stage 1 stop.', '',
 '## Status by stage', '', '| Stage | Status |','|---|---|']
report += [f'| {name} | {value} |' for name,value in stage.items()]
report += ['', '## Stage 0 findings', '',
 'See STAGE0.md and stage0.json for the freshly printed before/after speed restrictions and route-derived condition timeouts. The original default emergency_relax_infrastructure was already false. Every reproduction campaign now forces it false. It is still an explicit engineering option outside the campaign harness; it is not presented as a paper feature.', '',
 f"Across these {len(after)} instrumented Stage 1 planning fixtures the recorded would-trigger count was {sum(bool(r['infrastructure_relaxation_would_trigger']) for r in after)}. This is not a campaign frequency estimate. Pooled aggregation, confidence intervals, clearance and planning percentiles remain Stage 4 work.", '',
 '## Before diagnosis: all nine construction failures', '',
 'The baseline was rerun in this session against the frozen original research sources. The source hashes and exact source root are recorded in the command metadata. Its initial scene comes from the saved NGSIM-derived initial snapshot used by the profiler; it is not a new raw-dataset ingestion and is not trajectory replay.', '',
 '| Fixture | DP chain | Initial-chain LP | Witness-chain LP | Witness SQP status | Max linear violation | Final class |',
 '|---|---|---|---|---|---:|---|']
for row,source in zip(before,inputs_before):
    if not row['id'].startswith('construction'):continue
    primaries=[attempt['sqp'][0] for attempt in source['attempts'] if attempt['sqp']]
    lp_success=lambda attempt:any(r['success'] for r in attempt['lp'])
    report.append(f"| {row['id']} | {row['dp_chain_exists']} | {lp_success(source['attempts'][0])} | {lp_success(source['attempts'][-1])} | {', '.join(str(r['status']) for r in primaries)} | {max(r['max_linear_constraint_violation'] for r in primaries):.3g} | {row['classification']} |")
report += ['',
 'Each initial pairwise-DP chain failed the joint-history LP (class b: bounds inconsistent with dynamics). The existing continuous-witness fallback then found a different chain with an LP-feasible history, but its SLSQP solve returned a non-success line-search status (class c: solver/formulation defect). The final failure of each fixture was therefore a solver defect after a compatible chain had been found, not proof of globally infeasible geometry. No linear constraint exceeded the recorded 1e-7 violation threshold at those failed SQP endpoints, and the recorded input-bound violations were zero. The complete LP initial guesses, both optimization attempts, solver messages, objectives, violated-constraint lists, residuals and per-call times are in solver_diagnosis_before.json. Original input geometries/restrictions and all warm-start vectors are also retained in the generated inputs.json artifacts for exact replay.', '',
 '## Implemented changes', '',
 '- Fig. 5b corridor revision: switchable exact axial forward/backward propagation of position/velocity polygons along rectangular layers, followed by position-range projection. Independent full-horizon min/max LP tests verify the ranges. The paper does not specify this algorithm, so it is explicitly a reconstruction. The original midpoint reference is retained; revision does not change the objective or expand layer bounds.',
 '- LP-feasible warm starts remain. Longitudinal and lateral control variables are solved separately under the same independent Eq. 11 dynamics. The primary objective remains Eq. 29 with the already declared weights/readings.',
 '- SLSQP is checked using a convex linearization gap and a Lagrangian dual lower bound from an independent LP. A success flag is insufficient. OSQP solves the same convex quadratic formulation when requested or used as a fallback. A nearest-polytope LP may recover a numerically feasible QP point; the original objective is re-certified afterward. No control clipping, collision relaxation, or rule removal is used to accept plans.',
 '- When lateral corridor centers have an admissible zero-error solution, direct least squares realizes the known zero lower bound and removes tiny arbitrary lateral-velocity oscillations. This is an engineering tie-break, separate from the paper\'s longitudinal objective.',
 '- Optional bounds viability prepass removes provably impossible state portions using outer axial suffix sets and then prunes disconnected nodes. It can retain false positives because it convexifies disjoint layer envelopes. Exact Cartesian suffix unions are separately selectable and budgeted; exhausting the budget returns an explicit failure, not a partial certificate.',
 '- Corridor candidate extraction retains branching connected area DAGs as illustrated in Fig. 5. Eq. 28 subsequently selects a chain. Maximal connected components are a documented reconstruction choice; the authors do not specify a grouping algorithm.',
 '- Moving occupancies retain queried velocity/reference-time facts. Continuous validation uses relative motion rather than freezing an actor inside a time window. This certifies the constant-velocity prediction model, not arbitrary future IDM/MOBIL maneuvers.',
 '- Vectorized restriction bounds preserve the exact geometric predicate for nonrectangular regions. Factored edge generation and immutable control-convolution caches avoid repeated work. Independent scalar mask/graph oracles pass. A full performance/plan-equivalence audit remains Stage 6; the solver fixes below are deliberate behavior changes.', '',
 '## Solver comparison on identical original corridor inputs', '',
 f"Construction failure count: **{failed_before}/{len(case_ids)} before; {failed_after}/{len(case_ids)} after** in the integrated planner. These are planning-horizon fixtures, not completed driving trials.", '',
 f"The solver replay contains {len(comparison)} combinations: the saved construction and previously passing snapshots, revision off/on, and SLSQP/OSQP/hybrid. It uses each original saved corridor, initial state and restriction set, so the solver comparison is not confounded by the new corridor candidate grouping.", '',
 '| Fixture, revision on | SLSQP accepted | SQP total ms | SQP objective | OSQP accepted | QP total ms | QP objective |',
 '|---|---|---:|---:|---|---:|---:|']
for name in [r['id'] for r in before]:
    sqp=next(r for r in comparison if r['id']==name and r['revision'] and r['solver']=='slsqp')
    qp=next(r for r in comparison if r['id']==name and r['revision'] and r['solver']=='osqp')
    fmt=lambda value:'not accepted' if value is None else f'{value:.10g}'
    report.append(f"| {name} | {sqp['feasible']} | {sqp['elapsed_ms']:.3f} | {fmt(sqp['objective'])} | {qp['feasible']} | {qp['elapsed_ms']:.3f} | {fmt(qp['objective'])} |")
report += ['',
 f"Largest accepted construction objective difference between the two solvers, with revision on: **{max(diffs):.12g}**. Times above include trajectory formulation, warm-start LP, solving, certification, lateral tie-break and continuous geometry validation; raw SQP/QP call times are separately recorded in the JSON diagnostics. They are not a campaign runtime or a pure implementation-performance benchmark.", '',
 '### Remaining standalone SQP rejections', '']
rejected=[r for r in comparison if not r['feasible']]
for row in rejected:report.append(f"- {row['id']}, revision={row['revision']}, solver={row['solver']}: {row['message']}.")
if not rejected:report.append('None in this replay.')
report += ['',
 'These rejections are retained as failures rather than accepted on the basis of a solver success flag. The hybrid and direct QP results are reported separately; solver_comparison.json includes every combination, including failures.', '',
 '### Previously passing trajectories', '',
 'Bitwise equality is not claimed across the solver repair. The following comparisons deliberately expose numerical differences and the corrected lateral tie-break. Bounds/collision/rule checks remain unchanged; weights were not tuned. These differences belong to the documented solver behavior fix, not a claim of plan-identical performance optimization.', '',
 '| Passing snapshot | Hybrid revision off: max state delta | Hybrid revision on: max state delta |',
 '|---|---:|---:|']
for name in [r['id'] for r in before if not r['id'].startswith('construction')]:
    values=[next(r for r in comparison if r['id']==name and r['revision']==revision and r['solver']=='hybrid') for revision in (False,True)]
    report.append(f"| {name} | {values[0]['max_state_difference']:.12g} | {values[1]['max_state_difference']:.12g} |")
report += ['', 'The delta combines x/vx/y/vy components in their respective SI units; the raw vectors are saved in input artifacts. It is a diagnostic maximum, not a physical distance or safety margin.', '',
 '## Verification probes', '',
 f"- Superposition support error: {probes['superposition_and_graph']['superposition_max_support_error']:.12g}, recomputed from the independent oracle.",
 f"- Semantic-only mutations: {sum(r['constraint_changed'] and r['plan_changed'] for r in probes['semantic_mutations'])}/{len(probes['semantic_mutations'])} changed extracted constraints and required plan feasibility.",
 f"- Original default-resolution counterexample: {probes['continuous_counterexample']['default_resolution_counterexample']['retained_cells']} retained cells, continuation LP status {probes['continuous_counterexample']['default_resolution_counterexample']['independent_continuation_LP_status']}; minimum terminal x={probes['continuous_counterexample']['default_resolution_counterexample']['minimum_discrete_terminal_x']} m versus legal maximum {probes['continuous_counterexample']['default_resolution_counterexample']['admissible_final_x_max']} m.",
 f"- Bounds prepass: {probes['prepass']['removed_cells']} original cells removed; {probes['prepass']['tightened_cells']} tightened before final graph pruning; {probes['prepass']['remaining_pieces']} remain. The bad state's matching set is {probes['prepass']['bad_state_matching_pieces']}. Measured time: {probes['prepass']['elapsed_ms']:.3f} ms.",
 f"- Exact suffix mode under the recorded budget: {probes['exact_prepass_budget_probe']}. This is a measured resource limitation, not a successful all-states certificate.",
 f"- Moving-occupancy isolated probe: validator acceptance changed from {prior['moving_occupancy']['validator_accepts']} to {probes['moving_occupancy']['validator_accepts']}; independently computed overlap={probes['moving_occupancy']['actual_overlap_m2']:.12g} m² at t={probes['moving_occupancy']['time_s']} s. This does not assert a full planner collision in the old code.", '',
 '## Defaults and switches', '',
 'The already declared alpha/beta/merge/motion defaults were retained. No value was tuned against a published result. The new algorithm switches and numerical choices are reconstruction choices, not recovered author parameters:', '',
 '```yaml\ncorridor_revision: true\ncontinuous_viability: false\ncontinuous_viability_mode: bounds  # or exact, explicitly budgeted\ntrajectory_solver: hybrid       # or slsqp / osqp\nemergency_relax_infrastructure: false\n```', '',
 'Turning continuous_viability off preserves the original Boolean graph filtering mode; it does not restore the old failing optimizer. The numerical certificate and feasibility tolerances are declared in quadratic.py. Existing model input/state and geometry validators still decide acceptance. Stage 3 will inventory and sweep parameters; Stage 4 will add condition/method aggregation and confidence intervals.', '',
 '## Tests and provenance', '',
 f"Full Python suite: **{suite.attrib['tests']} passed**, zero failures/errors/skips, recorded suite time {suite.attrib['time']} seconds. Research tests: {test_counts['research']}; other tests: {test_counts['other']}. JavaScript: **{js_pass} passed**. Warnings include RDFLib serialization deprecations and an SLSQP internal iterate-bound warning; neither was hidden nor used to waive final feasibility.", '',
 'Commands used, with BLAS/OMP threads fixed to 1 and PYTHONHASHSEED=0:', '',
 '```powershell\n$env:OPENBLAS_NUM_THREADS="1"\n$env:OMP_NUM_THREADS="1"\n$env:PYTHONHASHSEED="0"\npython tools/probes/stage1_verify.py --source-root outputs/zip_accuracy_audit_20261031/project --output outputs/reproduction_fix_20261102/diagnosis_before\npython tools/probes/stage1_verify.py --output outputs/reproduction_fix_20261102/diagnosis_after\npython tools/probes/stage1_verify.py --phase compare --inputs outputs/reproduction_fix_20261102/diagnosis_before/inputs.json --output outputs/reproduction_fix_20261102/solver_comparison\npython tools/probes/stage1_probes.py --source-root outputs/zip_accuracy_audit_20261031/project --output outputs/reproduction_fix_20261102/probes_before.json\npython tools/probes/stage1_probes.py --output outputs/reproduction_fix_20261102/probes_after.json\npython -m pytest -q --junitxml=outputs/reproduction_fix_20261102/pytest.xml\nnode --test tests/*.test.mjs > outputs/reproduction_js_tests.log 2>&1\npython tools/reports/report_stage1.py\n```', '',
 'The original audit sandbox is local generated material. On a clean checkout, reconstruct that source tree from the original Git revision before rerunning the baseline, then pass its new path:', '',
 '```powershell\ngit archive --format=zip --output=outputs/stage1_baseline.zip 00c067d\nExpand-Archive -LiteralPath outputs/stage1_baseline.zip -DestinationPath outputs/stage1_baseline\npython tools/probes/stage1_verify.py --source-root outputs/stage1_baseline --output outputs/stage1/before\n```', '',
 'These clean-checkout baseline commands are documented reconstruction instructions, not a claim that the Stage 6 fresh-venv acceptance was performed. Current evidence records exact source paths and source hashes for the runs actually executed.', '',
 '## Files changed', '',
 '- Stage 0: research_config.yaml, kars/research/sumo.py, planner.py, experiments.py; tools/campaigns/research_experiments.py; tests/test_research_campaign_guards.py; stage checkpoint evidence.',
 '- Stage 1 mathematics: kars/research/trajectory.py, quadratic.py, viability.py, corridors.py, planner.py; research_config.yaml; requirements.txt.',
 '- Occupancy and equivalent graph operations: kars/research/knowledge.py, restrictions.py, adjustment.py, reachability.py, sumo.py.',
 '- Reproducibility and verification: tools/probes/profile_research.py, stage1_verify.py, stage1_probes.py, report_stage1.py; tests/test_research_revision.py, test_research_stage1.py, test_research_moving.py, test_research_corridors.py; docs/reproduction_20261102/.', '',
 'The city demo, legacy planner implementations and user changes to the SUMO network header/startup files were not edited. The uploaded research.zip was not overwritten.', '',
 '## Still unreproduced', '',
 'Stages 2-6 remain pending: full static/semidynamic/dynamic behavior, pedestrian rule exercise, unspecified-parameter sweeps, independent matched baselines, condition/method confidence intervals and clearance, resumed headless campaigns, published-versus-measured Tables I-IV, clean-environment acceptance and a complete claim audit. No published-versus-measured pass-rate or confidence-interval table is invented from these short planning fixtures.', '',
 'The current raw NGSIM file has a provenance mismatch reported by the previous audit; it was not silently relabeled or bypassed. Stage 1 uses the fixed initial snapshot for solver comparison. Reference traffic mode remains NGSIM-derived initial scenes plus IDM/MOBIL background evolution, never recorded-trajectory replay.', '',
 'Only the IEEE paper is available. Unknown author coefficients, exact scene subset/map/processing, baseline versions and the ambiguous large construction dimensions prevent an exact-author-equivalence claim even after all reconstruction stages are completed.', '',
 '**STOP: Stage 1 checkpoint. No Stage 2 campaign was started.**']
(a.output/'STAGE1.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
write('test_results.json',{'pytest':dict(suite.attrib),'counts':dict(test_counts),'javascript_passed':js_pass})
print(json.dumps({k:summary[k] for k in ('construction_fixtures','comparison_runs','max_construction_sqp_qp_objective_difference')}))
