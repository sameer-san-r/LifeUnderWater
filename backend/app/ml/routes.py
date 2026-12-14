"""FastAPI routes for the isolated ML module."""

from fastapi import APIRouter, HTTPException, Query

from app.ml import service


router = APIRouter(prefix="/api/ml", tags=["machine learning"])


def database_error(exc: Exception, action: str) -> HTTPException:
    return HTTPException(status_code=503, detail=f"Could not {action}: {type(exc).__name__}.")


@router.get("/latest")
def ml_latest():
    try:
        return service.latest_prediction()
    except Exception as exc:
        raise database_error(exc, "load the latest ML prediction") from exc


@router.get("/history")
def ml_history(limit: int = Query(default=50, ge=1, le=500)):
    try:
        return service.prediction_history(limit)
    except Exception as exc:
        raise database_error(exc, "load ML prediction history") from exc


@router.get("/models")
def ml_models():
    return service.model_comparison()


@router.get("/info")
def ml_info():
    return service.model_information()


@router.post("/predict")
def ml_predict():
    try:
        return service.run_latest_prediction()
    except Exception as exc:
        raise database_error(exc, "run or save the ML prediction") from exc
