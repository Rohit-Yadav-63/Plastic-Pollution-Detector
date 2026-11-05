from pydantic import BaseModel, Field
from typing import Optional, List, Dict

class BoundingBox(BaseModel):
    x: float = Field(..., description="Normalized minimum x coordinate (0.0 to 1.0)")
    y: float = Field(..., description="Normalized minimum y coordinate (0.0 to 1.0)")
    width: float = Field(..., description="Normalized box width (0.0 to 1.0)")
    height: float = Field(..., description="Normalized box height (0.0 to 1.0)")

class DetectionItem(BaseModel):
    id: str
    category: str
    rawCategory: str
    confidence: float
    box: BoundingBox

class ReportSummary(BaseModel):
    totalItems: int
    severityScore: int
    severityLabel: str
    averageConfidence: float
    categoryCounts: Dict[str, int]
    recommendations: List[str]
    environmentalImpact: str

class AnalysisResponse(BaseModel):
    id: str
    fileName: str
    analyzedAt: str
    mode: str = "yolov8"
    isSimulated: bool = False
    severityScore: int
    severityLabel: str
    averageConfidence: float
    detections: List[DetectionItem]
    categoryCounts: Dict[str, int]
    annotatedImage: Optional[str] = Field(None, description="Base64 encoded JPEG data URL of detection visual")
    report: Optional[ReportSummary] = None

class HealthResponse(BaseModel):
    status: str
    version: str
    modelLoaded: bool
    modelPath: str
    classes: List[str]

class AuthUser(BaseModel):
    id: str
    email: str
    fullName: str
    isDemo: bool = False

class AuthResponse(BaseModel):
    user: AuthUser
    token: Optional[str] = "session-token"

class LoginRequest(BaseModel):
    email: str
    password: str

class SignupRequest(BaseModel):
    fullName: str
    email: str
    password: str

