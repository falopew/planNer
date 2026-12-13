from src.database.preferences_repository import PreferencesRepository
from src.engine.planning_day import validate_preferences
from src.models.preferences import Preferences


class PreferencesService:
    def __init__(self, repository: PreferencesRepository) -> None:
        self._repository = repository

    def get(self) -> Preferences:
        preferences = self._repository.get()
        validate_preferences(preferences)
        return preferences

    def save(self, preferences: Preferences) -> None:
        validate_preferences(preferences)
        self._repository.save(preferences)
