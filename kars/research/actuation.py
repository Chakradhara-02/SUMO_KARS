"""Read-only TraCI diagnostics; never change lane/speed safety modes."""
import traci


def sample_actuator(connection):
    vehicle=connection.vehicle;result={}
    queries={'speed_mode':lambda:vehicle.getSpeedMode('ego'),
        'lane_change_mode':lambda:vehicle.getLaneChangeMode('ego'),
        'lateral_speed':lambda:vehicle.getLateralSpeed('ego'),
        'lateral_position_in_lane':lambda:vehicle.getLateralLanePosition('ego'),
        'max_speed_lat':lambda:vehicle.getMaxSpeedLat('ego'),
        'lateral_alignment':lambda:vehicle.getLateralAlignment('ego'),
        'left_state':lambda:vehicle.getLaneChangeStatePretty('ego',1),
        'right_state':lambda:vehicle.getLaneChangeStatePretty('ego',-1)}
    for key in ('lcAccelLat','lcMaxSpeedLatStanding','lcMaxSpeedLatFactor'):
        queries[key]=lambda key=key:vehicle.getParameter('ego','laneChangeModel.'+key)
    for key,query in queries.items():
        try:result[key]=query()
        except traci.TraCIException as error:result[key]='unsupported: '+str(error)
    return result
