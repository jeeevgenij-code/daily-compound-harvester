from fastapi import APIRouter

router = APIRouter(prefix="/api/kyc", tags=["kyc"])

@router.get("/status")
def kyc_status():
    return {
        "status": "ready",
        "kyc_required": False,
        "message": "KYC module is available."
    }
