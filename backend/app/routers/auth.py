from fastapi import APIRouter, Depends

from app.core.security import CurrentUser, get_current_user
from app.schemas.auth import MeOut

router = APIRouter(tags=["auth"])


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser = Depends(get_current_user)) -> MeOut:
    """Protected check: proves login works end to end. Grows into the users table in step 2."""
    return MeOut(id=user.id, email=user.email)
