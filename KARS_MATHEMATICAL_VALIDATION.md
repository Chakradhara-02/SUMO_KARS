# Mathematical validation ledger

## Phase 1: Eq. 11-13

Implementation: kars/research/dynamics.py, PointMassModel, PointState, InputBounds, StateBounds, RoadFrame.

State z=(x,vx,y,vy). Continuous derivative=(vx,ax,vy,ay). Exact discrete zero-order-hold model z_next=A z+B u with the paper matrix; input/state bounds reject violations and never clip. Bounds defaults are declared reconstruction parameters, not reported author values. Fixed straight-road coordinates preserve linearity; curved-road reproduction is not claimed.

Observed: `python -m pytest -q tests/test_research_dynamics.py`: 21 passed in 1.66 s. Independent scipy solve_ivp calculations cover 60 random transitions at three dt values, with absolute tolerance 1e-10. Other checks cover independent lateral motion, every input boundary, invalid state/control/time values, velocity bound rejection, free evolution and SUMO heading/frame round trips.

Not yet verified: full research planner/control integration, offline sub-RS geometry, knowledge-derived constraints and paper experiments. Legacy simulation and browser previews remain separate.
