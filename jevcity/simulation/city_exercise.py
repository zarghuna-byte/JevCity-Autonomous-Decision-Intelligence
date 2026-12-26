"""Mock exercise inputs placed on local extracts of Peshawar streets."""

from datetime import timedelta
from typing import Literal

from jevcity.schemas import IncidentType, ResourceType, SeverityHint, Zone

from .resource_pool import ResourcePool
from .roads import coordinates, network

# Each staging point and report point share an actual connected road component.
# The five components need not be connected to one another.
SITES = {
    Zone.CENTRAL: ((-318, -55), (-284, 92)),
    Zone.NORTH: ((-1120, -2556), (-1248, -2672)),
    Zone.SOUTH: ((-1390, 2777), (-1243, 2747)),
    Zone.EAST: ((6092, -177), (5907, -244)),
    Zone.WEST: ((-7918, -524), (-7879, -669)),
}
REPORTS = (
    (IncidentType.FIRE, Zone.CENTRAL),
    (IncidentType.ACCIDENT, Zone.NORTH),
    (IncidentType.FLOOD, Zone.EAST),
    (IncidentType.TRAFFIC_SPIKE, Zone.SOUTH),
    (IncidentType.ACCIDENT, Zone.WEST),
)
ExerciseMode = Literal["single", "multi", "scarcity"]


class CityExercise:
    def __init__(self, mode: ExerciseMode, fleet_size: int, interval: int | None):
        self.mode = mode
        self.interval = interval
        self.next_report = None
        self.report_index = 0
        roads = network()
        if any(start == end or not roads.path(start, end) for start, end in SITES.values()):
            raise ValueError(
                "The local street extract is incomplete. Exercise routes are unavailable."
            )
        fleet = []
        self.stations = {}
        stations_by_zone = {}
        for zone, (start, end) in SITES.items():
            # Use nearby nodes on the same route for distinct staging positions.
            route = roads.path(start, end)
            stations_by_zone[zone] = route[: min(4, len(route) - 1)]
        categories = list(ResourceType)
        combinations = [(zone, kind) for zone in SITES for kind in categories]
        for index in range(fleet_size):
            zone, kind = combinations[index % len(combinations)]
            uid = f"city-{zone.value}-{kind.value}-{index + 1:02d}"
            fleet.append((uid, kind, zone, 0.5))
            stations = stations_by_zone[zone]
            self.stations[uid] = stations[(index // len(combinations)) % len(stations)]
        self.pool = ResourcePool(fleet)
        if mode == "scarcity":
            # Exercise input only. The normal policy still decides every case.
            for unit in self.pool.all():
                if unit.type in (ResourceType.FIRE_TRUCK, ResourceType.AMBULANCE):
                    self.pool.take_offline(unit.resource_id)

    def report(self, simulation):
        kind, zone = REPORTS[self.report_index % len(REPORTS)]
        self.report_index += 1
        lat, lon = coordinates(SITES[zone][1])
        return simulation.inject_incident(kind, zone, SeverityHint.SEVERE, lat=lat, lon=lon)

    def begin(self, simulation):
        count = 1 if self.mode == "single" else len(REPORTS)
        ids = [self.report(simulation) for _ in range(count)]
        if self.interval:
            self.next_report = simulation.clock.now + timedelta(seconds=self.interval)
        return ids

    def advance(self, simulation):
        if not self.next_report or simulation.clock.now < self.next_report:
            return False
        # Cap the opt-in generator per session, including when policy holds a case.
        if self.report_index >= 24:
            self.next_report = None
            return False
        self.report(simulation)
        self.next_report = simulation.clock.now + timedelta(seconds=self.interval)
        return True
