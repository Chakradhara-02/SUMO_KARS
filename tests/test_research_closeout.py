from kars.research.sumo import settings

def test_primary_solver_selected_by_rejection_protocol():
    assert settings()['trajectory_solver']=='osqp'
