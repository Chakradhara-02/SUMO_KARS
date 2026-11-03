"""Consolidate audited validation. Command: python tools/reports/stage6_summary.py."""
import json,pstats,sys,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import record,save,commit

def main():
    out=ROOT/'docs/reproduction_20261103/stage6';load=lambda n:json.loads((out/n).read_text(encoding='utf-8'))
    eq=load('projection_equivalence.json');check=load('validation.json');retry=load('runtime_recheck.json');repair=load('synthetic_route_repair.json')
    signal=load('signal_equivalence.json')['pairs'];suite=ET.parse(out/'pytest.xml').getroot().find('testsuite').attrib
    profile=pstats.Stats(str(out/'native.prof')).stats
    def timed(file,func):return sum(v[3] for k,v in profile.items() if k[0].endswith(file) and k[2]==func)
    native=timed('sumo.py','run_research');sparql=timed('knowledge.py','restrictions')
    text='# Stage 6: comparison, performance and audit\n\n[Published-versus-measured tables and figures](COMPARISON.md) preserve unavailable results. [Claim audit](CLAIM_AUDIT.md) distinguishes current evidence from historical results. No exact reproduction claim.\n\n'
    text+=f"All {sum(r['matched_routes'] for r in signal)}/{len(signal)} signal pairs share route hashes. {sum(r['max_speed_delta']==0 and r['max_x_delta']==0 for r in signal)} have exactly identical executed x/speed arrays; largest speed difference is {max(r['max_speed_delta'] for r in signal):.9g} m/s. These short runs are not full-route outcomes.\n\n"
    text+=f"Native cProfile: the short full-horizon diagnostic spent {sparql:.6g} s cumulatively in restriction extraction within {native:.6g} s in the native adapter. Times include profiler overhead and concurrent load and are not additive across nested calls. The standalone 30/60-step profiles, commands and stage splits are in `reprofile.json` and the profile text. The loaded 60-step construction fixture exhausted its continuous-witness budget; it is recorded as a failure.\n\n"
    text+='The optimized path caches immutable axial translations/clips using exact floating keys and skips geometry calls for empty bounding-box masks. The frozen source comparison checks ordered raw WKB geometry, time/edge records, restrictions, DP and accepted controls. No collision, feasibility or rule check was relaxed.\n\n| Steps | Exact equality | Warm projection before / after (ms) | Warm adjustment before / after (ms) |\n|---|---|---|---|\n'
    for c in eq['cases']:
        a,b=(next(r['stages'] for r in c['records'] if r['mode']==mode and r['repeat']==1) for mode in ('before','after'))
        text+=f"| {c['steps']} | {c['exact']} | {a['graph_generation_ms']:.4f} / {b['graph_generation_ms']:.4f} | {a['adjustment_ms']:.4f} / {b['adjustment_ms']:.4f} |\n"
    text+='\nCold measurements are in the JSON. Mixed timings do not support a blanket speedup or a real-time claim.\n\n'
    after=retry['after'];text+=f"Same frozen timed-out KARS scene, one-worker recheck with the original deadline: **{after['status']}**, {after['wall_seconds']:.6g} wall seconds, last progress `{retry['last_progress']}`. This is separate from the original denominator.\n\n"
    text+=f"Synthetic startup repair: before `{repair['before_error']}` due duplicate legacy placeholder IDs; after **{repair['result']['status']}** in the same shortened scene. Ego dimensions now use an ego-only type. The initial conditions of the prior NGSIM runs are unchanged.\n\n"
    text+=f"Fresh pinned Python environment: **{suite['tests']} tests**, {suite['failures']} failures, {suite['errors']} errors. Reduced native command pass: {check['fresh_native_reduced_passed']}. JavaScript output is adjacent. The full Python suite is also the pre-organization baseline; the city demo receives its own before/after check. External SUMO is retained and identified by the run manifest.\n\n"
    text+='Published table values and the supplied PDF digest are recorded separately from local estimates. All settings used in the comparisons were frozen; geometry caching and the startup repair do not tune the published outcomes.\n'
    (out/'STAGE6.md').write_text(text,encoding='utf-8');record('stage6/report','DONE','python tools/reports/stage6_summary.py',str(out/'STAGE6.md'))

if __name__=='__main__':main()
