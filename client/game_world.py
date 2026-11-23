from random import randint

import pygame

from common.protocol import Message, MessageType
from client.event_manager import Event, EventManager, EventType, EventKeys
from player.controller import PlayerController
from player.player import Player
from props.prop import Prop
from props.prop_manager import PropManager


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
        self.morphed_prop: Prop | None = None
        self.controller = PlayerController(self.player)
        self.prop_manager = PropManager(count=12, interaction_range=70)
        EventManager.get_instance().register_handler(EventType.KEYDOWN, self.handle_keydown)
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
        if self.morphed_prop is not None:
            self.morphed_prop = None
            return

        prop = self.get_nearest_prop()
        if prop is not None:
            self.morphed_prop = prop

    def update(self, dt: float) -> None:
        self.controller.update()
        self.player.update(dt)


    def handle_message(self, message: Message) -> None:
        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            self.players = {
                name: self.players.get(name, Player())
                for name, ready in message.players
            }
            return

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            name = message.name.rstrip(bytes(1)).decode("utf-8", errors="replace")
            player = self.players.setdefault(name, Player())
            player.position = pygame.Vector2(*message.position)
            player.color = message.color

    def draw(self, display, local_player_name: str) -> None:
        self.prop_manager.draw(display)

        for name, player in self.players.items():
            if name != local_player_name:
                player.draw(display)

        if self.morphed_prop is None:
            self.player.draw(display)
        else:
            self.morphed_prop.draw_at(display, self.player.position)
