from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/kyc", tags=["KYC Verification"])

# База данных в памяти (для демонстрации и развертывания)
kyc_database = {}

class KYCSubmissionResponse(BaseModel):
    user_id: int
    request_id: str
    status: str
    submitted_at: str


@router.post("/submit", response_model=KYCSubmissionResponse)
async def submit_kyc(
    user_id: int = Form(...),
    full_name: str = Form(...),
    document_type: str = Form(...),  # passport, id_card, driver_license
    document_number: str = Form(...),
    document_image: UploadFile = File(...),
):
    request_id = str(uuid.uuid4())
    # Чтение файла (в продакшн сохраняется в S3 / Google Drive / защищенное хранилище)
    contents = await document_image.read()

    kyc_database[user_id] = {
        "request_id": request_id,
        "full_name": full_name,
        "document_type": document_type,
        "document_number": document_number,
        "status": "pending_verification",  # pending_verification, verified, rejected
        "submitted_at": datetime.utcnow().isoformat(),
        # храните метаданные файла отдельно или сохраняйте в объектное хранилище
    }

    # Для демонстрации мы не сохраняем содержимое файла в память/на диск

    return {
        "user_id": user_id,
        "request_id": request_id,
        "status": "pending_verification",
        "submitted_at": kyc_database[user_id]["submitted_at"],
    }


@router.get("/status/{user_id}")
def get_kyc_status(user_id: int):
    if user_id not in kyc_database:
        raise HTTPException(status_code=404, detail="KYC данные не найдены для данного пользователя.")
    return {
        "user_id": user_id,
        "status": kyc_database[user_id]["status"],
        "request_id": kyc_database[user_id]["request_id"],
    }


@router.post("/admin/verify/{user_id}")
def admin_verify_kyc(user_id: int, approve: bool = Form(...)):
    """Админ подтверждает или отклоняет KYC. В проде защитите этот эндпоинт (только для администраторов)."""
    if user_id not in kyc_database:
        raise HTTPException(status_code=404, detail="Пользователь не найден.")
    kyc_database[user_id]["status"] = "verified" if approve else "rejected"
    return {"user_id": user_id, "status": kyc_database[user_id]["status"]}
