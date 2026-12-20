from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Crop = Literal["Cotton","Soybean"]
Mode = Literal["demo","real"]

class Health(BaseModel):
    status: str
    mode: Mode
    model_count: int

class Ready(BaseModel):
    ready: bool
    mode: Mode
    models_ready: bool
    crops: list[Crop]

class Condition(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    crop: Crop
    name: str
    type: str
    names: dict[str,str]
    signs: dict[str,str]
    symptoms: str
    organic: str
    prevention: str
    source: str
    review_status: str

class Validation(BaseModel):
    accepted: bool
    message: str
    checks: dict[str,float|int]
    leaf_verified: bool

class Routing(BaseModel):
    status: Literal["success","rejected","demo"]
    crop: Crop|None = None
    confidence: float|None = Field(None,ge=0,le=1)

class Prediction(Routing):
    model_config = ConfigDict(extra="allow")
    prediction_id: str
    mode: Mode
    inference_time_ms: float
    disease_id: str|None = None
    disease: str|None = None
    model: str|None = None
    model_version: str|None = None
    advisory: Condition|None = None
    severity: None = None
    gradcam: str|None = None
    heatmap: str|None = None
    notes: str

class Inventory(BaseModel):
    mode: Mode
    models: list[dict]

class Receipt(BaseModel):
    status: Literal["recorded"]
