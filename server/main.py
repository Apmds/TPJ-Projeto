import argparse
import logging
import sys
from pathlib import Path

from server.game_server import DEFAULT_PORT, Server

LOG_PATH = Path(__file__).resolve().parent / "server.log"


def main():
    # run from the project root: python -m server.main
    parser = argparse.ArgumentParser(description="Game server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP port to listen on")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG,
        handlers=[
            logging.FileHandler(LOG_PATH),
            logging.StreamHandler(),
        ]
    )
    try:
        s = Server(port=args.port)
    except OSError:
        logging.exception("Could not start the server")  # e.g. port already in use
        sys.exit(1)
    s.run()

if __name__ == "__main__":
    main()
