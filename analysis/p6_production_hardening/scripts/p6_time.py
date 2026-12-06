"""ISO-week boundaries for fitted-instance P6 inference."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone


def week(day):
    year, number, _ = day.isocalendar()
    return f"{year:04d}-W{number:02d}"


def monday(label):
    year, number = label.split("-W")
    value = date.fromisocalendar(int(year), int(number), 1)
    if week(value) != label:
        raise ValueError("Week is not canonical ISO format")
    return value


@dataclass(frozen=True)
class IssueTime:
    label: str

    @property
    def start(self):
        return monday(self.label)

    @property
    def timestamp(self):
        return datetime.combine(self.start, time.min, timezone.utc)

    @property
    def last_completed(self):
        return self.target(-1)

    def target(self, horizon):
        return week(self.start + timedelta(weeks=horizon))

    def age(self, reference):
        return (self.start - monday(reference)).days // 7

    def extrapolation(self, reference, horizon):
        return self.age(reference) + horizon

    def completed(self, label):
        return monday(label) < self.start
