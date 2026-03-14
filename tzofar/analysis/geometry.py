import numpy as np
from scipy.spatial import ConvexHull
import math

def minimum_bounding_rectangle(points):
    """
    Finds the minimum bounding rectangle of a set of points.
    Returns the corners of the rectangle, center, long-side direction, and dimensions.
    """
    if len(points) < 3:
        # Fallback for very few points: simple box
        min_p, max_p = np.min(points, axis=0), np.max(points, axis=0)
        c1 = [min_p[0], min_p[1]]
        c2 = [max_p[0], min_p[1]]
        c3 = [max_p[0], max_p[1]]
        c4 = [min_p[0], max_p[1]]
        rect = np.array([c1, c2, c3, c4])
        center = np.mean(rect, axis=0)
        direction = np.array([0, 1]) # Default East
        dims = (max_p[1]-min_p[1], max_p[0]-min_p[0])
        return rect, direction, dims

    hull = ConvexHull(points)
    hull_points = points[hull.vertices]

    min_area = float('inf')
    best_rect = None
    best_direction = None
    best_dims = None

    for i in range(len(hull_points)):
        p1 = hull_points[i]
        p2 = hull_points[(i + 1) % len(hull_points)]

        edge_vec = p2 - p1
        edge_len = np.linalg.norm(edge_vec)
        if edge_len == 0: continue
        edge_dir = edge_vec / edge_len
        ortho_dir = np.array([-edge_dir[1], edge_dir[0]])

        projections_edge = np.dot(points, edge_dir)
        projections_ortho = np.dot(points, ortho_dir)

        min_e, max_e = np.min(projections_edge), np.max(projections_edge)
        min_o, max_o = np.min(projections_ortho), np.max(projections_ortho)

        area = (max_e - min_e) * (max_o - min_o)

        if area < min_area:
            min_area = area
            c1 = min_e * edge_dir + min_o * ortho_dir
            c2 = max_e * edge_dir + min_o * ortho_dir
            c3 = max_e * edge_dir + max_o * ortho_dir
            c4 = min_e * edge_dir + max_o * ortho_dir
            best_rect = np.array([c1, c2, c3, c4])
            
            if (max_e - min_e) > (max_o - min_o):
                best_direction = edge_dir
                best_dims = (max_e - min_e, max_o - min_o) # (length, width)
            else:
                best_direction = ortho_dir
                best_dims = (max_o - min_o, max_e - min_e)

    # Normalize direction to point East
    if best_direction[1] < 0:
        best_direction = -best_direction

    return best_rect, best_direction, best_dims

def project_point(start, base_direction, angle_offset_deg, distance):
    """Projects a point from start in base_direction + angle_offset."""
    base_angle = math.atan2(base_direction[0], base_direction[1])
    angle = base_angle + math.radians(angle_offset_deg)
    return [
        start[0] + distance * math.sin(angle),
        start[1] + distance * math.cos(angle)
    ]
