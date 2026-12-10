"""Physics constants shared by the server and the clients."""

PHYSICS_RATE = 60          # fixed steps per second on both sides

# Solver
SOLVER_ITERATIONS = 4      # velocity passes over the contacts per step
SLOP = 0.5                 # penetration (world units) left alone, avoids jitter
CORRECTION_PERCENT = 0.8   # share of the penetration beyond SLOP removed per step

# At 60 Hz this is 10 units per step: under half the thinnest wall (32) and well
# under the smallest prop (16) plus a player, so bodies can't tunnel through.
MAX_SPEED_CAP = 600.0

# Players (a circle). The visible sprite is about 12 units wide inside a 48 frame.
PLAYER_RADIUS = 6
PLAYER_MASS = 3.0
PLAYER_DRAG = 0.0          # the drive does the braking
PLAYER_RESTITUTION = 0.0   # walking into a wall stops you, no bounce

# Fraction of the gap between the player's velocity and the input velocity
# closed per second. Pressed against a wall, the drive pushes about
# MAX_SPEED * DRIVE_GAIN / PHYSICS_RATE**2 units in per step, so the resting
# depth is SLOP + that * (1 - CORRECTION_PERCENT) / CORRECTION_PERCENT (~1 unit).
DRIVE_GAIN = 15.0

# Props (boxes). Mass and drag are per type, in common/prop_types.py.
PROP_RESTITUTION = 0.2

# Bullets (small trigger circles moved at a constant velocity). At 60 Hz a
# bullet moves BULLET_SPEED / 60 (~8.3) units per step: less than the thinnest
# thing it can hit (a 16 unit prop plus its own diameter), so it can't skip
# through anything.
BULLET_RADIUS = 2
BULLET_SPEED = 500.0
BULLET_LIFETIME = 1.5      # seconds before a bullet that hit nothing disappears
# Bullets spawn this far from the shooter's center, at the tip of the gun.
MUZZLE_DISTANCE = 14
