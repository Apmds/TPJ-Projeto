from common.util.vector import Vec2

from client.input.actions import InputAction
from client.world.player.commands import AimCommand, Command, MoveCommand, ShootCommand, ToggleMorphCommand
from client.input.input_handler import InputDevice, InputHandler
from client.renderer.renderer import Renderer


class PlayerController:
    """Turns the local player's input actions into commands for the game to run."""

    def __init__(self, player):
        self.player = player
        self.input = InputHandler.get_instance()

    def update(self) -> list[Command]:
        commands: list[Command] = [MoveCommand(self._axis_vector(
            InputAction.MOVE_LEFT, InputAction.MOVE_RIGHT, InputAction.MOVE_UP, InputAction.MOVE_DOWN,
        ))]

        if self.player.gun is not None:
            commands.append(AimCommand(self._aim_direction()))
        if self.input.just_pressed(InputAction.SHOOT):
            commands.append(ShootCommand())
        if self.input.just_pressed(InputAction.MORPH):
            commands.append(ToggleMorphCommand())
        return commands

    def _axis_vector(self, left, right, up, down) -> Vec2:
        return Vec2(self.input.strength(right) - self.input.strength(left), self.input.strength(down) - self.input.strength(up))

    def _aim_direction(self) -> Vec2:
        if self.input.last_device is InputDevice.GAMEPAD:
            # a released stick gives zero, which keeps the last aim
            return self._axis_vector(
                InputAction.AIM_LEFT, InputAction.AIM_RIGHT, InputAction.AIM_UP, InputAction.AIM_DOWN,
            )
        mouse = Renderer.get_instance().screen_to_world(self.input.mouse_position())
        return Vec2(mouse) - Vec2(self.player.position)
