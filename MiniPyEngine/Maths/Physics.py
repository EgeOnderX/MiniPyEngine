"""Gravity and axis separated box movement shared by the player and NPCs."""
from Maths.Collision import overlaps


class Physics:
    GRAVITY = -18.0
    STEP_HEIGHT = 0.45

    @staticmethod
    def apply_gravity(position_y, velocity_y, dt, gravity=GRAVITY):
        velocity_y = max(-40.0, velocity_y + gravity * dt)
        return position_y + velocity_y * dt, velocity_y


def body_box(pos, radius, height):
    x, y, z = pos
    return (x - radius, y, z - radius), (x + radius, y + height, z + radius)


def move_body(pos, delta, radius, height, boxes, can_step=False):
    """Moves a feet-anchored box. Returns (new_pos, hit_floor, hit_ceiling, blocked)."""
    pos = list(pos)
    floor = ceiling = blocked = False
    # Sub-step so that fast movement cannot tunnel through thin walls.
    steps = max(1, int(max(abs(d) for d in delta) / (radius * 0.8)) + 1)
    for _ in range(steps):
        for axis in (1, 0, 2):
            d = delta[axis] / steps
            if d == 0:
                continue
            old = pos[axis]
            pos[axis] += d
            box = body_box(pos, radius, height)
            hits = [b for b in boxes if overlaps(box, b)]
            if not hits:
                continue
            if axis == 1:
                if d < 0:
                    pos[1] = max(b[1][1] for b in hits)
                    floor = True
                else:
                    pos[1] = min(b[0][1] for b in hits) - height
                    ceiling = True
                continue
            top = max(b[1][1] for b in hits)
            if can_step and 0 < top - pos[1] <= Physics.STEP_HEIGHT:
                lifted = [pos[0], top + 0.001, pos[2]]
                box = body_box(lifted, radius, height)
                if not any(overlaps(box, b) for b in boxes):
                    pos = lifted
                    continue
            pos[axis] = old
            blocked = True
    return tuple(pos), floor, ceiling, blocked
