# Parameter inventory

Generated from the current code/configuration in this run. Paper source claims are provisional until the Stage 6 PDF cross-check. Author values are not recovered.

| Parameter | Current value | Source classification | Note |
|---|---|---|---|
| dt | `0.1` | paper | 0.1 s in reported static setup; dynamic 60 steps |
| steps | `30` | paper | 30 static/semi-dynamic, 60 dynamic |
| grid | `1.0` | paper | Reported 1 m squares; centred origin is an engineering choice |
| acceleration_lower | `[-4.0, -2.0]` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| acceleration_upper | `[2.0, 2.0]` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| velocity_lower | `[0.0, -3.0]` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| velocity_upper | `[22.2222222222, 3.0]` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| alpha | `[1.0, 1.0, 1.0]` | reconstruction/default | Eq. 27 gives symbols; no numerical alpha1/alpha2/alpha3 recovered |
| beta | `[0.1, 0.3, 1.0]` | reconstruction/default | Eq. 29/prose beta1-3; repeated beta2 is ambiguous; no numerical values recovered |
| trajectory_objective_reading | `three_weights` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| merge_threshold | `0.25` | reconstruction/default | Threshold mentioned in IV-B; numerical value not recovered |
| replan_seconds | `1.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| road_speed_limit | `16.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| corridor_revision | `True` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| continuous_viability | `False` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| continuous_viability_mode | `bounds` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| trajectory_solver | `osqp` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| paper_consistent_actuation | `False` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| emergency_relax_infrastructure | `False` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| background_model | `IDM_MOBIL` | paper | IDM/MOBIL explicitly named by the paper |
| idm.desired_speed | `16.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| idm.time_headway | `1.5` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| idm.minimum_gap | `2.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| idm.acceleration | `1.5` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| idm.comfortable_braking | `2.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| idm.exponent | `4.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| mobil.politeness | `0.3` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| mobil.threshold | `0.2` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| mobil.safe_braking | `4.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |
| mobil.cooldown | `3.0` | reconstruction/default | Current reconstruction setting; not an identified author parameter. No author calibration claimed. |

## Ambiguities and fixed choices

{
  "scope": "Every current research_config.yaml setting plus fixed reconstruction choices below; not a claim that every possible experimental parameter is known.",
  "construction_geometry": {
    "small": {
      "published_m": [
        6,
        3
      ],
      "status": "SPECIFIED"
    },
    "medium": {
      "published_m": [
        8,
        4.5
      ],
      "status": "SPECIFIED"
    },
    "large": {
      "published_m": [
        6,
        3
      ],
      "status": "AMBIGUOUS_DUPLICATION_OF_SMALL"
    },
    "note": "Do not silently correct Table I. Sensitivity dimensions are hypotheses, not recovered large-area dimensions."
  },
  "unrecovered_fixed_choices": {
    "f1_center": "distance of spatial centroid to road centreline",
    "f2_extent": "positive longitudinal extent ratio; no extra normalization",
    "f3_velocity_norm": "Euclidean absolute difference of axial polygon velocity centroids",
    "cost_unit_normalization": "SI values directly combined; author scaling unknown",
    "objective_typo_interpretation": "three independent beta weights; conventional third position difference",
    "lateral_tie_break": "minimise squared corridor-centre deviation while holding longitudinal controls fixed",
    "SQP_solver": "SciPy SLSQP; paper names SQP but not this software",
    "SQP_primary_options": {
      "maxiter": 1000,
      "ftol": 1e-13,
      "scale": "max(1,max(abs(H))/1000)"
    },
    "SQP_lateral_options": {
      "maxiter": 500,
      "ftol": 1e-13
    },
    "numerical_tolerances": "final residual 1e-7; corridor buffer 1e-8; geometry/transition and predicate epsilons in source, not author tolerances",
    "grid_alignment": "cell centres at integer multiples of grid",
    "geometry_connectivity": "topological touching, including corner contacts",
    "configuration_space": "front-bumper reference, conservative axis-aligned bounding-box inflation",
    "participant_forecast": "constant velocity occupancies with +/- half-dt active interval",
    "prediction_uncertainty": "no calibrated uncertainty margin",
    "witness_search_budget": {
      "labels": 50000,
      "seconds": 20
    },
    "background_actuator": "TraCI speed/sublane requests plus SUMO independent safety; acceleration command floor -8 m/s2",
    "map_geometry": "three reconstructed 3.2 m lanes; exact author map/layout not recovered",
    "scenario_details": "crosswalk/stop/zone/marking geometry, lead initial gap and deceleration profile, full signal schedules and construction layout not recovered",
    "source_scene_selection": "Peachtree origin 1163030300, vehicle 21, start frame 88, 31 frames; not identified author subset",
    "coordinate_transform": "straight tangent inferred from selected source window; initial SUMO lateral speed zero",
    "seeds_and_trial_initialization": "local seeds declared; author per-trial seeds/initial conditions not recovered",
    "independent_baselines": "author code revision/configuration and matched scenario adapters not recovered"
  },
  "small_numerical_literals_from_current_source": [
    {
      "file": "kars\\research\\adjustment.py",
      "line": 52,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\costs.py",
      "line": 34,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\costs.py",
      "line": 59,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\costs.py",
      "line": 59,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\dynamics.py",
      "line": 49,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\dynamics.py",
      "line": 67,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\dynamics.py",
      "line": 139,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\intent.py",
      "line": 34,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\knowledge.py",
      "line": 145,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\knowledge.py",
      "line": 145,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\ngsim.py",
      "line": 178,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 18,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 70,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 58,
      "value": 1e-06
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 74,
      "value": 1e-11
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 74,
      "value": 1e-11
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 75,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 21,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 21,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 41,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 41,
      "value": 5e-11
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 30,
      "value": 1e-11
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 92,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\quadratic.py",
      "line": 92,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 92,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 148,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 150,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 146,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 146,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 141,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 141,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 117,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 115,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 115,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 115,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\reachability.py",
      "line": 115,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\restrictions.py",
      "line": 10,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\restrictions.py",
      "line": 18,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\restrictions.py",
      "line": 29,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\search.py",
      "line": 98,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\search.py",
      "line": 37,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\sumo.py",
      "line": 380,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\traffic_models.py",
      "line": 93,
      "value": 1e-06
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 75,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 210,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 76,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 251,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 79,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 215,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 215,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 288,
      "value": 1e-07
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 81,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 81,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 114,
      "value": 1e-12
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 252,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 253,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 175,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 175,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 175,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 175,
      "value": 1e-09
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 268,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 268,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 278,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\trajectory.py",
      "line": 125,
      "value": 1e-08
    },
    {
      "file": "kars\\research\\viability.py",
      "line": 89,
      "value": 1e-10
    },
    {
      "file": "kars\\research\\viability.py",
      "line": 154,
      "value": 1e-10
    }
  ],
  "performance_only_cache_limits": {
    "geometry_bounds": 8192,
    "boundary_edges": 2048,
    "WKT_parse": 2048,
    "prepared_SPARQL": 32
  },
  "sweep_scope": "81 joint alpha/merge cases, six beta perturbations, nine hypothetical construction rectangles; other inventory settings held fixed, not calibrated",
  "exact_paper_reproduction": false,
  "additional_choices": {
    "actuation_alignment": "switchable ego maxSpeedLat/lcAccelLat equal model bounds; SUMO safety unchanged",
    "sublane_resolution": ".2 m default retained",
    "braking_protocol": "reconstructed onset/deceleration/duration KG message",
    "RS_view": "current signal held, no schedules or intent",
    "inflation": "front-bumper x upper +length, lateral +/- width/2, zero extra uncertainty",
    "both_beta_readings": "three_weights: beta1 accel + beta2 jerk + beta3 reference; printed_beta2 uses beta2 for reference"
  }
}

## Queried road and crosswalk constants

- `default_crosswalk`: 5.0 m/s, effective local default, **not** recovered author value.
- `default_downstream_zone`: 8.0 m/s, effective local default, **not** recovered author value.
- `default_road`: 16.0 m/s, effective local default, **not** recovered author value.
- The scenario-dependent paper-mode posted limits are 80/60/30 km/h. The local approach cap equals the scenario cap; that equality does not recover the authors' initial speeds or maps.
- The exact local source-scene selection, dataset hash and code commit are in `additional_parameter_provenance.json`.
