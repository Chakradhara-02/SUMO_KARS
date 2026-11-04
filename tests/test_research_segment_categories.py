import math

import pytest
from shapely.geometry import box

from kars.research.dynamics import PointState
from kars.research.knowledge import K, ResearchKnowledge, Restriction
from kars.research.trajectory import segment_valid


@pytest.mark.parametrize(
    "category,kind,velocity,active,motion,acceleration",
    [
        ("construction", "spatial", None, None, None, None),
        ("LaneMarking", "spatial", None, None, None, None),
        ("TrafficLightStopArea", "spatial_temporal_speed", (0, math.inf), (0.4, 0.6), None, None),
        ("StopSignArea", "spatial_speed", (0, math.inf), None, None, None),
        ("YieldStopArea", "spatial_speed", (0, math.inf), None, None, None),
        ("speed_zone", "spatial_speed", (1, math.inf), None, None, None),
        ("Vehicle", "spatial", None, None, (0.2, 0), (-0.2, 0)),
    ],
)
def test_restriction_crossing_between_endpoints(category, kind, velocity, active, motion, acceleration):
    restriction = Restriction(kind, box(0.99, -0.001, 1.01, 0.001), category,
                              velocity, active, category=category, motion=motion, acceleration=acceleration)
    assert not segment_valid(PointState(0, 2, 0, 0), (0, 0), 1, [restriction])
    assert segment_valid(PointState(0, 2, 0.1, 0), (0, 0), 1, [restriction])


def test_restriction_extraction_reflects_mutated_graph_and_new_frame():
    from rdflib import Literal

    kg = ResearchKnowledge()
    road = box(0, -3, 30, 0)
    stop = box(20, -3, 21, 0)
    kg.add_lane_slice("lane_part", road, 3)
    kg.add_speed_zone("cap", road, 10)
    kg.add_signal("signal", stop, "r", [(0, 4, "r")])
    kg.add_obstacle("works", box(9, -3, 10, 0))
    first = kg.restrictions()
    assert any(r.category == "TrafficLightStopArea" for r in first)
    assert any(r.source == str(K.works) for r in first)
    kg.static.set((K.cap, K.hasSpeedLimitValue, Literal(7)))
    kg.dynamic.set((K.signal_phase_0, K.value, Literal("G")))
    second = kg.restrictions()
    assert any(r.prohibited_velocity == (7, math.inf) for r in second)
    assert all(r.category != "TrafficLightStopArea" for r in second)
    kg.begin_frame(1)
    assert all(r.source != str(K.works) for r in kg.restrictions())
