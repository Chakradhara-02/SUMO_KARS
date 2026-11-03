'Reproduce the 31-equation traceability guide and numerical/semantic probes.\n\nCommand: python tools/probes/audit_formula_usage.py'
import argparse,inspect,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from shapely.geometry import box,LineString
from kars.research import dynamics as d,reachability as r,knowledge as k,restrictions as q
from kars.research import adjustment as a,corridors as c,costs,search,trajectory as t,metrics
from kars.research.ontology_validation import validate_instances
from kars.research.sumo import prepare_offline
from kars.simulation import run_simulation
from tools.probes.validate_reproduction import validate
from tools.probes.research_probes import continuous_probe


def semantic_example():
    g=k.ResearchKnowledge()
    g.add_lane_slice('a',box(0,-2,20,0),2,'lane_a');g.add_lane_slice('b',box(0,0,20,2),2,'lane_b')
    g.connect_lanes('lane_a','lane_b','hasLeftLane')
    g.add_lane_marking('middle',LineString([(0,0),(20,0)]),['a','b'])
    g.add_walkway('wa',box(0,-4,20,-2),'lane_a');g.add_walkway('wb',box(0,2,20,4),'lane_b')
    g.add_crossing('crossing',box(8,-2,9,2),['wa','wb'],speed_limit=5)
    g.add_intersection('junction',['lane_a','lane_b'],'light')
    g.add_signal('light',box(10,-2,10.1,2),'r',[(0,2,'r'),(2,4,'G')])
    g.add_stop_area('stop',box(3,-2,3.1,2));g.add_stop_area('yield',box(5,-2,5.1,2),'YieldStopArea')
    g.add_obstacle('works',box(30,-2,35,2));g.add_obstacle('accident',box(40,-2,45,2),category='accident')
    g.add_vehicle('ego',d.PointState(0,4,-1,0),5,1.8,0,.2,ego=True)
    g.add_vehicle('car',d.PointState(50,4,-1,0),5,1.8,6,.2)
    return g


def reference(obj):
    if isinstance(obj,property):obj=obj.fget
    if hasattr(obj,'func'):obj=obj.func
    path=Path(inspect.getsourcefile(obj)).resolve().relative_to(ROOT)
    return f'{path.as_posix()}:{obj.__qualname__}:{inspect.getsourcelines(obj)[1]}'


def ledger():
    K=k.ResearchKnowledge;entries=[]
    def add(eq,name,status,where,detail):entries.append({'equation':eq,'meaning':name,'use':status,'code':reference(where),'scope':detail})
    add(1,'Vehicle position and speed','NATIVE',K.add_vehicle,'Observed vehicles including ego have typed Position/Speed. Predicted occupancy is a separate class, not an incomplete Vehicle.')
    add(2,'Lane connectivity union','NATIVE',K.connect_lanes,'SUMO next/previous and left/right lane links; union requires at least one relationship, not all four.')
    add(3,'Lane slice, width and marking','NATIVE',K.add_lane_slice,'Explicit inverse slice relation and real width; map-inferred boundary marking has unknown paint type and is not treated as solid.')
    add(4,'Stop-area subclasses','NATIVE + CONDITIONAL',K.add_stop_area,'Signals are used natively. StopSign/Yield APIs and release tests work; current map has no such signs. Clearance/dwell policy is not specified by this class union.')
    add(5,'Walkway adjacency','API / NOT IN DEFAULT MAP',K.add_walkway,'Typed lane relationship and spatial prohibition tested. No walkway geometry exists in supplied road.net.xml; native sidewalks are not invented.')
    add(6,'At most two walkway links','NATIVE + CONDITIONAL',K.add_crossing,'Existing synthetic crosswalk advisory is a PedCrossing. Two-endpoint examples and incremental cardinality rejection tested; native endpoints unknown, zero asserted. The formula says <=2, not exactly 2.')
    add(7,'Intersection lane/controller','NATIVE',K.add_intersection,'Known SUMO junction, incoming lanes and controller links are loaded.')
    add(8,'Typed signal color relations','NATIVE',K.add_signal,'Current/future values are TrafficLightColor resources. Phase color/time changes affect SPARQL restrictions. Legacy literal phase edits remain accepted for compatibility.')
    add(9,'Construction/accident nominal','NATIVE WHEN PRESENT',K.add_obstacle,'hasType links named resources, not strings; blockage type also drives the operational category.')
    add(10,'Integer source speed limit','NATIVE / DIAGNOSTIC',K.add_speed_zone,'Integer legal source values retain explicit m/s or km/h units and convert to SI. Unknown fractional-SI source stays exact and is flagged, never rounded to make the axiom pass.')
    add(11,'Four-state A/B transition','NATIVE',d.PointMassModel.step,'z=(x,vx,y,vy), u=(ax,ay), exact zero-order-hold A/B; independent ODE checks. SUMO tracking is distinct from this prediction model.')
    add(12,'Velocity intervals','NATIVE',d.StateBounds.contains,'Enforced during online projection and trajectory solve; do not clip zero-state offline sets before Eq. 15.')
    add(13,'Acceleration intervals','NATIVE',d.InputBounds.contains,'Independent longitudinal/lateral control bounds in reachability and the joint trajectory solve.')
    add(14,'Initial-set reachable family','NATIVE SINGLETON + BOX API',r.InputEffectSet.project_initial_box,'Native observations use P={z0}. Box-P API is exact for discrete Eq. 11 with per-step constant inputs, tested against 256 corners. Arbitrary intra-step controls, nonconvex P and uncertain-root graph control are not implemented.')
    add(15,'Free evolution plus input set','NATIVE',r.OfflineReachability.project,'Translate cached zero-state polygons by free evolution. input_effect/project_initial_box provide independent zonotope support checks; no online offline-set rebuild.')
    add(16,'Offline position projection','NATIVE',r._partition,'Whole offline axial hull position extents select the grid strips; velocity is retained for subsequent propagation.')
    add(17,'Offline forward recursion','NATIVE',r.advance_axis,'Propagate position AND velocity with A/B. Interpreting Pk as position only and discarding velocity would violate Eq. 11; full-state reading is explicit.')
    add(18,'Sub-RS position extraction','NATIVE',r.SubReachableSet.position,'Four-state cells expose spatial Point/LineString/rectangle projections used by restriction and corridor operations.')
    add(19,'Stored pairwise T','NATIVE / CELL ABSTRACTION',r._axis_offline,'Axial polygon image-intersection relations form factored 4D T; cache is required. Pairwise links are existential, not compatible-history certificates.')
    for eq,name in [(20,'Spatial prohibition'),(21,'Spatial + speed prohibition'),(22,'Spatial + time prohibition'),(23,'Spatial + time + speed prohibition')]:
        add(eq,name,'NATIVE',q.forbidden,'Geometric intersection, prohibited speed intervals and active time membership; cap is legal at its exact value, temporal intervals are half-open. Conservative whole-cell rejection is declared.')
    add(24,'Boolean mask filtering','NATIVE',a.adjust_reachable_set,'Explicit per-kind masks: r AND NOT(OR prohibitions).')
    add(25,'Boolean T propagation','NATIVE / GRAPH ONLY',a.adjust_reachable_set,'Sparse Boolean forward propagation and backward terminal graph viability. The confirmed continuous-state counterexample is NOT fixed by these graph operations.')
    add(26,'Sum of physical areas','NATIVE',c.DrivingCorridor.score,'Sum actual 2D areas of the candidate corridor components, not sample counts. Candidate extraction uses temporal component chains; not every possible branching union is enumerated.')
    add(27,'Three-term sub-corridor cost','NATIVE / DECLARED READING',costs.cost_terms,'f1 centroid distance to centreline; f2 cell longitudinal span / whole-layer span (not route progress); f3 Euclidean velocity-centroid difference. Author alpha/norm choices are unrecovered.')
    add(28,'Minimum accumulated DP cost','NATIVE',search.dynamic_programming,'Exact DAG recurrence on supplied graph, checked against exhaustive cases. Joint-prefix refinement is additional and resource-budgeted, not an unrestricted global proof.')
    add(29,'Quadratic position objective','NATIVE / TWO READINGS',t.optimize_trajectory,'three_weights uses beta3 for reference (prose); printed_beta2 uses beta2 twice literally. Config selects the reading explicitly. U/J interpreted as vectors with sums of squares; weights and exact author solver are unknown.')
    add(30,'Second position difference / dt^2','NATIVE',t.finite_differences,'Used in the SQP affine-control form; cubic-position and independently calculated objective tests verify scaling.')
    add(31,'Third position difference / dt^3','NATIVE',t.finite_differences,'Uses p[k-3], documenting the printed index inconsistency. This is planned-position jerk, distinct from measured acceleration-difference jerk in metrics.')
    assert [e['equation'] for e in entries]==list(range(1,32));return entries


def box_probe():
    model=d.PointMassModel(.2);lo=np.array([0,4,-1,-.5]);hi=np.array([1,5,1,.5])
    projected=r.input_effect(model,2).project_initial_box(model,lo,hi,2)
    A=np.array([[1,.2,0,0],[0,1,0,0],[0,0,1,.2],[0,0,0,1]])
    B=np.array([[.02,0],[.2,0],[0,.02],[0,.2]]);direct=[]
    U=list(itertools.product([-4,2],[-2,2]))
    for mask in itertools.product([0,1],repeat=4):
        initial=np.where(mask,hi,lo)
        for u,v in itertools.product(U,repeat=2):direct.append(A@(A@initial+B@u)+B@v)
    error=max(abs(projected.support(v)-np.max(np.asarray(direct)@v)) for v in np.random.default_rng(31).normal(size=(40,4)))
    assert error<1e-10
    return {'direct_initial_and_control_corners':len(direct),'support_directions':40,'max_support_error':error}


def run(output,native=False,scene=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    example=validate_instances(semantic_example());assert example['valid'] and all(example['instance_counts_by_equation'].values())
    objective={reading:t.position_objective([0,1,4,9],[0]*4,1,t.TrajectoryWeights(1,2,5,reading))
               for reading in ['three_weights','printed_beta2']}
    assert objective=={'three_weights':498.,'printed_beta2':204.}
    result={'equations':ledger(),'complete_example_ontology':example,'box_P_probe':box_probe(),
        'numerical_probes':validate(),'continuous_viability':continuous_probe(),
        'Eq29_hand_costs':objective,'sample_metric_example':metrics.sample_metrics([2,4,6],[1,-2,2],[0,.2,.5]),
        'success_rate_example_percent':metrics.success_rate([1,1,0]),'native_runs':[],
        'scope':'research algorithm and explicitly labeled APIs only; city/legacy algorithms are different',
        'exact_paper_reproduction':False}
    if native:
        for reading in ['three_weights','printed_beta2']:
            overrides={'steps':6,'dt':.2,'grid':.25,'trajectory_objective_reading':reading}
            if scene is not None:overrides['ngsim_scene_dir']=str(Path(scene).resolve())
            cache=prepare_offline(output/'native_offline.json',overrides)
            folder=output/reading
            observed=run_simulation('static','research',seed=1211,duration=.6,output=folder,make_plots=False,
                config_overrides={'research_cache':str(cache),'research_overrides':overrides})
            ontology=json.loads((folder/'ontology_instances.json').read_text())
            assert ontology['valid'] and observed['planner_feasible_fraction']>0
            result['native_runs'].append({'reading':reading,'metrics':observed,'ontology':ontology})
    (output/'equations.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    lines=['# Which paper equations does this implementation use?', '',
        'Scope: the experimental **research** algorithm on research-reproduction. City/legacy `kars`, `rs` and `astar` have different models; this table does not certify them. Select `--algorithm research` to execute this pipeline.', '',
        '**Before this fix: not all 31 equations were fully wired.** Most numerical equations already ran, but several ontology classes had incomplete instance relationships, only the prose reading of Eq. 29 was available, initial-set support was singleton-only, and trial success percentages were not aggregated. The changes below address those executable gaps without fabricating missing map data or author parameters.', '',
        'NATIVE means the research pipeline executes the formula when the corresponding observation/rule exists. API means implemented and tested but not used in the default map/controller mode. DECLARED READING means the paper leaves an ambiguity; it is not an exact-author-equivalence claim.', '',
        '| Eq. | Meaning | Actual use | Executable code: function: line | Scope / remaining difference |',
        '|---|---|---|---|---|']
    for item in result['equations']:
        lines.append('| '+str(item['equation'])+' | '+item['meaning']+' | '+item['use']+' | `'+item['code']+'` | '+item['scope']+' |')
    lines+=['', '## What was fixed', '',
        '- Eq. 1: observed actors, including ego, have typed position/speed facts. Forecast rectangles are VehicleOccupancy objects, so they no longer falsely assert incomplete Vehicle definitions.',
        '- Eq. 2-3: map lane connectivity and inverse slice/width/marking relationships are constructed. Inferred boundary metadata is labeled unknown paint type and creates no solid-line prohibition.',
        '- Eq. 4-6: stop/yield areas, walkway adjacency, crosswalk endpoint cardinality and crosswalk speed-zone links have executable APIs. Stop/yield clearance is explicit input; no undocumented yield-gap or dwell-time policy is invented. Current road map has no walkway or stop/yield sign geometry to load natively.',
        '- Eq. 7-9: intersection/controller links, typed current/future colors and nominal Construction/Accident resources now match the supported definitions. These are scene facts, not just class-name declarations.',
        '- Eq. 10: 80 km/h is stored as integer 80 with unit km/h, then converted to 22.222... m/s for motion. A fractional SI limit without a known integer source remains exact and is reported by the instance validator, never rounded.',
        '- Eq. 14: exact zonotope support for a four-state initial box P was added. Native control still uses the measured singleton, so arbitrary uncertain-root/nonconvex-set graph control is not claimed.',
        '- Eq. 29: `trajectory_objective_reading: three_weights` is the declared default; `printed_beta2` executes the literal repeated-beta2 expression. Neither option recovers the authors\' unknown numeric weights. Eq. 31 uses the conventional p[k-3] index explicitly.',
        '- Unnumbered metrics: mean speed, acceleration RMS and peak measured jerk now have one tested implementation, using actual observation timestamps. Experiment aggregation emits actual-trial success percentages and excludes blocked conditions from denominators.',
        '', '## Formula-to-code meaning in plain language', '',
        '1-10 define the objects/relationships and supported validation rules, rather than computing a path. The OWL declarations are loaded, builders create explicit witnesses, and SPARQL derives supported prohibitions. `ontology_validation.validate_instances` is a closed-world check of those witnesses, **not a general OWL-DL inference engine**. Zero observed instances means not applicable/unknown, not proof that the corresponding real-world infrastructure does not exist.', '',
        '11-13 say how acceleration changes x/vx/y/vy and what inputs/speeds are permitted. 14-19 construct possible future states from those inputs and the initial condition. Propagation retains velocity; literally throwing velocity away at Qp would contradict Eq. 11. 20-25 remove rule-violating cells and propagate Boolean graph availability. 26 ranks physical space; 27-28 choose a low-cost connected cell chain; 29-31 optimize positions inside its geometric bounds using acceleration, jerk and reference error.', '',
        'The objective actually evaluated is `beta1*sum(D2(p)^2) + beta2*sum(D3(p)^2) + beta_reference*sum((p-pm)^2)`, where D2 divides by dt^2 and D3 divides by dt^3. beta_reference is beta3 in prose mode or beta2 in printed mode. The additional lateral tie-break holds longitudinal controls fixed. All coefficients are reconstruction inputs, not recovered author values.', '',
        'Speed limits and signal constraints are prohibited sets (e.g. speed > cap); the exact cap is legal. Position/velocity projection and conservative grid rejection are abstractions. The Eq. 25 backward graph test does **not** prove continuous viability of every point in a cell: the previously identified 467-cell default-resolution counterexample remains. Selected trajectories still receive joint dynamics and continuous-segment validation.', '',
        '## Executed checks', '',
        f'- All 10 ontology definitions have nonempty valid explicit instances in the constructed example: {example["instance_counts_by_equation"]}. This is a verification example, not a claimed author map.',
        f'- Eq. 14 box-P oracle: {result["box_P_probe"]["direct_initial_and_control_corners"]} independently enumerated initial/control corners, 40 support directions; max error {result["box_P_probe"]["max_support_error"]:.16g}.',
        f'- Eq. 15 singleton superposition error: {result["numerical_probes"]["superposition_max_support_error"]:.16g}.',
        '- Eq. 27 hand case: (f1,f2,f3)=(3,.25,1), alpha=(2,4,3), cost=10. Eq. 28 tests compare DP to exhaustive feasible small-graph chains.',
        '- Eq. 29 hand case p=(0,1,4,9), dt=1, pm=0, beta=(1,2,5): prose cost=498; printed-beta2 cost=204. Both optimizer readings are tested and recorded in native manifests.',
        '- Eq. 30-31 independent cubic polynomial: second differences give analytic 6t, third differences give constant 6. Unknown author weights and typo interpretation remain explicit.',
        '- Metrics example v=(2,4,6), a=(1,-2,2), t=(0,.2,.5): mean=4, RMS=sqrt(3), peak measured jerk=15. Success flags (1,1,0) give 66.666...%; blocked-only/no-trial denominator is undefined (null), not a fabricated 0%.',
        '', 'Full test results are in docs/formula_verification/pytest.xml. Numerical results, actual native mode runs and precise source references are in docs/formula_verification/equations.json. Each native run additionally saves ontology_instances.json; its per-equation counts show what was actually observed. Native checks use short six-step .2 s fixtures, not the paper\'s full campaigns.', '',
        '## What remains unused, conditional or unverified', '',
        '- No full OWL-DL classifier, arbitrary nonconvex initial-set engine, or uncertain-root closed-loop controller is implemented. Reachability uses discrete Eq. 11 with zero-order-hold control; it does not claim all arbitrary intra-step continuous input functions in the most general reading of Eq. 14.',
        '- The supplied default road has no known walkway geometries or stop/yield signs; those rules have tested APIs rather than invented native objects. Crosswalk endpoints are unobserved; Eq. 6 permits zero asserted endpoints.',
        '- Alpha/beta author values, merge threshold, exact initial scenes/maps and the duplicated large construction dimension remain unresolved. Existing baseline/campaign limitations and SQP failure evidence are not erased by adding formula support.',
        '- Global continuous viability of every retained state is still false in the recorded counterexample. Real-time performance and independent baseline/paper-table agreement remain unverified.',
        '- Previous performance/equivalence measurements are snapshots of commit e1de06f; new semantic facts, unit handling and metric timestamp corrections are a subsequent formula-correction checkpoint.',
        '', '## Run it', '', '```powershell',
        'python main.py setup --algorithm research',
        'python main.py run --scenario static --algorithm research --duration 2 --no-plots',
        'python tools/probes/audit_formula_usage.py --native --scene outputs/ngsim_multivehicle/selected_window',
        'python -m pytest -q', '```', '',
        'Omit --scene if the locally extracted NGSIM window is unavailable; that produces a labeled synthetic native fixture. The reference dataset mode remains NGSIM-derived initial scenes with IDM/MOBIL background vehicles, never trajectory replay.', '',
        'Source: supplied Chen et al. paper, DOI 10.1109/JIOT.2025.3613790, and the user\'s 1-31 formula list. Descriptions above are implementation analysis; code/tests, not class-name presence alone, support the stated use.']
    (ROOT/'docs/reports/KARS_FORMULA_USAGE.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'equation_entries':len(result['equations']),'ontology_example_valid':example['valid'],
        'box_P_probe':result['box_P_probe'],'native_runs':len(result['native_runs']),'report':'docs/reports/KARS_FORMULA_USAGE.md'},indent=2))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'docs/formula_verification')
    parser.add_argument('--native',action='store_true');parser.add_argument('--scene',type=Path)
    args=parser.parse_args();run(args.output,args.native,args.scene)
