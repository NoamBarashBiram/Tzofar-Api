import unittest
from unittest.mock import patch, MagicMock, AsyncMock
import asyncio
from tzofar.api import TzofarClient
from tzofar.data import Versions, CityData, Polygons, Alerts, Alert, Polygon, Translations


class TestTzofarClient(unittest.IsolatedAsyncioTestCase): # Use IsolatedAsyncioTestCase
    def setUp(self):
        # Clear the class-level cache before each test to ensure test isolation
        TzofarClient._cache = {}

        # Define mock data for various API responses
        self.mock_versions_data = {"cities": 10, "polygons": 5}
        self.mock_cities_data = {
            "@BUILD_DATE": "x", "@VERSION": "y",
            "areas": {"10": {"he": "לכיש", "en": "Lachish", "ru": "Lachish", "ar": "Lachish", "es": "Lachish"}},
            "cities": {"Ashkelon": {"id": 1, "he": "אשקלון", "en": "Ashkelon", "ru": "Ashkelon", "ar": "Ashkelon", "es": "Ashkelon", "area": 123, "countdown": 60, "lat": 31.65, "lng": 34.58}},
            "countdown": {"60": {"he": "דקה", "en": "1 minute", "ru": "1 минута", "ar": "1 دقيقة", "es": "1 minuto"}}
        }
        self.mock_polygons_data = {
            "1": [[3.0, 4.0]],
            "10": [[5.0, 6.0]],
            "123": [[1.0, 2.0], [7.0, 8.0]] # Adding more coordinates for thoroughness
        }
        self.mock_alerts_data = [
            [1, 0, ["Ashkelon"], 12345], # Alert for a city
            [2, 1, ["לכיש"], 67890]     # Alert for an area (in Hebrew)
        ]

    def _create_mock_response(self, json_data):
        mock_response = AsyncMock()
        mock_response.json = MagicMock(return_value=json_data) # Use MagicMock for json() since it's sync
        mock_response.raise_for_status = MagicMock()
        return mock_response

    @patch('httpx.AsyncClient')
    async def test_get_versions_caching_async(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_versions_data)
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()

        # First call: should hit the network
        versions1 = await client.get_versions()
        self.assertIsInstance(versions1, Versions)
        self.assertEqual(versions1.cities, self.mock_versions_data["cities"])
        self.assertEqual(mock_client_instance.get.call_count, 1)

        # Second call: should use cache, no network call
        versions2 = await client.get_versions()
        self.assertIsInstance(versions2, Versions)
        self.assertEqual(versions2.cities, self.mock_versions_data["cities"])
        self.assertEqual(mock_client_instance.get.call_count, 1)

        # Third call with force=True: should hit network again
        mock_client_instance.get.side_effect = [
            self._create_mock_response({"cities": 11, "polygons": 6})
        ]
        versions3 = await client.get_versions(force=True)
        self.assertIsInstance(versions3, Versions)
        self.assertEqual(versions3.cities, 11)
        self.assertEqual(mock_client_instance.get.call_count, 2)

    @patch('httpx.AsyncClient')
    def test_get_versions_caching_sync(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_versions_data)
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()

        # First call: should hit the network
        versions1 = client.get_versions_sync()
        self.assertIsInstance(versions1, Versions)
        self.assertEqual(versions1.cities, self.mock_versions_data["cities"])
        self.assertEqual(mock_client_instance.get.call_count, 1)

        # Second call: should use cache, no network call
        versions2 = client.get_versions_sync()
        self.assertIsInstance(versions2, Versions)
        self.assertEqual(versions2.cities, self.mock_versions_data["cities"])
        self.assertEqual(mock_client_instance.get.call_count, 1)

        # Third call with force=True: should hit network again
        mock_client_instance.get.side_effect = [
            self._create_mock_response({"cities": 11, "polygons": 6})
        ]
        versions3 = client.get_versions_sync(force=True)
        self.assertIsInstance(versions3, Versions)
        self.assertEqual(versions3.cities, 11)
        self.assertEqual(mock_client_instance.get.call_count, 2)

    @patch('httpx.AsyncClient')
    async def test_get_cities_caching_async(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_versions_data), # for get_versions inside get_cities
            self._create_mock_response(self.mock_cities_data)     # for get_cities itself
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()

        # First call
        cities1 = await client.get_cities()
        self.assertIsInstance(cities1, CityData)
        self.assertEqual(len(cities1.cities), 1)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Second call: should use cache for versions and cities
        cities2 = await client.get_cities()
        self.assertEqual(len(cities2.cities), 1)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Third call with force=True: should hit network for versions and cities
        mock_client_instance.get.side_effect = [
            self._create_mock_response({"cities": 11, "polygons": 6}), # for get_versions
            self._create_mock_response({"@BUILD_DATE": "xx", "@VERSION": "yy", "areas": {}, "cities": {"Tel Aviv": {"id": 2, "he": "תל אביב", "en": "Tel Aviv", "ru": "Tel Aviv", "ar": "Tel Aviv", "es": "Tel Aviv", "area": 456, "countdown": 90, "lat": 32.08, "lng": 34.78}}, "countdown": {}}) # for get_cities
        ]
        cities3 = await client.get_cities(force=True)
        self.assertIsInstance(cities3, CityData)
        self.assertEqual(len(cities3.cities), 1)
        self.assertEqual(cities3.cities["Tel Aviv"].id, 2)
        self.assertEqual(mock_client_instance.get.call_count, 4) # 2 previous + 2 new calls

    @patch('httpx.AsyncClient')
    def test_get_cities_caching_sync(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_versions_data), # for get_versions inside get_cities
            self._create_mock_response(self.mock_cities_data)     # for get_cities itself
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()

        # First call
        cities1 = client.get_cities_sync()
        self.assertIsInstance(cities1, CityData)
        self.assertEqual(len(cities1.cities), 1)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Second call: should use cache for versions and cities
        cities2 = client.get_cities_sync()
        self.assertEqual(len(cities2.cities), 1)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Third call with force=True: should hit network for versions and cities
        mock_client_instance.get.side_effect = [
            self._create_mock_response({"cities": 11, "polygons": 6}), # for get_versions
            self._create_mock_response({"@BUILD_DATE": "xx", "@VERSION": "yy", "areas": {}, "cities": {"Tel Aviv": {"id": 2, "he": "תל אביב", "en": "Tel Aviv", "ru": "Tel Aviv", "ar": "Tel Aviv", "es": "Tel Aviv", "area": 456, "countdown": 90, "lat": 32.08, "lng": 34.78}}, "countdown": {}}) # for get_cities
        ]
        cities3 = client.get_cities_sync(force=True)
        self.assertIsInstance(cities3, CityData)
        self.assertEqual(len(cities3.cities), 1)
        self.assertEqual(cities3.cities["Tel Aviv"].id, 2)
        self.assertEqual(mock_client_instance.get.call_count, 4) # 2 previous + 2 new calls

    @patch('httpx.AsyncClient')
    async def test_get_polygons_caching_async(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_versions_data), # for get_versions inside get_polygons
            self._create_mock_response(self.mock_polygons_data)     # for get_polygons itself
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()

        # First call
        polygons1 = await client.get_polygons()
        self.assertIsInstance(polygons1, Polygons)
        self.assertEqual(len(polygons1.polygons), 3)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Second call: should use cache for versions and polygons
        polygons2 = await client.get_polygons()
        self.assertEqual(len(polygons2.polygons), 3)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Third call with force=True: should hit network for versions and polygons
        mock_client_instance.get.side_effect = [
            self._create_mock_response({"cities": 11, "polygons": 6}), # for get_versions
            self._create_mock_response({"999": [[10.0, 11.0]]}) # for get_polygons
        ]
        polygons3 = await client.get_polygons(force=True)
        self.assertIsInstance(polygons3, Polygons)
        self.assertEqual(len(polygons3.polygons), 1)
        self.assertEqual(polygons3.polygons[999].coordinates[0].latitude, 10.0)
        self.assertEqual(mock_client_instance.get.call_count, 4) # 2 previous + 2 new calls

    @patch('httpx.AsyncClient')
    def test_get_polygons_caching_sync(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_versions_data), # for get_versions inside get_polygons
            self._create_mock_response(self.mock_polygons_data)     # for get_polygons itself
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()

        # First call
        polygons1 = client.get_polygons_sync()
        self.assertIsInstance(polygons1, Polygons)
        self.assertEqual(len(polygons1.polygons), 3)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Second call: should use cache for versions and polygons
        polygons2 = client.get_polygons_sync()
        self.assertEqual(len(polygons2.polygons), 3)
        self.assertEqual(mock_client_instance.get.call_count, 2)

        # Third call with force=True: should hit network for versions and polygons
        mock_client_instance.get.side_effect = [
            self._create_mock_response({"cities": 11, "polygons": 6}), # for get_versions
            self._create_mock_response({"999": [[10.0, 11.0]]}) # for get_polygons
        ]
        polygons3 = client.get_polygons_sync(force=True)
        self.assertIsInstance(polygons3, Polygons)
        self.assertEqual(len(polygons3.polygons), 1)
        self.assertEqual(polygons3.polygons[999].coordinates[0].latitude, 10.0)
        self.assertEqual(mock_client_instance.get.call_count, 4) # 2 previous + 2 new calls

    @patch('httpx.AsyncClient')
    async def test_get_all_alerts_async(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_alerts_data)
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()
        alerts = await client.get_all_alerts()
        self.assertIsInstance(alerts, Alerts)
        self.assertEqual(len(alerts.alerts), 2)
        self.assertEqual(mock_client_instance.get.call_count, 1)

    @patch('httpx.AsyncClient')
    def test_get_all_alerts_sync(self, mock_client_constructor):
        mock_client_instance = AsyncMock()
        mock_client_instance.get.side_effect = [
            self._create_mock_response(self.mock_alerts_data)
        ]
        mock_client_constructor.return_value = mock_client_instance
        
        client = TzofarClient()
        alerts = client.get_all_alerts_sync()
        self.assertIsInstance(alerts, Alerts)
        self.assertEqual(len(alerts.alerts), 2)
        self.assertEqual(mock_client_instance.get.call_count, 1)

    @patch('httpx.AsyncClient')
    async def test_get_polygons_for_alert_async(self, mock_client_constructor):
        # We only care about the client method calls, not the HTTP calls for these tests
        # The cache is pre-populated for this test.
        mock_client_constructor.return_value = AsyncMock() # No HTTP calls are expected here

        client = TzofarClient()
        client._cache['cities'] = CityData.from_data(self.mock_cities_data)
        client._cache['polygons'] = Polygons.from_data(self.mock_polygons_data)
        
        # Test with a city name that has both city.id and city.area_id polygons
        alert_city = Alert.from_data(self.mock_alerts_data[0]) # Ashkelon alert
        polygons_city = await client.get_polygons_for_alert(alert_city)
        self.assertEqual(len(polygons_city), 1) # Should find polygons for city.id
        
        # Test with an area name (Lachish)
        alert_area = Alert.from_data(self.mock_alerts_data[1]) # Lachish alert
        polygons_area = await client.get_polygons_for_alert(alert_area)
        self.assertEqual(len(polygons_area), 0) # There are not polygons for areas

    @patch('httpx.AsyncClient')
    def test_get_polygons_for_alert_sync(self, mock_client_constructor):
        # We only care about the client method calls, not the HTTP calls for these tests
        # The cache is pre-populated for this test.
        mock_client_constructor.return_value = AsyncMock() # No HTTP calls are expected here

        client = TzofarClient()
        TzofarClient._cache['cities'] = CityData.from_data(self.mock_cities_data)
        TzofarClient._cache['polygons'] = Polygons.from_data(self.mock_polygons_data)
        
        # Test with a city name that has both city.id and city.area_id polygons
        alert_city = Alert.from_data(self.mock_alerts_data[0]) # Ashkelon alert
        polygons_city = client.get_polygons_for_alert_sync(alert_city)
        self.assertEqual(len(polygons_city), 1) # Should find polygons for city.id
        
        # Test with an area name (Lachish)
        alert_area = Alert.from_data(self.mock_alerts_data[1]) # Lachish alert
        polygons_area = client.get_polygons_for_alert_sync(alert_area)
        self.assertEqual(len(polygons_area), 0) # There are no polygons for areas


if __name__ == '__main__':
    unittest.main()
