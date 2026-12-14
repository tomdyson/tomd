"""The API answers token holders only: see tomd/api_guard.py."""

from datetime import date

from django.contrib.auth import get_user_model
from django.urls import URLPattern, URLResolver, get_resolver
from wagtail.models import APIToken

from sibford_sessions.models import SessionIndexPage, SessionPage

from .tests import SiteTestCase

API = "/api/v3-preview/"
METHODS = ["get", "post", "put", "patch", "delete"]


def api_paths():
    """A path for every route under the API, with sample values for its parts."""
    paths = []

    def walk(patterns, prefix):
        for pattern in patterns:
            route = str(pattern.pattern)
            if isinstance(pattern, URLResolver):
                walk(pattern.url_patterns, prefix + route)
            elif isinstance(pattern, URLPattern):
                path = prefix + route
                for converter in ("<int:", "<str:", "<path:", "<slug:", "<uuid:"):
                    while converter in path:
                        start = path.index(converter)
                        end = path.index(">", start)
                        sample = "1" if converter == "<int:" else "x"
                        if converter == "<uuid:":
                            sample = "00000000-0000-0000-0000-000000000000"
                        path = path[:start] + sample + path[end + 1 :]
                paths.append("/" + path.lstrip("^").replace("\\", ""))

    for pattern in get_resolver().url_patterns:
        if str(pattern.pattern).startswith("api/"):
            walk([pattern], "")
    return paths


class APIGuardTests(SiteTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        User = get_user_model()
        cls.user = User.objects.create_superuser("api", "api@example.com", "pw")
        _, cls.token = APIToken.create_token(user=cls.user, name="test")
        index = SessionIndexPage(title="Sessions", slug="sessions")
        cls.home.add_child(instance=index)
        # Live, but kept for people who have its link
        cls.unlisted = SessionPage(
            title="An unlisted evening", date=date(2026, 3, 1), listed=False
        )
        index.add_child(instance=cls.unlisted)

    def bearer(self, token):
        return {"Authorization": f"Bearer {token}"}

    def assert_refused(self, response, label=""):
        self.assertEqual(response.status_code, 401, label)
        self.assertEqual(response["Content-Type"], "application/problem+json", label)
        self.assertEqual(response["WWW-Authenticate"], "Bearer", label)
        body = response.json()
        self.assertEqual(set(body), {"type", "title", "status", "detail"}, label)

    def test_there_are_routes_to_check(self):
        paths = api_paths()
        for expected in [
            f"{API}pages/",
            f"{API}images/",
            f"{API}documents/",
            f"{API}redirects/",
            f"{API}whoami/",
            f"{API}mux-videos/",
            f"{API}docs/",
            f"{API}openapi.json",
        ]:
            self.assertIn(expected, paths)

    def test_every_route_refuses_a_request_without_a_token(self):
        for path in api_paths() + [f"{API}nothing-here/", "/api/", "/api/v2/pages/"]:
            for method in METHODS:
                response = getattr(self.client, method)(path)
                self.assert_refused(response, f"{method} {path}")

    def test_every_route_refuses_a_wrong_revoked_or_inactive_token(self):
        _, revoked = APIToken.create_token(user=self.user, name="revoked")
        APIToken.objects.get(name="revoked").revoke()
        inactive_user = get_user_model().objects.create_user(
            "gone", "gone@example.com", "pw", is_active=False
        )
        _, inactive = APIToken.create_token(user=inactive_user, name="inactive")
        headers = [
            {"Authorization": "Bearer wagtail_not_a_real_token"},
            {"Authorization": f"Basic {self.token}"},
            {"Authorization": "Bearer"},
            self.bearer(revoked),
            self.bearer(inactive),
        ]
        for path in api_paths():
            for header in headers:
                self.assert_refused(self.client.get(path, headers=header), path)

    def test_an_admin_session_is_not_a_token(self):
        self.client.force_login(self.user)
        for path in api_paths():
            self.assert_refused(self.client.get(path), path)

    def test_docs_and_schema_are_not_public(self):
        self.assert_refused(self.client.get(f"{API}docs/"))
        self.assert_refused(self.client.get(f"{API}openapi.json"))

    def test_unlisted_sessions_are_not_listed_without_a_token(self):
        response = self.client.get(f"{API}pages/")
        self.assert_refused(response)
        self.assertNotIn("unlisted", response.content.decode().lower())

    def test_a_token_holder_gets_through(self):
        headers = self.bearer(self.token)
        response = self.client.get(f"{API}whoami/", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["username"], "api")
        response = self.client.get(f"{API}openapi.json", headers=headers)
        self.assertEqual(response.status_code, 200)
        response = self.client.get(
            f"{API}pages/", {"type": "sibford_sessions.SessionPage"}, headers=headers
        )
        titles = [item["title"] for item in response.json()["items"]]
        self.assertEqual(titles, ["An unlisted evening"])

    def test_the_rest_of_the_site_is_untouched(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get(self.unlisted.url).status_code, 200)
