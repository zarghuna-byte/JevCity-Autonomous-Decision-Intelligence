from jevcity.simulation.city_exercise import CityExercise
from jevcity.simulation.execution import Execution


def test_city_exercise_moves_multiple_authorized_units_and_releases_them(engine):
    simulation = engine.simulation
    simulation.start(42, 7)
    exercise = CityExercise("multi", 70, None)
    simulation.pool = exercise.pool
    execution = Execution(engine)
    execution.enable(4, exercise.stations)
    incident_ids = exercise.begin(simulation)
    decisions = engine.process_pending()

    assert len(simulation.pool.all()) == 70
    assert len({incident.zone for incident in simulation.incidents.values()}) == 5
    assert len(incident_ids) == len(decisions) == 5
    execution.tick(10)
    moving = [trip for trip in execution.trips.values() if trip.phase == "travelling"]
    assert len(moving) >= 3
    assert all(trip.distance > 0 for trip in moving)
    held = {decision.incident_id for decision in decisions if decision.state == "HOLD_FOR_HUMAN"}
    assert held
    assert held.isdisjoint(trip.incident_id for trip in execution.trips.values())

    execution.tick(300)
    assert all(trip.phase == "released" for trip in moving)
    assert all(simulation.incidents[trip.incident_id].lifecycle == "resolved" for trip in moving)
    assert simulation.pool.available_count() == 70


def test_exercise_scheduler_uses_simulation_time(engine):
    simulation = engine.simulation
    simulation.start(42, 7)
    exercise = CityExercise("single", 60, 15)
    simulation.pool = exercise.pool
    exercise.begin(simulation)
    clock_before = simulation.clock.now
    assert not exercise.advance(simulation)
    assert simulation.clock.now == clock_before
    simulation.clock.advance(14)
    assert not exercise.advance(simulation)
    simulation.clock.advance(1)
    assert exercise.advance(simulation)
    assert len(simulation.incidents) == 2


def test_exercise_scarcity_and_reset(client):
    response = client.post(
        "/api/simulation/start",
        json={
            "exercise": {"mode": "scarcity", "fleet_size": 80},
        },
    )
    assert response.status_code == 200
    snapshot = client.get("/api/dashboard?include_execution=true").json()
    assert len(snapshot["execution"]["units"]) == 80
    assert not snapshot["execution"]["events"]
    assert any(resource["status"] == "offline" for resource in snapshot["resources"]["resources"])
    assert any(
        decision["state"] == "HOLD_FOR_HUMAN" for decision in snapshot["decisions"]["decisions"]
    )
    assert client.post("/api/simulation/reset", json={}).status_code == 200
    assert len(client.get("/api/resources").json()["resources"]) == 17
