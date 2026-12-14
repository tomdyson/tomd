from datetime import timedelta

from django.utils import timezone
from wagtail_mux.models import get_video_model

from tomd.tests import SiteTestCase

from .models import SessionIndexPage, SessionPage, SessionVideo


class SessionPagesTest(SiteTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.index = SessionIndexPage(title="Sibford Sessions", slug="sessions")
        cls.home.add_child(instance=cls.index)

        today = timezone.localdate()
        cls.past = cls.add_session("A folk evening", today - timedelta(days=400))
        cls.unlisted = cls.add_session(
            "A guitar recital", today - timedelta(days=1), listed=False
        )
        cls.upcoming = cls.add_session(
            "Next spring", today + timedelta(days=60), crm_event_slug="next-spring"
        )

        Video = get_video_model()
        cls.shown = Video.objects.create(
            title="Julia Florida",
            status="ready",
            asset_id="asset-1",
            public_playback_id="playback-shown",
            transcript="This next piece is by Barrios.",
        )
        cls.held_back = Video.objects.create(
            title="Encore",
            status="ready",
            asset_id="asset-2",
            public_playback_id="playback-held-back",
        )
        cls.not_ready = Video.objects.create(title="Still uploading")
        SessionVideo.objects.create(
            page=cls.unlisted,
            video=cls.shown,
            composer="Agustín Barrios",
            start_time=12,
        )
        SessionVideo.objects.create(
            page=cls.unlisted, video=cls.held_back, visible=False
        )
        SessionVideo.objects.create(page=cls.unlisted, video=cls.not_ready)

    @classmethod
    def add_session(cls, title, date, listed=True, **fields):
        page = SessionPage(title=title, date=date, listed=listed, **fields)
        cls.index.add_child(instance=page)
        return page

    def test_list_shows_only_sessions_marked_to_be_shown(self):
        html = self.client.get(self.index.url).content.decode()
        self.assertIn("A folk evening", html)
        self.assertIn("Next spring", html)
        self.assertNotIn("A guitar recital", html)

    def test_list_puts_coming_sessions_first_with_a_booking_link(self):
        html = self.client.get(self.index.url).content.decode()
        self.assertLess(html.index("Next spring"), html.index("A folk evening"))
        self.assertIn("https://tickets.tomd.org/next-spring/", html)

    def test_booking_link_goes_once_the_session_has_happened(self):
        self.past.crm_event_slug = "a-folk-evening"
        self.assertEqual(self.past.booking_url, "")
        self.assertTrue(self.upcoming.booking_url)

    def test_unlisted_session_can_be_opened_but_asks_not_to_be_indexed(self):
        response = self.client.get(self.unlisted.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('name="robots" content="noindex"', response.content.decode())
        listed = self.client.get(self.past.url).content.decode()
        self.assertNotIn("noindex", listed)

    def test_session_shows_visible_ready_videos_only(self):
        html = self.client.get(self.unlisted.url).content.decode()
        self.assertIn('playback-id="playback-shown"', html)
        self.assertIn("Julia Florida", html)
        self.assertIn("Agustín Barrios", html)
        self.assertIn('start-time="12.0"', html)
        self.assertIn("default-hidden-captions", html)
        self.assertIn("mux-player@", html)  # the player's script
        self.assertNotIn("playback-held-back", html)
        self.assertNotIn("Still uploading", html)

    def test_session_without_videos_loads_no_player(self):
        html = self.client.get(self.past.url).content.decode()
        self.assertNotIn("mux-player", html)

    def test_spoken_words_come_from_visible_videos(self):
        self.assertEqual(self.unlisted.spoken_words(), "This next piece is by Barrios.")
