"""Physics constants shared by the server and the clients."""

PHYSICS_RATE = 60          # fixed steps per second on both sides

# Solver
SOLVER_ITERATIONS = 4      # velocity passes over the contacts per step
SLOP = 0.5                 # penetration (world units) left alone, avoids jitter
CORRECTION_PERCENT = 0.8   # share of the penetration beyond SLOP removed per step

# At 60 Hz this is 10 units per step: under half the thinnest wall (32) and well
# under the smallest prop (16) plus a player, so bodies can't tunnel through.
MAX_SPEED_CAP = 600.0
