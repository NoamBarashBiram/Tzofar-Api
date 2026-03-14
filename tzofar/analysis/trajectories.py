import numpy as np
import math
from .geometry import minimum_bounding_rectangle, project_point
from .clustering import filter_cities_dbscan
from .mapping import TrajectoryMap

class TrajectoryAnalyzer:
    def __init__(self, client):
        self.client = client

    async def analyze_event(self, event_id, target_country="Iran", spread_deg=2.0, output_map="trajectory_map.html"):
        print(f"Analyzing Event ID {event_id} towards {target_country}...")
        
        alerts_obj = await self.client.get_all_alerts()
        cities_data = await self.client.get_cities()
        polygons_data = await self.client.get_polygons()
        
        related_alerts = [a for a in alerts_obj.alerts if a.id == event_id]
        if not related_alerts:
            print(f"Error: Event {event_id} not found.")
            return

        # 1. Gather Unique Cities
        event_cities = set()
        for alert in related_alerts:
            event_cities.update(alert.cities)
        
        # 2. Outlier Removal (City Level)
        core_cities, _ = filter_cities_dbscan(cities_data, event_cities, eps=0.1)
        print(f"Event contains {len(event_cities)} unique cities. {len(core_cities)} kept after filtering.")

        # 3. Aggregate Polygon Points
        core_points = []
        polygons_to_draw = []
        for city_name in core_cities:
            city = cities_data.cities.get(city_name)
            if not city: continue
            p_ids = [city.id] if city.id in polygons_data.polygons else []
            if not p_ids and city.area_id in polygons_data.polygons: p_ids = [city.area_id]
            for pid in p_ids:
                poly = polygons_data.polygons.get(pid)
                if poly:
                    coords = [(c.latitude, c.longitude) for c in poly.coordinates]
                    core_points.extend(coords)
                    polygons_to_draw.append({'name': city_name, 'coords': coords})

        if not core_points:
            print("Error: No polygon data found for these cities.")
            return

        # 4. Geometry Calculations
        rect, direction, dims = minimum_bounding_rectangle(np.array(core_points))
        center = np.mean(rect, axis=0)
        
        # 5. Determine the correct direction towards the target country
        tmap = TrajectoryMap(center[0], center[1])
        has_boundary = tmap.fetch_country_boundary(target_country)
        
        if has_boundary and tmap.target_shapely:
            target_centroid = tmap.target_shapely.centroid
            # Check which of the two possible directions (along the long axis) points more towards the target
            # direction is already Eastward normalized by MBR function, but let's be explicit
            
            # Vector from center to target
            v_to_target = np.array([target_centroid.y - center[0], target_centroid.x - center[1]])
            
            # If dot product is negative, flip direction
            if np.dot(direction, v_to_target) < 0:
                direction = -direction
        else:
            print(f"Warning: Using default Eastward direction as {target_country} boundary could not be fetched.")

        # Identify exit corners
        projections = np.dot(rect, direction)
        exit_indices = np.argsort(projections)[-2:]
        exit_corners = rect[exit_indices]
        
        # Sort corners so upper is "left" of the direction vector
        # A simple cross product check: (p2-p1) x direction
        v_exit = exit_corners[1] - exit_corners[0]
        if v_exit[0]*direction[1] - v_exit[1]*direction[0] > 0:
            c_lower, c_upper = exit_corners[0], exit_corners[1]
        else:
            c_lower, c_upper = exit_corners[1], exit_corners[0]

        # 6. Finalize Mapping
        tmap.add_city_polygons(polygons_to_draw)
        tmap.add_bounding_box(rect)
        
        # Calculate sleeve end points
        # Use a distance that reaches the target country
        distance = 45.0
        if has_boundary and tmap.target_shapely:
             min_lng, min_lat, max_lng, max_lat = tmap.target_shapely.bounds
             # Crude estimate of distance needed in degrees
             distance = max(abs(max_lng - center[1]), abs(max_lat - center[0])) + 10.0

        offset = spread_deg / 2.0
        p_upper_end = project_point(c_upper, direction, offset, distance)
        p_lower_end = project_point(c_lower, direction, -offset, distance)
        
        tmap.add_uncertainty_sleeve(c_upper, c_lower, p_upper_end, p_lower_end)
        
        tmap.save(output_map)
        print(f"Success! Analysis towards {target_country} saved to {output_map}")
        return output_map
