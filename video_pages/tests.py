from wagtail_mux.models import get_video_model

from tomd.tests import SiteTestCase

from .models import VideoPage


class VideoPageTest(SiteTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.video = get_video_model().objects.create(
            title="A song",
            status="ready",
            asset_id="asset-1",
            public_playback_id="playback-1",
        )
        cls.page = VideoPage(
            title="A song", slug="a-song", video=cls.video, intro="<p>Hello.</p>"
        )
        cls.home.add_child(instance=cls.page)

    def test_plays_the_video_and_is_not_indexed(self):
        html = self.client.get("/a-song/").content.decode()
        self.assertIn("playback-1", html)
        self.assertIn("Hello.", html)
        self.assertIn('<meta name="robots" content="noindex" />', html)

    def test_not_listed_on_the_homepage(self):
        html = self.client.get("/").content.decode()
        self.assertNotIn("/a-song/", html)

    def test_page_without_a_ready_video_still_renders(self):
        self.page.video = get_video_model().objects.create(title="Uploading")
        self.page.save()
        response = self.client.get("/a-song/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("<mux-player", response.content.decode())

    def test_top_menu_can_be_turned_off(self):
        self.assertIn("<header", self.client.get("/a-song/").content.decode())
        self.page.show_site_header = False
        self.page.save()
        self.assertNotIn("<header", self.client.get("/a-song/").content.decode())

    def test_blank_intro_is_left_out(self):
        self.page.intro = '<p data-block-key="x"></p>'
        self.page.save()
        self.assertNotIn('class="copy', self.client.get("/a-song/").content.decode())
