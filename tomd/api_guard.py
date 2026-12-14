"""Nothing under /api/ answers a request without a valid API token.

Wagtail's API v3 lets anyone read live pages, images, documents and
redirects, and publishes its docs and OpenAPI schema. On this site that
would list session pages kept for people who have the link, so this
middleware refuses every request under ``API_PREFIX`` that lacks a valid
token: the docs, the schema, routes added by packages later, and addresses
that match nothing. It runs before any view, and an admin session cookie is
not a token.

With a valid token, the API's own checks still apply: each route's auth and
the token user's permissions.
"""

from wagtail.api.v3.errors import problem_response
from wagtail.models import APIToken

API_PREFIX = "/api/"


def has_valid_token(request):
    """True if the request carries a token that is current and whose user is
    active, as ``wagtail.api.v3.auth.BearerTokenAuth`` would accept."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not APIToken.validate_token_format(token):
        return False
    api_token = (
        APIToken.objects.select_related("user")
        .filter(
            key_hash__in=APIToken.candidate_key_hashes(token),
            revoked_at__isnull=True,
        )
        .first()
    )
    return bool(api_token and api_token.user.is_active)


class APITokenRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith(API_PREFIX) and not has_valid_token(request):
            response = problem_response(status=401, detail="An API token is required.")
            response["WWW-Authenticate"] = "Bearer"
            return response
        return self.get_response(request)
