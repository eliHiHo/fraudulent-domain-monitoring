from typing import List
from enum import Enum
from shared.persistence.adapter import DBAdapter
from shared.persistence.objects import OrderLog
import json
import time


class LogLevel(Enum):
    DEBUG = -1
    INFO = 0
    WARN = 1
    ERR = 2
    FAIL = 3

    def __eq__(self, other):
        if isinstance(other, LogLevel):
            return self.value == other.value
        return self.value == other

    def __ne__(self, other):
        return not self.__eq__(other)


class Logger:
    db: DBAdapter
    log_levels: List[LogLevel]
    order_id = None

    def __init__(self, db: DBAdapter, log_levels: List[LogLevel] = []):
        self.log_levels = log_levels
        self.db = db

    def log_console(self, component: str, level: LogLevel, message: str):
        if level in self.log_levels:
            print(
                f"[{level.name}] ({component}) @ {str(time.ctime(time.time()))}: {message}",
                flush=True,
            )

    def select_order(self, order_id: int):
        self.order_id = order_id

    def log_order(
        self,
        component: str,
        level: LogLevel,
        message: str,
    ) -> OrderLog:
        if self.order_id is not None:
            if level in self.log_levels:
                def cb(log: str, success: bool):
                    jso = json.loads(log)
                    jso["log"].append(
                        {
                            "timestamp": time.ctime(time.time()),
                            "component": component,
                            "loglevel": level.name,
                            "text": message,
                        }
                    )
                    return (json.dumps(jso), success and level != LogLevel.FAIL)

                return self.db.update_log(self.db.get_order(self.order_id), cb)
            else:
                def cb(log: str, success: bool):
                    return (log, success and level != LogLevel.FAIL)

                return self.db.update_log(self.db.get_order(self.order_id), cb)
        else:
            raise ValueError("No order selected!")

    def log_all(self, component: str, level: LogLevel, message: str) -> OrderLog:
        self.log_console(component, level, message)
        if self.order_id is not None:
            return self.log_order(component, level, message)
