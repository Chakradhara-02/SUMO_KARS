# Stage 3: unspecified parameters and held-out sensitivity

All results were measured in this run. The ledger pre-registers candidate values, selection rule and disjoint scene splits before measurements. See PARAMETERS.md/inventory.json for paper/reconstruction/default sources, both Eq.29 readings, ambiguous sizes, motion/traffic/forecast and numerical choices.

Measured 96 settings, each on seeds 9101/9102 and first-obstacle centers 132/136 m. Calibration rank: highest validated finite-horizon feasibility count, then lowest mean planned longitudinal acceleration RMS, then lexical config JSON. No published number appears in the criterion. This is plan-only calibration, not an estimate of strict arrival success. Selected configuration (tuned):

```json
{
  "alpha": [
    1.0,
    1.0,
    2.0
  ],
  "beta": [
    0.2,
    0.3,
    1.0
  ],
  "merge_threshold": 0.0,
  "trajectory_objective_reading": "printed_beta2"
}
```

The following EVALUATION scenes were never used for selection: seeds 9201/9202, centers 130/138 m. Default and calibrated settings are evaluated once each.

| Setting | Seed | Center | Valid trajectory | Planned ax RMS | Terminal [x,vx,y,vy] |
|---|---:|---:|---|---:|---|
| untuned_default | 9201 | 130.0 | True | 1.682696961974872 | [122.80639403233509, 5.68903489042939, -9.0, 1.0608058608058613] |
| untuned_default | 9202 | 138.0 | True | 0.9595564274132828 | [124.22652125525318, 7.118535249620349, -9.290049710926692, 0.8040584643351174] |
| calibrated | 9201 | 130.0 | True | 0.17781047651601642 | [120.7008490449201, 6.915451209117792, -9.0, 1.2908439897698207] |
| calibrated | 9202 | 138.0 | True | 0.1778104764850224 | [122.87986424492051, 7.6417896091154445, -9.0, 1.1126984126984139] |

## Construction dimension readings

| Dimensions (m) | Valid trajectory | Planned ax RMS |
|---|---|---:|
| [6.0, 3.0] | True | 1.682696961974872 |
| [8.0, 4.5] | True | 1.682696961974872 |
| [10.0, 4.5] | True | 1.682696961974872 |
| [12.0, 3.0] | True | 1.682696961974872 |

The 10x4.5 and 12x3 readings are hypotheses. Neither is designated the paper's large size. Table I's repeated 6x3 entry is preserved as ambiguous. All finite-horizon feasibility results are distinct from closed-loop success; campaign results use the frozen untuned default unless explicitly labelled otherwise. The tuned configuration is not silently applied to later paper comparisons. Full tests are logged adjacent; source/command/commit metadata are in protocol.json and the ledger.
