# Stage 6: published versus measured

Published values were visually transcribed from the supplied IEEE PDF, DOI 10.1109/JIOT.2025.3613790, Tables I–IV. Local values are from this run only. CIs are Wilson for rates and percentile bootstrap for available trial means. The original raw trials and author configurations are unavailable; this is not a statistical replication of the paper.

Wall-censored trials and simulator errors are excluded from scientific rate denominators. Missing full-route outcomes stay unavailable. Dynamic tables use separate six-second diagnostic windows. Road-axis acceleration is the finite difference of measured forward speed projected by heading. Jerk uses the acceleration interval midpoints. Author windows and stencils are unavailable. Single-trial mean confidence intervals are unavailable; one route does not estimate population uncertainty.

## Table I: construction

| Published condition / method | Published pass / speed | Local condition / method | Strict success (Wilson 95% CI) | Measured speed (bootstrap CI), m/s | Assessment |
|---|---|---|---|---|---|
| small / KARS | 15/15 / 14.8840 | construction_synthetic_small / KARS | unavailable | unavailable | unverified: no observed full-route outcome |
| small / KARS | 15/15 / 14.8840 | construction_ngsim_small / KARS | unavailable | unavailable | unverified: no observed full-route outcome |
| small / Frenetix | 11/15 / 13.8417 | construction_synthetic_small / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix |
| small / Frenetix | 11/15 / 13.8417 | construction_ngsim_small / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix |
| small / A* | 6/15 / 13.6886 | construction_synthetic_small / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome |
| small / A* | 6/15 / 13.6886 | construction_ngsim_small / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome |
| medium / KARS | 14/15 / 14.6859 | construction_synthetic_medium / KARS | unavailable | unavailable | unverified: no observed full-route outcome |
| medium / KARS | 14/15 / 14.6859 | construction_ngsim_medium / KARS | unavailable | unavailable | unverified: no observed full-route outcome |
| medium / Frenetix | 6/15 / 13.6140 | construction_synthetic_medium / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix |
| medium / Frenetix | 6/15 / 13.6140 | construction_ngsim_medium / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix |
| medium / A* | 5/15 / 13.6908 | construction_synthetic_medium / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome |
| medium / A* | 5/15 / 13.6908 | construction_ngsim_medium / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome |
| large / KARS | 12/15 / 14.5664 | construction_synthetic_large_10x4p5 / KARS | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / KARS | 12/15 / 14.5664 | construction_ngsim_large_10x4p5 / KARS | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / KARS | 12/15 / 14.5664 | construction_synthetic_large_12x3 / KARS | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / KARS | 12/15 / 14.5664 | construction_ngsim_large_12x3 / KARS | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / Frenetix | 2/15 / 13.1901 | construction_synthetic_large_10x4p5 / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix; printed size is ambiguous |
| large / Frenetix | 2/15 / 13.1901 | construction_ngsim_large_10x4p5 / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix; printed size is ambiguous |
| large / Frenetix | 2/15 / 13.1901 | construction_synthetic_large_12x3 / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix; printed size is ambiguous |
| large / Frenetix | 2/15 / 13.1901 | construction_ngsim_large_12x3 / FRENET | unavailable | unavailable | unverified: no observed full-route outcome; local sampler is not Frenetix; printed size is ambiguous |
| large / A* | 2/15 / 13.6296 | construction_synthetic_large_10x4p5 / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / A* | 2/15 / 13.6296 | construction_ngsim_large_10x4p5 / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / A* | 2/15 / 13.6296 | construction_synthetic_large_12x3 / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |
| large / A* | 2/15 / 13.6296 | construction_ngsim_large_12x3 / ASTAR | unavailable | unavailable | unverified: no observed full-route outcome; printed size is ambiguous |

## table II: red_to_green

| Onset (s) / method | Published ax RMS / max jerk | Measured prefix ax RMS [CI] | Measured prefix max jerk [CI] | Assessment |
|---|---:|---|---|---|
| 1 / KARS | 0.0572 / 0.2250 | 1.59953; n=1; CI unavailable | 34.8673; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 1 / RS | 0.1749 / 0.7823 | 1.59953; n=1; CI unavailable | 34.8673; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 2 / KARS | 0.1313 / 0.3000 | 1.57679; n=1; CI unavailable | 34.8687; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 2 / RS | 0.2783 / 0.8621 | 1.57679; n=1; CI unavailable | 34.8687; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 3 / KARS | 0.2368 / 0.5776 | 1.55113; n=1; CI unavailable | 34.871; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 3 / RS | 0.3521 / 1.2096 | 1.55113; n=1; CI unavailable | 34.871; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 4 / KARS | 0.2355 / 0.6015 | 1.51834; n=1; CI unavailable | 34.8736; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 4 / RS | 0.2978 / 1.0601 | 1.51834; n=1; CI unavailable | 34.8736; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 5 / KARS | 0.2465 / 0.5989 | 1.47751; n=1; CI unavailable | 34.8761; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 5 / RS | 0.2917 / 1.0601 | 1.47751; n=1; CI unavailable | 34.8761; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 6 / KARS | 0.2432 / 1.0507 | 1.42443; n=1; CI unavailable | 33.3129; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 6 / RS | 0.2837 / 1.0601 | 1.42277; n=1; CI unavailable | 33.3129; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |

## table III: green_to_red

| Onset (s) / method | Published ax RMS / max jerk | Measured prefix ax RMS [CI] | Measured prefix max jerk [CI] | Assessment |
|---|---:|---|---|---|
| 1 / KARS | 0.2432 / 1.0507 | 1.42277; n=1; CI unavailable | 33.3129; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 1 / RS | 0.6476 / 4.5608 | 1.42277; n=1; CI unavailable | 33.3129; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 2 / KARS | 0.2923 / 0.9916 | 1.44365; n=1; CI unavailable | 34.8319; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 2 / RS | 0.6845 / 4.5025 | 1.44365; n=1; CI unavailable | 34.8319; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 3 / KARS | 0.1860 / 0.7013 | 1.46968; n=1; CI unavailable | 34.8411; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 3 / RS | 0.2870 / 1.6890 | 1.46968; n=1; CI unavailable | 34.8411; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 4 / KARS | 0.0171 / 0.0548 | 1.5023; n=1; CI unavailable | 34.8498; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |
| 4 / RS | 0.3644 / 2.0662 | 1.5023; n=1; CI unavailable | 34.8498; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable; diagnostic prefix only |

## table IV: lead_braking

| Onset (s) / method | Published ax RMS / max jerk | Measured prefix ax RMS [CI] | Measured prefix max jerk [CI] | Assessment |
|---|---:|---|---|---|
| 1 / KARS | 0.1120 / 0.5496 | 1.54058; n=1; CI unavailable | 34.4474; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 1 / RS | 0.4546 / 2.8970 | 1.54058; n=1; CI unavailable | 34.4474; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 2 / KARS | 0.1316 / 0.4835 | 1.57278; n=1; CI unavailable | 34.725; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 2 / RS | 0.5159 / 3.6551 | 1.57278; n=1; CI unavailable | 34.725; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 3 / KARS | 0.0446 / 0.3241 | 1.58784; n=1; CI unavailable | 34.8158; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 3 / RS | 0.4910 / 3.7285 | 1.58784; n=1; CI unavailable | 34.8158; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 4 / KARS | 0.0421 / 0.3242 | 1.59299; n=1; CI unavailable | 34.8333; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |
| 4 / RS | 0.4424 / 3.3410 | 1.59299; n=1; CI unavailable | 34.8333; n=1; CI unavailable | unverified: one fixed-scene diagnostic prefix; population uncertainty unavailable |

## Figure behavior

| Figure | Published behavior | Fresh measured comparison | Assessment |
|---|---|---|---|
| 7 | Reachable area orders 80 > 60 > 30 | Local terminal-layer area (80/60/30): 86.6275, 86.6275, 32.6275 m². The two high caps do not cut this reachable velocity envelope | partially reproduced |
| 8 | Distinct speed profiles across caps | 80/60 maximum difference 0.0; 80/30 2.77479 m/s in this reconstructed fixture | contradicted |
| 10 | Ego passes both construction areas with lane changes | Seed 10000 representative ends x=126.563 m after 86.0 s, with 1 inbound lane transition and arrival=False. The single route is separate from Table I | contradicted |
| 13 | Smoother anticipation of red-to-green | Lower KARS mean prefix jerk in 0/3 available timing comparisons | contradicted |
| 14 | Smoother anticipation of green-to-red | Lower KARS mean prefix jerk in 0/3 available timing comparisons; at 3 s KARS x=455.547 m vs entrance x=496 m (paper's advance crossing not reproduced) | contradicted |
| 15 | Advance lane change for lead braking | Stage 2c intent ablation: 0 binding chosen horizons, no demonstrated advance avoidance in this fixture | contradicted |
| 16 | Smoother ego speed under anticipation | Stage 2c fixed-scene paired maximum ego speed delta 0 m/s; see Table IV for trial prefixes | contradicted |

No objective or scenario parameter was changed to improve agreement after observing the comparison. See the ledger and per-trial checkpoints for failures, commands, seeds and source identities.
