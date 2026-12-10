"""Authenticated API group: every route beneath requires a signed-in caller.

The gateway installs the caller's credential per request (``utils.mistral.caller_credentials``);
``require_caller`` turns "no caller" into a 401 instead of falling back to the app's own identity.
"""

from fastapi import HTTPException, params
from utils.mistral import CallerCredentials, caller_credentials


def require_caller() -> CallerCredentials:
    credentials = caller_credentials()
    if credentials is None:
        raise HTTPException(status_code=401, detail="Sign in required: no caller credential on this request.")
    return credentials


dependencies: tuple[params.Depends, ...] = (params.Depends(require_caller),)
