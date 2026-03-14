import requests
import folium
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
            headers = {'User-Agent': 'TzofarTrajectoryAnalysis/1.0'}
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
                        'fillOpacity': 0.3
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
        """Creates a continuous clipped uncertainty sleeve."""
        cone_coords = [
            (c_upper[0], c_upper[1]), (p_upper_end[0], p_upper_end[1]),
            (p_lower_end[0], p_lower_end[1]), (c_lower[0], c_lower[1]),
            (c_upper[0], c_upper[1])
        ]
        cone_shapely = Polygon([(p[1], p[0]) for p in cone_coords]) # lng, lat

        if self.target_shapely:
            # Get bounds of the target country
            min_lng, min_lat, max_lng, max_lat = self.target_shapely.bounds
            
            # Determine the general direction of the cone to create an appropriate clipping mask
            # We want to keep the cone between Israel and the far side of the target country.
            # For simplicity, we create a very large bounding box that encompasses Israel and the target.
            # But we need to make sure we don't clip the "wrong" side if the target is West/South.
            
            # Let's use a more robust clipping: 
            # 1. Take the target country polygon.
            # 2. Add a 'corridor' between Israel and the target country.
            # 3. Intersect the cone with this union.
            
            # Find the midpoint of the exit side
            exit_mid = [(c_upper[1] + c_lower[1])/2.0, (c_upper[0] + c_lower[0])/2.0]
            target_centroid = self.target_shapely.centroid
            
            # Create a box that covers the area from the exit side to the target country
            # We'll just use a very large box that includes both and union it with the target
            env_box = box(
                min(exit_mid[0], min_lng) - 5.0,
                min(exit_mid[1], min_lat) - 5.0,
                max(exit_mid[0], max_lng) + 5.0,
                max(exit_mid[1], max_lat) + 5.0
            )
            
            # Actually, the simplest way to "end" at the border is to intersect with 
            # a mask that is (Everything) MINUS (Everything beyond the target country).
            # But "beyond" depends on direction.
            
            # Let's stick to the previous logic but generalize it:
            # Intersection with (Target Country + Huge box covering the path from Israel)
            # We'll calculate a 'safe' box that starts at the alert area and covers the target.
            
            path_box = box(
                min(exit_mid[0], min_lng, max_lng),
                min(exit_mid[1], min_lat, max_lat),
                max(exit_mid[0], min_lng, max_lng),
                max(exit_mid[1], min_lat, max_lat)
            ).buffer(2.0) # Buffer to ensure coverage
            
            clipping_mask = unary_union([self.target_shapely, path_box])
            
            # Final intersection
            sleeve_shapely = cone_shapely.intersection(clipping_mask)
            
            if not sleeve_shapely.is_empty:
                self._add_shapely_geom(sleeve_shapely)
        else:
            folium.Polygon(locations=cone_coords, color='#3388ff', fill=True, fill_opacity=0.3).add_to(self.m)

    def _add_shapely_geom(self, geom):
        if geom.geom_type == 'Polygon':
            folium.Polygon(
                locations=[(p[1], p[0]) for p in geom.exterior.coords],
                color='#3388ff', weight=1, fill=True, fill_color='#3388ff', fill_opacity=0.4
            ).add_to(self.m)
        elif geom.geom_type == 'MultiPolygon':
            for sub_p in geom.geoms: self._add_shapely_geom(sub_p)

    def save(self, file_path):
        self.m.save(file_path)
