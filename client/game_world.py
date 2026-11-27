from random import randint

import pygame

from common.messages import Message, MessageType
from common.prop_data import PropData
from client.event_manager import Event, EventManager, EventType, EventKeys
from client.player.controller import PlayerController
from client.player.player import Player
from client.props.prop import Prop
from client.props.prop_manager import PropManager


class GameWorld:
    def __init__(self):
        self.player = Player(
            randint(100, 1180),
            randint(100, 620),
            randint(0, 255),
            randint(0, 255),
            randint(0, 255),
        )
        self.players: dict[str, Player] = {}
        self.controller = PlayerController(self.player)
        self.prop_manager = PropManager(interaction_range=70)
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.KEYDOWN, self.handle_keydown)
        self.event_manager.register_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
        self.props = self.prop_manager.props

    def get_nearest_prop(self) -> Prop | None:
        return self.prop_manager.find_nearest(self.player.position)

    def handle_keydown(self, event: Event) -> bool:
        if EventManager.get_instance().keyboard_captured:
            return False

        if event.get("key") == EventKeys.E:
            self.toggle_morph()
            return True

        return False

    def toggle_morph(self) -> None:
        if self.player.morphed:
            self.player.toggle_morph()
            return

        prop = self.get_nearest_prop()
        if prop is not None:
            self.player.toggle_morph(prop)

    def update(self, dt: float) -> None:
        self.controller.update()
        self.player.update(dt)
        # Remote players have no input; update advances their animations
        for player in self.players.values():
            player.update(dt)


    def handle_message_event(self, event: Event) -> bool:
        message = event.get("message")
        if message is None:
            return False
        return self.handle_message(message)

    def handle_message(self, message: Message) -> bool:
        if message.message_type is MessageType.MAP_LOAD:
            props = [
                PropData(prop_x, prop_y, prop_width, prop_height)
                for prop_x, prop_y, prop_width, prop_height in message.props
            ]
            self.prop_manager.load_props(props)
            return True

        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            self.players = {
                name: self.players.get(name, Player())
                for name, ready in message.players
            }
            return True

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            name = message.name.rstrip(bytes(1)).decode("utf-8", errors="replace")
            player = self.players.setdefault(name, Player())
            player.position = pygame.Vector2(*message.position)
            player.color = message.color
            player.morphed = message.morphed
            player.morph_size = pygame.Vector2(message.morph_width, message.morph_height)
            return True

        return False

    def draw(self, display, local_player_name: str) -> None:
        self.prop_manager.draw(display)

        for name, player in self.players.items():
            if name != local_player_name:
                player.draw(display)

        self.player.draw(display)

    def close(self) -> None:
        self.event_manager.unregister_handler(EventType.KEYDOWN, self.handle_keydown)
        self.event_manager.unregister_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
