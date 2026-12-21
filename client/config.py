from pathlib import Path

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
WINDOW_SIZE = (WINDOW_WIDTH, WINDOW_HEIGHT)

CLIENT_ASSETS_DIR = Path(__file__).resolve().parent / "assets"
PLACEHOLDER_IMAGE_COLOR = (255, 0, 255)  # magenta, so a missing image stands out
PLACEHOLDER_IMAGE_SIZE = 16

BACKGROUND_PATH = "background/bg.png"

# Settings
SETTINGS_PATH = Path("settings.json")
SETTINGS_INPUT_MAP_KEY = "input_map"

# Inputs kept for replay: 1 s at one input per frame. If the server falls further
# behind, the oldest are dropped and can't be replayed.
MAX_PENDING_INPUTS = 60
# REGISTER is resent at this rate until answered: the server may not be up yet or the datagram lost
REGISTER_RETRY_INTERVAL = 0.1

# Hosting (server spawned by the client)
HOST_CONNECT_TIMEOUT = 1.0  # seconds a hosted server gets to start and accept us
LOCAL_SERVER_STOP_TIMEOUT = 1.0  # seconds to wait for a clean exit before killing

# Rendered sizes kept per patch. Widgets rarely change size, so this stays small.
NINE_PATCH_CACHE_LIMIT = 32

DEFAULT_BUTTON_IMAGE = "buttons/button.png"
DEFAULT_BUTTON_MARGINS = (12, 12, 12, 15)

# Player
PLAYER_SPRITESHEET = "player/player_spritesheet.png"
PLAYER_SHEET_ROWS = 4  # rows: down, up, left, right
PLAYER_SHEET_COLS = 4  # cols: idle1, idle2, running1, running2
PLAYER_DIRECTIONS = ("down", "up", "left", "right")
PLAYER_ANIM_FPS = 4

# Gun
GUN_IMAGE = "player/gun.png"
GUN_ORBIT_RADIUS = 9  # distance from the player's center to the gun's center

BULLET_COLOR = (255, 230, 120)

# Tilemap
TILESET_PATH = "tileset/tileset.png"
SHEET_TILE = 16     # pixels per tile in the tileset image
# space with no tiles is filled with the water color
FILL_COLOR = (155, 212, 195)
