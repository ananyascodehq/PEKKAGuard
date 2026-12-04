from fastapi import APIRouter

from .. import mock_data
from ..config import settings
from ..models import QuarantineEntry, SettingsModel, Stats

router = APIRouter(prefix="/api", tags=["misc"])

_state = {"guard_enabled": settings.guard_enabled}  # STUB: in-memory only


@router.get("/policies")
def policies() -> dict:
    return mock_data.MOCK_POLICIES


@router.get("/quarantine", response_model=list[QuarantineEntry])
def quarantine() -> list[QuarantineEntry]:
    return mock_data.mock_quarantine()


@router.get("/stats", response_model=Stats)
def stats() -> Stats:
    return mock_data.mock_stats()


@router.get("/settings", response_model=SettingsModel)
def get_settings() -> SettingsModel:
    return SettingsModel(**_state)


@router.put("/settings", response_model=SettingsModel)
def put_settings(body: SettingsModel) -> SettingsModel:
    _state["guard_enabled"] = body.guard_enabled
    return SettingsModel(**_state)
