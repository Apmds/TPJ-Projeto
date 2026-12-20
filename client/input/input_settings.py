"""Keeps the InputMap in the settings file, under the "input_map" key.

Other keys of the file are left alone, so other settings can live there too.
"""

import json
from pathlib import Path
from typing import Any

from client.input.input_map import InputMap
from client.config import SETTINGS_PATH, SETTINGS_INPUT_MAP_KEY


def load_input_map(input_map: InputMap, path: Path = SETTINGS_PATH) -> None:
    """Load the bindings saved in `path` into `input_map`.

    With no file (or no input map in it) the defaults are used and saved. An
    unreadable file falls back to the defaults without being overwritten.
    """
    try:
        settings = _read_settings(path)
    except FileNotFoundError:
        settings = None
    except (OSError, ValueError) as error:
        print(f"[settings] could not read {path}: {error}; using default bindings")
        input_map.reset_defaults()
        return

    if settings is None or SETTINGS_INPUT_MAP_KEY not in settings:
        input_map.reset_defaults()
        save_input_map(input_map, path)
        return

    try:
        input_map.load_dict(settings[SETTINGS_INPUT_MAP_KEY])
    except (ValueError, KeyError, TypeError) as error:
        print(f"[settings] invalid input map in {path}: {error}; using default bindings")
        input_map.reset_defaults()


def save_input_map(input_map: InputMap, path: Path = SETTINGS_PATH) -> None:
    """Write `input_map` to `path`, keeping the file's other settings."""
    try:
        settings = _read_settings(path)
    except (OSError, ValueError):
        settings = {}  # missing or broken: start a fresh file
    settings[SETTINGS_INPUT_MAP_KEY] = input_map.to_dict()

    # write a temporary file and swap it in, so a crash never leaves half a file
    temp_path = path.with_name(path.name + ".tmp")
    try:
        temp_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        temp_path.replace(path)
    except OSError as error:
        print(f"[settings] could not save {path}: {error}")


def _read_settings(path: Path) -> dict[str, Any]:
    """Raises OSError if the file can't be read, ValueError if it isn't a JSON object."""
    settings = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(settings, dict):
        raise ValueError("settings must be a JSON object")
    return settings
