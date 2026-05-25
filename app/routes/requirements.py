from fastapi import APIRouter, HTTPException

from app.models.requirement import (
    RequirementCreateRequest,
    RequirementCreateResponse,
    RequirementHistoryResponse,
    RequirementReadResponse,
)
from app.services.requirements_service import (
    create_requirement,
    get_requirement,
    get_requirement_history,
)

router = APIRouter(tags=["requirements"])


@router.post("/requirements", response_model=RequirementCreateResponse)
def create_requirement_endpoint(
    requirement: RequirementCreateRequest,
) -> RequirementCreateResponse:
    try:
        return create_requirement(requirement)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.get("/requirements/{requirement_id}", response_model=RequirementReadResponse)
def get_requirement_endpoint(requirement_id: str) -> RequirementReadResponse:
    try:
        return get_requirement(requirement_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/history/{requirement_id}", response_model=RequirementHistoryResponse)
def get_requirement_history_endpoint(
    requirement_id: str,
) -> RequirementHistoryResponse:
    try:
        return get_requirement_history(requirement_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
