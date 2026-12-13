from dataclasses import asdict, fields

from sqlalchemy import Engine, update
from sqlalchemy.orm import Session

from src.database.models import PreferencesRecord
from src.models.preferences import Preferences


def read_preferences(session: Session) -> Preferences:
    row = session.get(PreferencesRecord, 1)
    return Preferences(**{f.name: getattr(row, f.name) for f in fields(Preferences)})


class PreferencesRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def get(self) -> Preferences:
        with Session(self.engine) as session:
            return read_preferences(session)

    def save(self, preferences: Preferences) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                update(PreferencesRecord)
                .where(PreferencesRecord.id == 1)
                .values(**asdict(preferences))
            )
