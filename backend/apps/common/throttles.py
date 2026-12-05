"""Endpoint throttle classes matching DRF DEFAULT_THROTTLE_RATES."""

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class LoginIPThrottle(AnonRateThrottle):
    scope = "login"


class AttemptStartThrottle(UserRateThrottle):
    scope = "attempt_start"


class DraftSaveThrottle(UserRateThrottle):
    scope = "draft_save"


class DownloadThrottle(UserRateThrottle):
    scope = "download"
