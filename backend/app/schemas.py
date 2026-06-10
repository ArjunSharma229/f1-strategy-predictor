"""Pydantic request/response models — the API contract."""
from pydantic import BaseModel, Field
from typing import Optional


class Scenario(BaseModel):
    """A race situation the user wants a strategy call for.
    `circuit` is an Ergast/Jolpica circuitId (e.g. marina_bay = Singapore)."""
    circuit: str = Field(..., examples=["silverstone"])
    driver: str = Field("VER", examples=["VER"])
    current_lap: int = Field(..., ge=1, le=78, examples=[28])
    tyre_age: int = Field(..., ge=0, le=78, examples=[24])
    position: int = Field(..., ge=1, le=20, examples=[3])
    gap_ahead: float = Field(..., ge=0, examples=[2.1])
    gap_behind: float = Field(..., ge=0, examples=[1.8])
    deg_slope: Optional[float] = Field(
        None, description="Observed sec/lap rise this stint. Estimated if omitted."
    )


class Factor(BaseModel):
    label: str
    value: str
    contribution: float  # signed feature contribution toward the prediction


class Prediction(BaseModel):
    optimal_pit_lap: int
    laps_to_pit: int          # <=0 means the window has passed
    window_passed: bool
    predicted_stint_length: float
    uncertainty_laps: float   # +/- band from model residuals
    confidence: float         # 0..1, derived from uncertainty
    top_factors: list[Factor]
    narrative: str
    model_version: str


class ModelInfo(BaseModel):
    version: str
    trained_at: Optional[str]
    mae_laps: Optional[float]
    rmse_laps: Optional[float]
    n_train_rows: Optional[int]
    seasons_seen: list[int]
