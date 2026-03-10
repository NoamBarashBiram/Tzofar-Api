from datetime import datetime
from json import loads
from pathlib import Path
from typing import Iterator

from tzofar.data.json_dataclass import JSONDataclass, mapped_field, TopLevelObject


class ThreatDescription(JSONDataclass):
    hebrew: str = mapped_field("he")
    english: str = mapped_field("en")
    russian: str = mapped_field("ru")
    arabic: str = mapped_field("ar")
    spanish: str = mapped_field("es")


class Threats(JSONDataclass):
    threats: list[ThreatDescription] = mapped_field(TopLevelObject())

    def from_id(self, threat_id: int):
        if threat_id >= len(self.threats):
            raise IndexError("Threat ID out of range")

        return self.threats[threat_id]


THREATS = Threats.from_data(loads((Path(__file__).parent / "threats.json").read_text(encoding='utf-8')))


class Alert(JSONDataclass):
    id: int = mapped_field(0)
    threat_id: int = mapped_field(1, repr=False)
    cities: list[str] = mapped_field(2)
    timestamp: int = mapped_field(3, repr=False)
    threat_description: ThreatDescription = mapped_field(init=False)
    time: datetime = mapped_field(init=False)

    def __post_init__(self):
        self.threat_description = THREATS.from_id(self.threat_id)
        self.time = datetime.fromtimestamp(self.timestamp)


class Alerts(JSONDataclass):
    alerts: list[Alert] = mapped_field(TopLevelObject())


class Versions(JSONDataclass):
    cities: int
    polygons: int


class Coordinate(JSONDataclass):
    latitude: float = mapped_field(0, serialization_name="lat")
    longitude: float = mapped_field(1, serialization_name="lon")


class Polygon(JSONDataclass):
    coordinates: list[Coordinate] = mapped_field(TopLevelObject(), force_serialize=True)


class Polygons(JSONDataclass):
    polygons: dict[int, Polygon] = mapped_field(TopLevelObject(), force_serialize=True)

    def __getitem__(self, item: int) -> Polygon:
        return self.polygons.__getitem__(item)

    def __iter__(self) -> Iterator[int]:
        return self.polygons.__iter__()

    def __contains__(self, item):
        return self.polygons.__contains__(item)

    def items(self) -> Iterator[tuple[int, Polygon]]:
        return self.polygons.items()


class Translations(JSONDataclass):
    hebrew: str = mapped_field("he")
    english: str = mapped_field("en")
    russian: str = mapped_field("ru")
    arabic: str = mapped_field("ar")
    spanish: str = mapped_field("es")


class City(JSONDataclass):
    id: int
    name: Translations = mapped_field(TopLevelObject())
    area_id: int = mapped_field("area")
    countdown_seconds: int = mapped_field("countdown")
    latitude: float = mapped_field("lat")
    longitude: float = mapped_field("lng")


class CityData(JSONDataclass):
    areas: dict[int, Translations]
    cities: dict[str, City]
    countdown: dict[int, Translations]
