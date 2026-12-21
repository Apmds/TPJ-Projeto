# Code mess report

Each item has four parts: **Problem**, **Where**, **Why it's bad** and **Fix**. Items are grouped by kind, and the biggest ones in each group come first.
The end of the report has a suggested order of work.

---

## A. Folder structure

### A1. `client/` mixes every layer in one flat folder
- **Where:** only the renderer (with the nine-patch) has its own package, `client/renderer/`. The `client/` root holds `camera.py`, `resource_loader.py`, `event_manager.py` (engine), `network_client.py` (network), `game_world.py`, `game_map.py` (game) and `debug_overlay.py` (UI).
- **Why bad:** you can't tell from the folder what belongs together. New files get dropped in the root by default.
- **Fix:** group the rest by layer too:
  ```
  client/renderer/  (as is) + camera
  client/core/      resource_loader, event_manager
  client/net/       network_client
  client/world/     game_world, game_map, player/, props/, weapons/
  client/ui/        button, text_box, debug_overlay
  client/input/     (as is, minus commands, see E5)
  client/menus/     (as is)
  ```

### A2. `common/` mixes the wire format, game data, the map and utilities
- **Where:** `common/` root: `messages.py`, `protocol.py` (network), `player_data.py`, `prop_data.py`, `bullet_data.py`, `prop_types.py`, `rules.py`, `movement.py` (game), `map_data.py`, `map_metadata.py`, `zones.py` (map), `fsm.py`, `timer.py`, `vector.py`, `rect.py` (utilities). `physics/` is the only subpackage, and it's already well organized.
- **Why bad:** same as A1.
- **Fix:** `common/net/`, `common/game/`, `common/map/`, `common/util/`, with `common/physics/` kept as is.

### A3. The server doesn't import like a package
- **Where:** `server/main.py` (`from server import Server`), `server/server.py` (`from server_states import ...`, `from game_state import ...`).
- **Why bad:** the server only runs from inside `server/` with `PYTHONPATH` set. The client and `common` use absolute imports and `pyproject.toml` installs `server` as a package, so the server is the odd one out.
- **Fix:** use `from server.server import Server` etc. and run it with `python -m server.main` from the root, like the client. The `client-spawns-server` branch does this.

### A4. Clutter in the repo root
- **Where:** `comando.txt` (firewall commands, untracked), `server.log` (one in the root and another in `server/`, written wherever the server was started), and `Sprout Lands - Sprites - Basic pack/` (hidden only by your local `.git/info/exclude`, so teammates see it as untracked).
- **Fix:** put the firewall commands in a "Running" section of the README. Write logs to one fixed place (e.g. `logs/`, gitignored). Move the source art pack out of the repo or into a gitignored `art_src/`.

---

## B. Big classes and duplicated systems

### B1. `GameState` (server) does everything
- **Where:** `server/game_state.py` (434 lines).
- **Problem:** one class holds the player registry, input queues, physics setup, bullet spawning and damage rules, prop placement, player spawning, phase timers and the network broadcasts.
- **Why bad:** hard to read and test, and every change touches the same file.
- **Fix:** split out:
  - `PropSpawner` (`make_props`, `place_prop`): only needs the map, so it can be a pure function.
  - `BulletSystem` (spawn, update, remove, damage).
  - Broadcasting (`world_state_arrays`, `broadcast_*`, `send_*`), into a small server network class.

  `GameState` keeps the players and the round.

### B2. `GameWorld` (client) does everything
- **Where:** `client/game_world.py` (479 lines).
- **Problem:** it mixes message dispatch, physics building, bullet prediction, reconciliation (replaying inputs) and about 90 lines of debug-overlay drawing and text.
- **Fix:**
  - Move `draw_colliders`, `debug_physics_lines` and `debug_player_lines` to `client/debug/world_debug.py`.
  - Move `reconcile_local_player` and `replay_inputs` into their own class (e.g. `Reconciler`).
  - Leave a small world class that applies server state.

### B3. Client and server simulate the world twice
- **Where:** each pair below exists once in `client/game_world.py` and once in `server/game_state.py`:
  - `build_physics` / `load_map` + `add_props`
  - `_drive_players` and `_sync_bodies` (written on both sides)
  - `_update_bullets` (both sides)
  - a `prop_bodies` list indexed by entity id (both sides)

  The bullet hit rule is also written twice: `Bullet.ignores` in `client/weapons/bullet.py` has a "same rules as the server" comment, and the server checks the same thing inside `_update_bullets`.
- **Why bad:** the client predicts with this code, so if the two copies drift apart, predictions go wrong and the game jitters. Every fix has to be made twice.
- **Fix:** add a shared `common` world class that owns the player, prop and bullet bodies plus the drive and sync hooks. The client adds prediction and reconciliation on top, and the server adds authority (damage, spawning). Put the hit rule in `common/rules.py` (e.g. `bullet_can_hit(shooter, target)`).

### B4. Message decoding is split between two files, and `Protocol` is mostly wrappers
- **Where:** `common/protocol.py` and `common/messages.py`.
- **Problem:**
  - About 15 of `Protocol`'s methods only call a constructor (`Protocol.register(name)` → `RegisterMessage(name)`).
  - `_parse_message` is a long if-chain that knows every message's layout. Some message classes have `from_bytes` and others are decoded inside the if-chain.
  - Adding a message means editing 4–5 places: `MessageType`, `DATA_STRUCTS`, the class, the parse chain and the `Protocol` wrapper.
- **Fix:** give each `Message` subclass its `TYPE` and a `decode(header, payload, sender)` classmethod, and keep a registry `MessageType → class`. `Protocol` keeps only `send_message` and `receive_message`, and callers build messages with the constructors directly.

### B5. Game concepts live in the network module
- **Where:** `PlayerRole` and `GamePhase` are defined in `common/messages.py`. `common/player_data.py`, `common/rules.py`, `server/server_states.py` and the client import them from there.
- **Why bad:** game data and rules depend on the wire format module when it should be the other way around. `messages.py` is also 524 lines.
- **Fix:** move them to `common/game/enums.py` (or similar), and have `messages.py` import them.

### B6. Menu flow depends on button text
- **Where:** `client/game.py` `handle_button_click`.
- **Problem:** it checks `if button.text == "Play"`, `"Options"`, `"Ready"`, `"Back"`, mixed with `isinstance` checks. Each menu handles clicks its own way: `KeyRemapMenu.handle_button_click`, `ServerMenu.get_connection`, and the rest are handled inside `Game`.
- **Why bad:** renaming a label (or translating it) breaks the game. Two menus with a "Back" button can't behave differently. `Game` has to know every menu's internals.
- **Fix:** each button gets an `on_click` callback, set by the menu that creates it. Menus ask `Game` to switch menus (e.g. through a `change_menu` callback or by returning the next menu), so `Game` only swaps menus. The shared `buttons` / `update` / `draw` loops move into the `Menu` base class.

### B7. The network connection is passed by hand between menus
- **Where:** `client/menus/waiting_menu.py` and `client/menus/game_menu.py` have the same `transfer_network`, `disconnect`, `leave` and `connection_failed` methods. The player name is encoded to bytes in the menus (`.encode("utf-8")[:16]`) and decoded back in `game.py` (twice) and in the menus.
- **Why bad:** the code is copied, and the 16-byte name limit is a magic number repeated in 4 places.
- **Fix:** add a `Session` object (network client + player name as `str`), created on Join and handed from menu to menu. Only `NetworkClient` deals with bytes and the name limit, using `PLAYER_NAME_STRUCT.size`.

### B8. Tuning values are scattered across the code
- **Where:**
  - Speeds: `common/movement.py`
  - `MAX_HP`: `common/player_data.py`
  - `BULLET_DAMAGE`, `MISS_PENALTY`: `server/game_state.py`
  - `PREGAME_SECONDS`, `ROUND_SECONDS`: `server/server_states.py`
  - `BULLET_LIFETIME`, `MUZZLE_DISTANCE`: `common/physics/materials.py` (gameplay values, not physics)
  - `interaction_range=70`: `client/game_world.py`
  - Host and port `127.0.0.1:50007`: 4 places (`server.py`, `network_client.py`, `waiting_menu.py`, `server_menu.py`)
  - `1280, 720`: `game.py` and `game_menu.py`
- **Fix:** add `common/config.py` (gameplay and network defaults) and `client/config.py` (window and UI).

### B9. Server state machine: two ways to change state, and repeated round logic
- **Where:** `server/server_states.py`.
- **Problem:**
  - `handle_message` returns a transition name, but `update` writes the string into `server.event` instead.
  - `PreGameState.update` and `GameplayState.update` both repeat simulate + broadcast + timer.
  - The win check (two `any(...)` loops plus three `broadcast(round_result)` branches) sits inside the state.
- **Fix:** have `update` return the transition name too, so there is only one way. Put the shared round tick in a `RoundState` base class. Move the winner logic to `round_winner(players, timer_expired) -> PlayerRole | None` in `common/rules.py` or `GameState`.

### B10. Singleton boilerplate is copied 4–5 times
- **Where:** `Renderer`, `EventManager`, `InputHandler`, `DebugOverlay` and `ResourceLoader` all repeat the same `__instance` / `get_instance` / "initialized twice" code.
- **Problem:** besides the copying, deep objects reach for singletons on their own: `Bullet.draw`, `Gun.shoot` and `Player.kill` call `get_instance()` inside, which hides what they depend on.
- **Fix (optional):** one small `Singleton` base class or decorator for the boilerplate. Where it's cheap, pass the renderer or event manager in instead.

---

## C. Bugs caused by the mess

### C1. Events nobody handles pile up forever
- **Where:** `Player.kill` posts `PLAYER_DIED` (`client/player/player.py`) and `TextBox` posts `TEXTBOX_SUBMIT` on Enter (`client/ui/text_box.py`). Nothing registers a handler for either.
- **Why bad:** custom events are not transient, so `EventManager` keeps them in `pending_events` and sends them again **every frame, forever**. The list grows with every death and every Enter press.
- **Fix:** remove the posts or add handlers. For safety, also make `EventManager` drop an event whose type has no handlers at all.

### C2. The FSM assumes the last state is the end state
- **Where:** `common/fsm.py` (`self.end = states[-1]`).
- **Problem:**
  - The player FSM lists `DeadState` last, so while dead, `dead_state.exit()` runs every frame.
  - `Button` adds a fake `State("End")` only to work around this.
  - A `Transition` can only start from one state, which is why there are duplicate `"die_idle"` / `"die_running"` transitions and the `f"die_{name}"` string in `Player.kill`.
  - The type hint `dict[Transition]` is wrong (`dict` takes two types).
- **Fix:** add an explicit `end_state=None` parameter, and let a `Transition` start from a tuple of states (or from any state).

### C3. `Menu` abstract methods raise the wrong thing
- **Where:** `client/menus/menu.py` uses `raise NotImplemented`.
- **Why bad:** `NotImplemented` is a constant, not an exception, so raising it gives a confusing `TypeError`. Also, `GameMenu` doesn't call `super().__init__()`, so it sets `renderer` by hand and has no background.
- **Fix:** use `raise NotImplementedError` (or just `...`), and call `super().__init__()` in `GameMenu`.

### C4. A stale alias
- **Where:** `client/game_world.py`: `self.props = self.prop_manager.props`.
- **Why bad:** `load_props` replaces the list, so `world.props` keeps pointing at the old, empty one. Nothing uses it yet, but someone will trust it.
- **Fix:** delete it.

---

## D. Dead code and leftovers

| What | Where |
|---|---|
| `max_speed`, `acceleration`, `ready` (and its setter) are never used. `base_speed` is used only by `IdleState`, which repeats what `update_speed` already does | `client/player/player.py` |
| `aim_at` (unused) | `client/weapons/gun.py` |
| `Camera.move`, `Renderer.world_rect_to_screen` (unused) | `client/camera.py`, `client/renderer.py` |
| `Prop.size` (appears unused) | `client/props/prop.py` |
| `Message.print` (unused) | `common/messages.py` |
| `has_named_header(message_type, from_client)` ignores `message_type` | `common/messages.py` |
| The TCP code in `Connection` (`is_tcp`, `sendall`, `recv`): the game is UDP only | `common/protocol.py` |
| `EndState` can never be reached | `server/server_states.py` |
| `TextBox.update` is just `pass` | `client/ui/text_box.py` |
| `"This is the game"` placeholder text and a hardcoded `(1280/2, ...)` position | `client/menus/game_menu.py` |
| A commented-out `print` | `common/fsm.py` `State.enter` |
| The local player spawns at `randint(100, 1180)` but the server overwrites it | `client/game_world.py` |
| `GameWorld.draw(local_player_name)` filters out the local player, but `players` never contains it | `client/game_world.py` |
| Many `Player` properties only forward to `PlayerData` (some with type checks). Code uses both `player.hp` and `player.data.hp` | `client/player/player.py` |

**Fix:** delete them. For `Player`, keep only the properties that add behavior (`hp` → `kill`, `morph_type` → body and sprite, `position` → body) and read the rest through `player.data`.

---

## E. Smaller inconsistencies

### E1. Two logging styles
- **Where:** the client uses `print("[map] ...")`, `print("[resources] ...")`, `print("[settings] ...")` and plain prints in `network_client.py`, while the server uses `logging`. `server/server.py` also calls `logging.basicConfig` at import time, so importing it creates `server.log` wherever you happen to be.
- **Fix:** use `logging` everywhere, configured once in each `main()` (the `client-spawns-server` branch does this for the server).

### E2. UI layout is done differently in each menu
- **Where:** `client/menus/*`, `client/ui/button.py`.
- **Problem:**
  - Some menus place buttons once in `__init__`, while `MainMenu`, `WaitingMenu` and `KeyRemapMenu` recompute positions every frame in `update`.
  - The same centering math is repeated in every menu.
  - Every menu passes a `color` (`(0, 255, 0)`) to `Button`, but the default nine-patch style ignores it.
  - `style=ButtonStyle.default()` is a default argument, so it runs once at import time.
  - The white `(255, 255, 255)` tuple is written about 12 times across the menus, `text_box.py` and `game_world.py`.
- **Fix:** add a small layout helper (e.g. "center these buttons in a column") and theme constants (colors and font sizes). Remove the `color` parameter, and use `style=None` → `ButtonStyle.default()`.

### E3. Inconsistent code style
- Imports are mixed: relative `.menu` next to absolute ones in the menus, and imports in no particular order (e.g. `common.map_data` and `common.timer` after `common.vector` in `game_state.py`).
- Docstrings mix `'''` and `"""` (`server.py`, `server_states.py`).
- `RegisterResponse` is indented 12 spaces, and `network_client.py` reads `message.data` as a tuple instead of `message.response_code`.
- Typos: "evetns" (`input_handler.py`), "indefinetely" (`server.py`), "`entity_id` server for" (`prop_data.py`). `input_handler.py` also has 4 blank lines in a row.
- **Fix:** run `ruff check --fix` and `ruff format` once, and add a `[tool.ruff]` section to `pyproject.toml` so it stays consistent.

### E4. Shooting goes through events with hidden ordering
- **Where:** `Gun.shoot` posts `GUN_SHOT`. `GameMenu` handles it first (priority 10, returns `False` on purpose) and `GameWorld` handles it second (consumes it).
- **Why bad:** the code only works if the priorities are right, which you can't see from either class. An event is used here as a hidden function call between objects that already know each other.
- **Fix:** have `ShootCommand` call `world.shoot(player)`. That spawns the local bullet and calls one `on_shot` callback, which `GameMenu` sets to `network.send_shot`.

### E5. The input package depends on the game
- **Where:** `client/input/commands.py` imports `client.game_world` and `client.player`.
- **Why bad:** input is the low-level layer, but here it depends on the game layer, which makes circular imports likely as the code grows.
- **Fix:** move `commands.py` next to `client/player/controller.py` (or into `client/world/`).

### E6. Extra caches on top of `ResourceLoader`
- **Where:** the global `_gun_image` in `gun.py` and `ButtonStyle.__default` in `button.py`.
- **Fix:** minor. Fine to keep, but if `ResourceLoader` gets a "derived asset" cache, both can go.

---

## Suggested order

1. **Quick and safe:** C1–C4, the deletions in D, and E3 (ruff). These change no behavior except fixing bugs.
2. **Moves:** A1–A3, E5, B5. Only imports change; the tests catch mistakes.
3. **Small refactors:** B4 (protocol), B6 + B7 (menus and session), B8 (config), B9 (server states), E1, E2, E4.
4. **Big splits:** B3 (shared world) first, then B1 and B2 become much smaller on their own.
