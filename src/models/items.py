from src.models.event import Event
from src.models.reminder import Reminder
from src.models.task import TaskBlock

Occupant = Event | TaskBlock
CalendarItem = Occupant | Reminder
