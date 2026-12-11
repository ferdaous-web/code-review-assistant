import json
from datetime import datetime, timezone


class Task:
    def __init__(self, title, priority=3):
        if not 1 <= priority <= 5:
            raise ValueError("priority must be between 1 and 5")
        self.title = title
        self.priority = priority
        self.done = False
        self.created = datetime.now(timezone.utc)

    def complete(self):
        self.done = True

    def to_dict(self):
        return {"title": self.title, "priority": self.priority,
                "done": self.done, "created": self.created.isoformat()}


class TaskList:
    def __init__(self):
        self._tasks = []

    def add(self, title, priority=3):
        task = Task(title, priority)
        self._tasks.append(task)
        return task

    def pending(self):
        return sorted((t for t in self._tasks if not t.done),
                      key=lambda t: t.priority)

    def export(self):
        return json.dumps([t.to_dict() for t in self._tasks], indent=2)
