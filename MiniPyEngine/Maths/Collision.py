import math


class AABB:
    def __init__(self, min_bounds, max_bounds):
        self.min_bounds = list(min_bounds)
        self.max_bounds = list(max_bounds)

    def intersects(self, other):
        return all(self.min_bounds[i] < other.max_bounds[i] and
                   self.max_bounds[i] > other.min_bounds[i] for i in range(3))


class Ray:
    def __init__(self, origin, direction):
        self.origin = list(origin)
        length = math.sqrt(sum(d * d for d in direction))
        self.direction = [d / length for d in direction] if length > 0 else [0, 0, -1]

    def at(self, t):
        return tuple(o + d * t for o, d in zip(self.origin, self.direction))


def overlaps(a, b):
    """True when two (min, max) boxes overlap (touching faces do not count)."""
    (al, ah), (bl, bh) = a, b
    return (al[0] < bh[0] and ah[0] > bl[0] and al[1] < bh[1] and ah[1] > bl[1]
            and al[2] < bh[2] and ah[2] > bl[2])


def ray_box(ray, box):
    """Slab test. Returns the hit distance (0 if the ray starts inside) or None."""
    t_min, t_max = 0.0, float("inf")
    lo, hi = box
    for i in range(3):
        d = ray.direction[i]
        if d != 0.0:
            t1 = (lo[i] - ray.origin[i]) / d
            t2 = (hi[i] - ray.origin[i]) / d
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > t_min:
                t_min = t1
            if t2 < t_max:
                t_max = t2
            if t_min > t_max:
                return None
        elif not lo[i] <= ray.origin[i] <= hi[i]:
            return None
    return t_min


def ray_aabb_intersection(ray, aabb):
    t = ray_box(ray, (aabb.min_bounds, aabb.max_bounds))
    return (False, 0.0) if t is None else (True, t)
