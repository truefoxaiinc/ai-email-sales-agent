from typing import Literal

from pydantic import BaseModel

ConnectionStatus = Literal["connected", "disconnected"]


class SystemStatus(BaseModel):
    api: Literal["connected"] = "connected"
    database: ConnectionStatus
    redis: ConnectionStatus
