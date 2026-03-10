import asyncio
import httpx
from functools import wraps

from tzofar.data import Versions, CityData, Polygons, Alerts, Alert, Polygon


def class_cache(key):
    def decorator(func):
        @wraps(func)
        async def wrapper(self, force=False):
            if not hasattr(self, "_cache"):
                self._cache = {}
            if force or key not in self._cache:
                self._cache[key] = await func(self, force=force)
            return self._cache[key]
        return wrapper
    return decorator


class TzofarClient:

    def __init__(self):
        self.client = httpx.AsyncClient()

    def _recreate_client(self):
        self.client = httpx.AsyncClient()

    @class_cache('versions')
    async def get_versions(self, force=False) -> Versions:
        response = await self.client.get("https://api.tzevaadom.co.il/lists-versions")
        response.raise_for_status()
        json_data = await response.json()
        return Versions.from_data(json_data)

    def get_versions_sync(self, force=False) -> Versions:
        try:
            return asyncio.run(self.get_versions(force=force))
        finally:
            self._recreate_client()

    @class_cache('cities')
    async def get_cities(self, force=False) -> CityData:
        versions = await self.get_versions(force=force)
        response = await self.client.get(f"https://www.tzevaadom.co.il/static/cities.json?v={versions.cities}")
        response.raise_for_status()
        json_data = await response.json()
        return CityData.from_data(json_data)

    def get_cities_sync(self, force=False) -> CityData:
        try:
            return asyncio.run(self.get_cities(force=force))
        finally:
            self._recreate_client()

    @class_cache('polygons')
    async def get_polygons(self, force=False) -> Polygons:
        versions = await self.get_versions(force=force)
        response = await self.client.get(f"https://www.tzevaadom.co.il/static/polygons.json?v={versions.polygons}")
        response.raise_for_status()
        json_data = await response.json()
        return Polygons.from_data(json_data)

    def get_polygons_sync(self, force=False) -> Polygons:
        try:
            return asyncio.run(self.get_polygons(force=force))
        finally:
            self._recreate_client()

    async def get_all_alerts(self) -> Alerts:
        response = await self.client.get("https://www.tzevaadom.co.il/static/historical/all.json")
        response.raise_for_status()
        json_data = await response.json()
        return Alerts.from_data(json_data)

    def get_all_alerts_sync(self) -> Alerts:
        try:
            return asyncio.run(self.get_all_alerts())
        finally:
            self._recreate_client()

    async def get_polygons_for_alert(self, alert: Alert, force=False) -> list[Polygon]:
        cities = await self.get_cities(force=force)
        polygons = await self.get_polygons(force=force)

        alert_polygons = []
        for city_name in alert.cities:
            city = cities.cities.get(city_name)
            if city:
                polygon = polygons.polygons.get(city.id)
                if polygon and polygon not in alert_polygons:
                    alert_polygons.append(polygon)

        return alert_polygons

    def get_polygons_for_alert_sync(self, alert: Alert, force=False) -> list[Polygon]:
        try:
            return asyncio.run(self.get_polygons_for_alert(alert, force=force))
        finally:
            self._recreate_client()
