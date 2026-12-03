"""Nomzod tokeni bilan kelgan so'rovlar uchun dependency."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.deps import SessionDep
from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import decode_candidate_token
from app.modules.candidates.models import Candidate

_bearer = HTTPBearer(auto_error=False)


async def get_current_candidate(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Candidate:
    if credentials is None:
        raise Unauthorized("auth.not_authenticated")
    candidate_id = decode_candidate_token(credentials.credentials)
    if candidate_id is None:
        raise Unauthorized("auth.invalid_token")
    candidate = await session.get(Candidate, candidate_id)
    if candidate is None:
        raise Unauthorized("auth.invalid_token")
    if not candidate.access_active:
        raise Forbidden("candidate.access_closed")
    return candidate


CurrentCandidate = Annotated[Candidate, Depends(get_current_candidate)]
