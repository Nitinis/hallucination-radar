from fastapi import Depends, Request

from ..auth import get_current_user
from ..models import User


def rate_limited(name: str):
    """Authenticate, then apply the per-process limiter `name` to the user."""
    def dep(request: Request, user: User = Depends(get_current_user)) -> User:
        request.app.state.limiters[name].check(user.id)
        return user
    return dep
