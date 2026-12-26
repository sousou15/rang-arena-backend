from pydantic import BaseModel


class Statistics(BaseModel):
    games: int
    wins: int
    losses: int
    draws: int
    win_rate: float
    damage_dealt: int
    damage_taken: int
    healing_done: int
    shields_given: int


class ClassStatistics(Statistics):
    class_id: str
