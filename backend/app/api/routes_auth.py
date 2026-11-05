from fastapi import APIRouter, HTTPException, status
from ..models.schemas import AuthResponse, AuthUser, LoginRequest, SignupRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=AuthResponse)
async def login(credentials: LoginRequest):
    if not credentials.email or not credentials.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email and password are required.",
        )
    user = AuthUser(
        id=f"user-{abs(hash(credentials.email)) % 100000}",
        email=credentials.email,
        fullName=credentials.email.split("@")[0].capitalize(),
        isDemo=False,
    )
    return AuthResponse(user=user, token=f"token-{user.id}")

@router.post("/signup", response_model=AuthResponse)
async def signup(data: SignupRequest):
    if not data.email or not data.password or not data.fullName:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Full name, email, and password are required.",
        )
    user = AuthUser(
        id=f"user-{abs(hash(data.email)) % 100000}",
        email=data.email,
        fullName=data.fullName,
        isDemo=False,
    )
    return AuthResponse(user=user, token=f"token-{user.id}")

@router.post("/logout")
async def logout():
    return {"message": "Logged out successfully"}

