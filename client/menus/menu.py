from abc import ABC, abstractmethod

class Menu(ABC):
    @abstractmethod
    def draw(self):
        raise NotImplemented

    @abstractmethod
    def update(self):
        raise NotImplemented

    @abstractmethod
    def close(self):
        raise NotImplemented