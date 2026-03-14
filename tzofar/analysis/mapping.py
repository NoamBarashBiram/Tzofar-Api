import requests
import folium
import numpy as np
from shapely.geometry import shape, Polygon, box
from shapely.ops import unary_union

class TrajectoryMap:
    def __init__(self, center_lat, center_lng):
        self.m = folium.Map(location=[center_lat, center_lng], zoom_start=5, tiles='OpenStreetMap')
        self.target_shapely = None
        self.target_name = None

    def fetch_country_boundary(self, country_name):
        """Fetches the live OSM boundary for a specific country via Nominatim."""
        try:
            headers = {'User-Agent': 'TzofarTrajectoryAnalysis/1.6'}
            osm_url = f"https://nominatim.openstreetmap.org/search?q={country_name}&format=json&polygon_geojson=1&limit=1"
            response = requests.get(osm_url, headers=headers).json()
            
            if response and 'geojson' in response[0]:
                geojson = response[0]['geojson']
                self.target_name = country_name
                folium.GeoJson(
                    geojson,
                    name=f'{country_name} (OSM)',
                    style_function=lambda x: {
                        'fillColor': '#ffaf00',
                        'color': 'orange',
                        'weight': 2,
                        'fillOpacity': 0.2
                    }
                ).add_to(self.m)
                self.target_shapely = shape(geojson)
                return True
        except Exception as e:
            print(f"Warning: Failed to fetch boundary for {country_name}: {e}")
        return False

    def add_city_polygons(self, polygons_to_draw):
        for p in polygons_to_draw:
            folium.Polygon(
                locations=p['coords'],
                color='red', fill=True, fill_color='red', fill_opacity=0.4, weight=1
            ).add_to(self.m)

    def add_bounding_box(self, rect):
        folium.Polygon(
            locations=[(p[0], p[1]) for p in rect],
            color='green', weight=2, fill=False
        ).add_to(self.m)

    def add_uncertainty_sleeve(self, c_upper, c_lower, p_upper_end, p_lower_end):
        """Creates a continuous uncertainty sleeve with zero gaps using Centroid-Overlap."""
        cone_coords = [
            (c_upper[0], c_upper[1]), (p_upper_end[0], p_upper_end[1]),
            (p_lower_end[0], p_lower_end[1]), (c_lower[0], c_lower[1]),
            (c_upper[0], c_upper[1])
        ]
        cone_shapely = Polygon([(p[1], p[0]) for p in cone_coords]) # lng, lat

        if self.target_shapely:
            # 1. Calculate the 'Impact Zone' (Cone INTERSECT Country)
            target_poly = self.target_shapely.buffer(0) 
            impact_zone = cone_shapely.intersection(target_poly)
            
            if not impact_zone.is_empty:
                # 2. Get the Centroid of the target country for a guaranteed overlap point
                centroid = target_poly.centroid
                
                # 3. Determine the 'Weld Longitude'
                # We extend the flight path all the way to the centroid to ensure massive overlap
                weld_lng = centroid.x
                
                # 4. Create the 'Flight Path' (Cone INTERSECT Box up to centroid)
                # We use a box from the West (-180) to the centroid
                # This ensures the flight path is UNCLIPPED and SOLID until deep inside the country
                flight_path_mask = box(-180, -90, weld_lng, 90)
                flight_path = cone_shapely.intersection(flight_path_mask)
                
                # 5. Weld them together
                # The union of a solid cone (to the middle) and a clipped cone (the whole country)
                # is guaranteed to be continuous and perfectly clipped at the borders.
                sleeve_shapely = unary_union([flight_path, impact_zone])
                
                self._add_shapely_geom(sleeve_shapely)
                print(f"Trajectory processed with Centroid Weld at Lng {weld_lng:.4f}")
            else:
                print("Warning: Cone does not intersect target. Drawing full trajectory.")
                folium.Polygon(locations=cone_coords, color='#3388ff', fill=True, fill_opacity=0.3).add_to(self.m)
        else:
            folium.Polygon(locations=cone_coords, color='#3388ff', fill=True, fill_opacity=0.3).add_to(self.m)

    def _add_shapely_geom(self, geom):
        if geom.is_empty: return
        if geom.geom_type == 'Polygon':
            locations = [(p[1], p[0]) for p in geom.exterior.coords]
            folium.Polygon(
                locations=locations,
                color='#3388ff', weight=1, fill=True, fill_color='#3388ff', fill_opacity=0.4
            ).add_to(self.m)
        elif geom.geom_type in ['MultiPolygon', 'GeometryCollection']:
            for sub_p in geom.geoms: self._add_shapely_geom(sub_p)

    def save(self, file_path):
        self.m.save(file_path)
