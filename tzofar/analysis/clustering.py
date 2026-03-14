import numpy as np
from sklearn.cluster import DBSCAN

def filter_cities_dbscan(cities_data, city_names, eps=0.08, min_samples=5):
    """
    Clusters cities based on their center coordinates to remove outliers.
    Returns (core_city_names, outlier_city_names)
    """
    city_coords = []
    valid_city_names = []
    
    for name in city_names:
        city = cities_data.cities.get(name)
        if city:
            city_coords.append([city.latitude, city.longitude])
            valid_city_names.append(name)
            
    if not city_coords:
        return [], []
        
    X = np.array(city_coords)
    clustering = DBSCAN(eps=eps, min_samples=min_samples).fit(X)
    labels = clustering.labels_
    
    unique_labels = set(labels) - {-1}
    if not unique_labels:
        return valid_city_names, [] # No outliers found or too few points
        
    counts = {label: list(labels).count(label) for label in unique_labels}
    largest_cluster_label = max(counts, key=counts.get)
    
    core_cities = [valid_city_names[i] for i in range(len(labels)) if labels[i] == largest_cluster_label]
    outlier_cities = [valid_city_names[i] for i in range(len(labels)) if labels[i] != largest_cluster_label]
    
    return core_cities, outlier_cities
