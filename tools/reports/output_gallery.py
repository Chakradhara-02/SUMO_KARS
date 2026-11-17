"""Build the offline gallery. Command: python tools/reports/output_gallery.py."""
import base64
import html
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image, ImageDraw
from shapely import from_wkt
from shapely.geometry import Point
from shapely.affinity import translate

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "results/raw"
FIGURES = ROOT / "results/figures"
DOC = ROOT / "docs/reproduction_20261103"
METHODS = ("KARS", "RS", "ASTAR", "FRENET")


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def embedded(path, mime):
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f'<img alt="{html.escape(path.stem)}" src="data:{mime};base64,{data}">'


def trace_animation(condition):
    folder = RAW / "gallery_next" / condition / "KARS" / "10000"
    if not (folder / "ego.csv").exists():
        return ""
    ego = pd.read_csv(folder / "ego.csv")
    plans = read(folder / "plans.json", [])
    trace = list(zip(ego.x, ego.y))
    xmin, xmax = min(ego.x)-5, max(ego.x)+10
    ymin, ymax = min(ego.y)-6, max(ego.y)+6

    def project(x, y):
        return (20 + 600*(x-xmin)/(xmax-xmin), 210 - 160*(y-ymin)/(ymax-ymin))

    frames = []
    for i, t in enumerate(ego.timestamp):
        image = Image.new("RGB", (640, 240), "#f2f5f8")
        draw = ImageDraw.Draw(image)
        draw.text((16, 12), f"{condition} / KARS seed 10000 / {t:.1f} s", fill="#172938")
        current = next((p for p in reversed(plans) if p["time"] <= t + 1e-8), {})
        trajectory = current.get("trajectory")
        if trajectory:
            points = [project(x, y) for x, y in zip(trajectory["x"], trajectory["y"])
                      if xmin <= x <= xmax and ymin <= y <= ymax]
            if len(points) > 1:
                draw.line(points, fill="#63a6da", width=3)
        if i:
            draw.line([project(*p) for p in trace[:i+1]], fill="#596879", width=3)
        x, y = project(*trace[i])
        draw.ellipse((x-6, y-6, x+6, y+6), fill="#007852")
        draw.text((16, 220), "Green: measured ego   Gray: measured trail   Blue: archived plan", fill="#172938")
        frames.append(image)
    path = FIGURES / f"gallery_{condition}.gif"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=100, loop=0)
    return embedded(path, "image/gif")


def run_figure(condition):
    fig, axes = plt.subplots(2, 2, figsize=(11, 6), layout="constrained")
    available = []
    for method in METHODS:
        folder = RAW / "gallery_next" / condition / method / "10000"
        if not (folder / "ego.csv").exists():
            continue
        data = pd.read_csv(folder / "ego.csv")
        available.append(method)
        for ax, column, label in zip(axes.flat, ("speed", "acceleration", "y"),
                                      ("Speed (m/s)", "SUMO acceleration (m/s²)", "Lateral position (m)")):
            ax.plot(data.timestamp, data[column], label=method)
            ax.set(xlabel="Time (s)", ylabel=label)
        axes[1, 1].plot(data.x, data.y, label=method)
        plans = read(folder / "plans.json", [])
        if plans and method == "KARS":
            plan = plans[0]
            trajectory = plan.get("trajectory")
            if trajectory:
                axes[1, 1].plot(trajectory["x"], trajectory["y"], "--", label="First KARS plan")
            chain = set(plan["chain"])
            cells = [cell for cell in plan["raw"] if cell["id"] in chain]
            axes[1, 1].scatter([cell["x"] for cell in cells], [cell["y"] for cell in cells],
                               s=9, alpha=.35, label="Selected cell centers")
            spec = read(folder / "inputs.json", {}).get("spec", {})
            for area in spec.get("overrides", {}).get("paper_construction", []):
                x, y = area["center"]
                length, width = area["length"], area["width"]
                axes[1, 1].add_patch(plt.Rectangle((x-length/2, y-width/2), length, width,
                                                   color="tab:red", alpha=.3))
            for restriction in plan["constraints"]:
                if (restriction["category"] != "TrafficLightStopArea"
                        and "#lead" not in restriction["source"]):
                    continue
                shape = from_wkt(restriction["shape"])
                if shape.geom_type == "Polygon":
                    x, y = shape.exterior.xy
                    axes[1, 1].fill(x, y, color="tab:red", alpha=.16)
    axes[1, 1].set(xlabel="Road x (m)", ylabel="Road y (m)")
    for ax in axes.flat:
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=8)
    fig.suptitle(f"{condition} · matched seed 10000 · diagnostic window")
    path = FIGURES / f"gallery_{condition}.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    missing = ", ".join(method for method in METHODS if method not in available)
    return embedded(path, "image/png") + (f"<p>Pending traces: {missing}</p>" if missing else "")


def corridor_figure():
    folder = RAW / "gate_control_new/construction_ngsim_small/KARS/10000"
    plans = read(folder / "plans.json", [])
    if not plans:
        return "<p>Corridor archive unavailable.</p>"
    first = plans[0]
    fig, ax = plt.subplots(figsize=(10, 4), layout="constrained")
    for cell in first["continuous_corridor"]:
        shape = from_wkt(cell["wkt"])
        for part in getattr(shape, "geoms", [shape]):
            if part.geom_type == "Polygon":
                ax.fill(*part.exterior.xy, color="#3594dd", alpha=.14)
    spec = read(folder / "inputs.json")["spec"]
    for area in spec["overrides"]["paper_construction"]:
        x, y = area["center"]
        length, width = area["length"], area["width"]
        ax.add_patch(plt.Rectangle((x-length/2,y-width/2),length,width,
                                   color="tab:red", alpha=.3))
    trajectory = first["trajectory"]
    if trajectory:
        ax.plot(trajectory["x"],trajectory["y"],color="#193566",label="Selected trajectory")
        ax.legend()
    ax.set(xlabel="Road x (m)", ylabel="Road y (m)",
           title="Construction KARS · first replan · archived corridor layers and work areas")
    path = FIGURES/"construction_archived_corridor.png"
    fig.savefig(path,dpi=130)
    plt.close(fig)
    return embedded(path,"image/png")


def blocked_samples(plan, constraints):
    """Count sampled forbidden states using archived, inflated planner shapes."""
    trajectory = plan.get("trajectory")
    if not trajectory:
        return None
    count = 0
    for restriction in constraints:
        if restriction["category"] != "TrafficLightStopArea" and "#lead" not in restriction["source"]:
            continue
        region = from_wkt(restriction["shape"])
        vx, vy = restriction.get("motion") or (0, 0)
        ax, ay = restriction.get("acceleration") or (0, 0)
        for t, x, y, v in zip(*(trajectory[k] for k in ("time", "x", "y", "velocity"))):
            active = restriction.get("active")
            if active and not active[0] <= t < active[1]:
                continue
            speed = restriction.get("prohibited_velocity")
            if speed and not float(speed[0])+1e-8 < v < float(speed[1]):
                continue
            dt = t - restriction.get("reference_time", 0)
            if translate(region, vx*dt+.5*ax*dt*dt, vy*dt+.5*ay*dt*dt).covers(Point(x,y)):
                count += 1
    return count


def diagnostic():
    summaries, details = [], []
    for family, count, campaign in (("red_to_green",6,"signal_windows"),
                                     ("green_to_red",4,"signal_windows"),
                                     ("lead_braking",4,"lead_diagnostic_next")):
        for index in range(1,count+1):
            name = f"{family}_{index}"
            pair = {}
            for method in ("KARS","RS"):
                folder = RAW / campaign / name / method / "10000"
                plans = read(folder / "plans.json", [])
                speed = pd.read_csv(folder/"ego.csv")[["timestamp","speed"]].values.tolist() if (folder/"ego.csv").exists() else []
                metrics = read(folder/"metrics.json", {})
                pair[method] = {"replans":[{k:p.get(k) for k in ("time","constraints","trajectory")} for p in plans],
                                "speed":speed, "execution_deviation_samples":metrics.get("execution_deviation_samples")}
            different, different_plans, cross, total = 0, 0, 0, 0
            a_plans, b_plans = ({round(p["time"], 6):p for p in pair[m]["replans"]} for m in ("KARS","RS"))
            for t in sorted(a_plans.keys() & b_plans.keys()):
                a, b = a_plans[t], b_plans[t]
                total += 1
                signatures = [sorted(json.dumps(r,sort_keys=True) for r in p["constraints"]) for p in (a,b)]
                different += signatures[0] != signatures[1]
                different_plans += a["trajectory"] != b["trajectory"]
                cross += sum((blocked_samples(p,q["constraints"]) or 0)>0 for p,q in ((a,b),(b,a)))
            a,b = ({round(t,6):speed for t,speed in pair[m]["speed"]} for m in ("KARS","RS"))
            delta = max((abs(a[t]-b[t]) for t in a.keys() & b.keys()), default=None)
            summaries.append({"condition":name,"matched_replans":total,"different_restriction_records":different,
                              "different_plans":different_plans,
                              "cross_view_sample_violations":cross if total else None,"max_speed_delta_mps":delta,
                              "KARS tracking deviations":pair["KARS"]["execution_deviation_samples"],
                              "RS tracking deviations":pair["RS"]["execution_deviation_samples"]})
            details.append({"condition":name,"seed":10000,"methods":pair})
    (DOC/"stage5/diagnostic_next.json").write_text(json.dumps(details),encoding="utf-8")
    pd.DataFrame(summaries).to_csv(DOC/"stage5/diagnostic_summary.csv",index=False,lineterminator="\n")
    return summaries


def main():
    FIGURES.mkdir(parents=True,exist_ok=True)
    failures = read(DOC/"stage5/reference5_checkpoints.json", [])
    outcome = [{"condition":r["spec"]["condition"],"method":r["spec"]["method"],"seed":r["spec"]["seed"],
                "sim_limit":r["spec"]["duration"],"wall_seconds":r.get("wall_seconds"),"reason":r.get("error")} for r in failures]
    summaries = pd.DataFrame(diagnostic())
    tables = summaries.to_html(index=False,na_rep="not run")
    new = list((RAW/"reduced_next").rglob("checkpoint.json"))
    counts = pd.Series([read(p)["status"] for p in new], dtype=str).value_counts()
    censored = sum(read(p).get("termination") == "wall_timeout" for p in new)
    status = (f"Original full-route campaign: 12 computationally censored, four simulator errors, "
              f"{460-len(failures)} pending. Later reduced campaign: {counts.get('DONE',0)} completed, "
              f"{censored} computationally censored, {500-len(new)} pending of 500.")
    body = ["<h1>KARS output gallery</h1>",
            '<p>Research reconstruction with measured negative results. '
            '<a href="reproduction_20261103/CHECKLIST_FINAL.md">Current checklist</a> · '
            '<a href="reproduction_20261103/partB/CHECKPOINT.json">Part B checkpoint</a></p>']
    body.append("<h2>Current construction diagnosis and reconstruction sensitivity</h2>")
    for filename in ("checklist_construction_stop.png", "checklist_channel_sensitivity.png"):
        path = FIGURES/filename
        if path.exists():body.append(embedded(path,"image/png"))
    variants = read(DOC/"partA/variants_descriptive.json", {}).get("rows", [])
    if variants:
        body.append("<p>Calibration and disjoint evaluation remain separate. Raw lane-boundary crossings do not establish passing both work areas. The primary default is retained.</p>")
        body.append(pd.DataFrame(variants).to_html(index=False,na_rep="unavailable"))
    for title,relative in (("Historical route reruns", "partB/historical_results.json"),
                           ("Distance diagnostic windows (not full routes)", "partD/checklist_distance_results.json")):
        current = read(DOC/relative, {})
        rows = current.get("rows", [])
        body.append(f"<h2>{title}</h2>")
        if rows:
            body.append(pd.DataFrame([{"condition":r["spec"]["condition"],"method":r["spec"]["method"],
                "seed":r["spec"]["seed"],"status":r["status"],"termination":r.get("termination"),
                "simulated_seconds":r.get("simulated_seconds"),"wall_seconds":r.get("wall_seconds"),
                "reason":r.get("error")} for r in rows]).to_html(index=False,na_rep="unavailable"))
        else:body.append("<p>Not run or still running; no outcome is inferred.</p>")
    body.append('<p>Legacy checker misses a documented narrow speed/time boundary. The selectable conservative interval checker fails closed on unresolved modeled segments; it does not certify arbitrary physical safety. See <a href="reproduction_20261103/partD/INVESTIGATIONS.md">investigations</a> for binding fractions, native pedestrian observations, communication sensitivity and integration blockers.</p>')
    body.extend(["<h2>Historical campaigns and diagnostics</h2>",f"<p>{status}</p>"])
    if new:
        body.append(pd.DataFrame([{"condition":r["spec"]["condition"],"method":r["spec"]["method"],
                                  "status":r["status"],"sim_limit":r.get("simulated_limit_seconds"),
                                  "simulated_seconds":r.get("simulated_seconds"),"wall_seconds":r.get("wall_seconds"),
                                  "arrived":r.get("arrived"),"termination":r.get("termination"),"reason":r.get("error")}
                                 for r in (read(p) for p in new)]).to_html(index=False,na_rep="unavailable"))
    for name in ("static_80","static_60","static_30","construction_ngsim_small","red_to_green_3","green_to_red_3","lead_braking_1"):
        body.extend([f"<h2>{name}</h2>",run_figure(name)])
        if name not in ("static_80", "static_60"):
            body.append(trace_animation(name))
    body.extend(["<h2>Archived construction corridor</h2>",corridor_figure()])
    construction = read(DOC/"stage5/construction_representative.json")
    if construction:
        body.append(pd.DataFrame([{k:construction.get(k) for k in
                                   ("status","termination","simulated_seconds","wall_seconds","arrived",
                                    "inbound_lane_transitions","last_stationary_sample","error")}]).to_html(index=False))
    else:
        construction = read(DOC/"stage5/construction_prefix.json")
        if construction:
            body.append(f"<p>Censored prefix: {construction['simulated_seconds']} simulated seconds, "
                        f"{construction['inbound_lane_transitions']} inbound lane transition, "
                        "and no terminal-viable reachable set at the final stop.</p>")
    continuous = read(DOC/"stage5/continuous_signal_witness.json", {})
    for case, result in continuous.items():
        body.append(f"<p>{html.escape(case)} continuous-motion numerical check: "
                    f"{result['n_binding']} binding replans among {result['n_checkable']} checkable replans. "
                    "The checker has a documented numerical boundary limitation.</p>")
    body.extend(["<h2>Restriction diagnostics</h2>",
                 f"<p>{summaries.matched_replans.sum()} matched replans, "
                 f"{summaries.different_restriction_records.sum()} different restriction records, "
                 f"{summaries.different_plans.sum()} different selected trajectories.</p>",
                 "<p>Different records can represent equivalent geometric sets. Cross-view checks cover archived trajectory samples and event restrictions. A zero count cannot exclude contact between samples or establish the cause of execution differences.</p>",
                 tables,"<h2>Original failed slots</h2>",pd.DataFrame(outcome).to_html(index=False),
                 "<h2>Published versus measured</h2>"])
    comparison = (DOC/"stage6/COMPARISON.md").read_text(encoding="utf-8")
    for line in comparison.splitlines():
        if line.startswith("|"):
            cells = line.strip("|").split("|")
            if all(set(cell.strip()) <= set("-:") for cell in cells):
                continue
            if not body[-1].endswith("</tr>"):
                body.append("<table>")
            body.append("<tr>"+"".join(f"<td>{html.escape(c.strip())}</td>" for c in cells)+"</tr>")
        else:
            if body[-1].endswith("</tr>"):
                body.append("</table>")
            if line.strip():
                body.append(f"<p>{html.escape(line.strip('# '))}</p>")
    if body[-1].endswith("</tr>"):
        body.append("</table>")
    (ROOT/"docs/OUTPUT_GALLERY.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>KARS outputs</title>'
        '<style>body{font:16px system-ui;max-width:1150px;margin:2rem auto;padding:1rem;color:#172938}'
        'img{max-width:100%}table{border-collapse:collapse;margin:1rem 0}td,th{border:1px solid #bbc7d0;padding:.5rem;text-align:left}</style>'
        + "\n".join(body),encoding="utf-8")


if __name__ == "__main__":
    main()
