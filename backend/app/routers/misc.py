from fastapi import APIRouter, Depends

from .. import store
from ..guard import quarantine as quarantine_store
from ..guard.identity import load_policies
from ..models import QuarantineEntry, SettingsModel, Stats
from .auth import require_operator

router = APIRouter(prefix="/api", tags=["misc"])


@router.get("/policies")
def policies() -> dict:
    return load_policies()


@router.get("/quarantine", response_model=list[QuarantineEntry])
def quarantine() -> list[QuarantineEntry]:
    return quarantine_store.entries()


@router.get("/stats", response_model=Stats)
def stats() -> Stats:
    return store.stats()


@router.get("/settings", response_model=SettingsModel)  # open: the UI must never show a wrong guard state
def get_settings() -> SettingsModel:
    return SettingsModel(guard_enabled=store.guard_enabled())


@router.put("/settings", response_model=SettingsModel, dependencies=[Depends(require_operator)])
def put_settings(body: SettingsModel) -> SettingsModel:
    store.set_guard_enabled(body.guard_enabled)
    return SettingsModel(guard_enabled=store.guard_enabled())
