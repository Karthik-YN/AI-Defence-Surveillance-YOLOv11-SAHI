"""
utils/gps.py — Mock GPS provider.
Returns configurable lat/lon + a clickable Google Maps link.
"""
from dataclasses import dataclass
from config import Config


@dataclass
class GPSFix:
    latitude: float
    longitude: float
    location_name: str

    @property
    def maps_url(self) -> str:
        return (
            f"https://www.google.com/maps?q={self.latitude},{self.longitude}"
        )

    def __str__(self) -> str:
        return (
            f"{self.location_name} "
            f"({self.latitude:.6f}, {self.longitude:.6f})"
        )


class GPSProvider:
    """Reads GPS coordinates from config (mock / hardcoded)."""

    def __init__(self, config: Config):
        self._lat = config.get("gps.latitude", 28.6139)
        self._lon = config.get("gps.longitude", 77.2090)
        self._name = config.get("gps.location_name", "Defence HQ, New Delhi")

    def get_fix(self) -> GPSFix:
        return GPSFix(
            latitude=self._lat,
            longitude=self._lon,
            location_name=self._name,
        )
