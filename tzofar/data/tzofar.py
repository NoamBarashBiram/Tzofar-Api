from datetime import datetime
from json import loads
from pathlib import Path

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
