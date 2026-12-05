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


class DeviceLocation(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy: Optional[float] = Field(None, ge=0)
    capturedAt: Optional[str] = None


class ReportSummary(BaseModel):
    totalItems: int
    severityScore: int
    severityLabel: str
    averageConfidence: float
    areaDensity: float = 0.0
    categoryCounts: Dict[str, int]
    recommendations: List[str]
    environmentalImpact: str
    deviceLocation: Optional[DeviceLocation] = None


class AnalysisResponse(BaseModel):
    id: str
    fileName: str
    analyzedAt: str
    mode: str = "yolov8"
    isSimulated: bool = False
    severityScore: int
    severityLabel: str
    averageConfidence: float
    areaDensity: float = 0.0
    detections: List[DetectionItem]
    categoryCounts: Dict[str, int]
    deviceLocation: Optional[DeviceLocation] = None
    annotatedImage: Optional[str] = Field(
        None, description="Base64 encoded JPEG data URL of detection visual"
    )
    report: Optional[ReportSummary] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    modelLoaded: bool
    isPlasticModel: bool = True
    databaseBackend: str = "sqlite"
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
