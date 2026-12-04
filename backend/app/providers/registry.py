from typing import Dict, Type

from app.providers.base import BaseProvider
from app.providers.emall import EmallProvider


class ProviderRegistry:
    """Registry of shop providers.

    Maps shop names to provider classes. To add a new shop,
    register its provider class here.
    """

    def __init__(self):
        self._providers: Dict[str, Type[BaseProvider]] = {}
        self._instances: Dict[str, BaseProvider] = {}

    def register(self, name: str, provider_class: Type[BaseProvider]) -> None:
        self._providers[name] = provider_class

    def get(self, name: str) -> BaseProvider:
        if name not in self._providers:
            raise KeyError(f"Provider '{name}' is not registered")
        if name not in self._instances:
            self._instances[name] = self._providers[name]()
        return self._instances[name]

    def list(self) -> list:
        return list(self._providers.keys())


registry = ProviderRegistry()
registry.register("emall", EmallProvider)
