from collections.abc import Hashable, Mapping


class State:
    def __init__(self, name) -> None:
        self.name = name

    def enter(self, object):
        #print(f"Entering {self.name}")
        pass

    def update(self, object):
        pass

    def exit(self, object):
        pass

class Transition:
    def __init__(
        self,
        _from: State | tuple[State, ...] | None,
        _to: State,
    ) -> None:
        self._from = (_from,) if isinstance(_from, State) else _from
        self._to = _to

    def can_start_from(self, state: State) -> bool:
        return self._from is None or state in self._from

class FSM:
    def __init__(
        self,
        states: list[State],
        transitions: Mapping[Hashable, Transition],
        end_state: State | None = None,
    ) -> None:
        self._states = states
        self._transitions = transitions

        self.current: State = self._states[0]
        self.end_state = end_state

    def update(self, event: Hashable | None, object: object) -> bool:
        if event:
            trans = self._transitions.get(event)
            if trans and trans.can_start_from(self.current):
                self.current.exit(object)
                self.current = trans._to
                self.current.enter(object)
        self.current.update(object)

        if self.current is self.end_state:
            self.current.exit(object)
            return False
        return True
