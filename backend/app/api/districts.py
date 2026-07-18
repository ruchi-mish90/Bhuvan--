import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.repositories.district_repository import DistrictRepository
from app.schemas.district import DistrictOut

router = APIRouter(prefix="/districts", tags=["Districts"])


@router.get("", response_model=list[DistrictOut])
async def list_districts(
    state: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    repo = DistrictRepository(db)
    if search:
        rows = await repo.search(search)
    elif state:
        rows = await repo.list_by_state(state)
    else:
        rows = await repo.list(limit=1000)
    return [DistrictOut.model_validate(r) for r in rows]


@router.get("/{district_id}", response_model=DistrictOut)
async def get_district(district_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    repo = DistrictRepository(db)
    district = await repo.get(district_id)
    if not district:
        raise HTTPException(status_code=404, detail="District not found")
    return DistrictOut.model_validate(district)
