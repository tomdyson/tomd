"""Writing session pages through the API, with a token."""

import json

from django.contrib.auth import get_user_model
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import APIToken
from wagtail_mux.models import get_video_model

from tomd.tests import SiteTestCase

from .models import SessionIndexPage, SessionPage

API = "/api/v3-preview/"


class SessionAPITests(SiteTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = get_user_model().objects.create_superuser(
            "api", "api@example.com", "pw"
        )
        _, cls.token = APIToken.create_token(user=cls.user, name="test")
        cls.index = SessionIndexPage(title="Sibford Sessions", slug="sessions")
        cls.home.add_child(instance=cls.index)
        Video = get_video_model()
        cls.video = Video.objects.create(
            title="First half",
            status="ready",
            asset_id="asset-1",
            signed_playback_id="signed-1",
            playback_policy="signed",
            duration=1800,
            aspect_ratio="16:9",
        )
        cls.second_video = Video.objects.create(
            title="Second half", status="ready", asset_id="asset-2"
        )
        cls.image = Image.objects.create(title="Photo", file=get_test_image_file())

    def request(self, method, path, data=None):
        return getattr(self.client, method)(
            API + path,
            json.dumps(data) if data is not None else None,
            content_type="application/json",
            headers={"Authorization": f"Bearer {self.token}"},
        )

    def create_session(self):
        response = self.request(
            "post",
            "pages/",
            {
                "meta": {
                    "type": "sibford_sessions.SessionPage",
                    "parent_id": self.index.pk,
                },
                "title": "A winter evening",
                "date": "2026-01-24",
                "performers": "A string trio",
                "summary": "Three players and a wood stove.",
                "body": [
                    {"type": "heading", "value": "How it went"},
                    {"type": "paragraph", "value": "<p>A full room.</p>"},
                    {"type": "video", "value": self.second_video.pk},
                ],
                "videos": [
                    {
                        "video_id": self.video.pk,
                        "title": "Trio in G",
                        "composer": "Haydn",
                        "start_time": 15,
                        "visible": True,
                    }
                ],
                "photos": [{"image_id": self.image.pk, "caption": "The interval"}],
                "links": [{"label": "Programme", "url": "https://example.com/p"}],
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        return SessionPage.objects.get(pk=response.json()["id"])

    def test_create_makes_an_unlisted_draft_with_its_rows(self):
        page = self.create_session()
        self.assertFalse(page.live)
        self.assertFalse(page.listed)
        self.assertEqual(page.get_parent().specific, self.index)
        self.assertEqual(page.performers, "A string trio")
        self.assertEqual(
            [block.block_type for block in page.body], ["heading", "paragraph", "video"]
        )
        self.assertEqual(page.body[2].value, self.second_video)
        [row] = page.videos.all()
        self.assertEqual(
            (row.video, row.title, row.composer, row.start_time, row.visible),
            (self.video, "Trio in G", "Haydn", 15, True),
        )
        [photo] = page.photos.all()
        self.assertEqual((photo.image, photo.caption), (self.image, "The interval"))
        [link] = page.links.all()
        self.assertEqual(link.url, "https://example.com/p")

    def test_create_reads_back_with_videos_described(self):
        page = self.create_session()
        response = self.request("get", f"pages/{page.pk}/?version=draft")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        video = data["videos"][0]["video"]
        self.assertEqual(video["title"], "First half")
        self.assertEqual(video["playback_policy"], "signed")
        # A signed video's means of playing stay off the API
        self.assertIsNone(video["playback_id"])
        self.assertIsNone(video["poster_url"])
        self.assertNotIn("signed-1", response.content.decode())
        self.assertEqual(data["body"][2]["value"]["title"], "Second half")

    def test_update_changes_the_write_up_and_the_rows(self):
        page = self.create_session()
        row = page.videos.get()
        photo = page.photos.get()
        response = self.request(
            "patch",
            f"pages/{page.pk}/",
            {
                "summary": "Three players, a wood stove and an encore.",
                "body": [{"type": "paragraph", "value": "<p>Rewritten.</p>"}],
                "videos": [
                    # Matched by id: edited in place
                    {
                        "id": row.pk,
                        "video_id": self.video.pk,
                        "title": "Trio in G major",
                        "composer": "Haydn",
                        "start_time": 15,
                        "visible": False,
                    },
                    # No id: a new row
                    {
                        "video_id": self.second_video.pk,
                        "title": "Encore",
                        "visible": True,
                    },
                ],
                "photos": [
                    {"id": photo.pk, "image_id": self.image.pk, "caption": "Interval"}
                ],
                # Left out: the links stay as they are
            },
        )
        self.assertEqual(response.status_code, 200, response.content)
        page = SessionPage.objects.get(pk=page.pk)
        self.assertEqual(page.summary, "Three players, a wood stove and an encore.")
        self.assertEqual([b.block_type for b in page.body], ["paragraph"])
        rows = list(page.videos.all())
        self.assertEqual([r.title for r in rows], ["Trio in G major", "Encore"])
        self.assertEqual(rows[0].pk, row.pk)
        self.assertEqual([r.visible for r in rows], [False, True])
        self.assertEqual(page.photos.get().caption, "Interval")
        self.assertEqual(page.links.count(), 1)
        self.assertFalse(page.live)

    def test_a_row_left_out_of_an_update_is_deleted(self):
        page = self.create_session()
        response = self.request(
            "patch",
            f"pages/{page.pk}/",
            {
                "videos": [
                    {
                        "video_id": self.second_video.pk,
                        "title": "Only this",
                        "visible": True,
                    }
                ]
            },
        )
        self.assertEqual(response.status_code, 200, response.content)
        page = SessionPage.objects.get(pk=page.pk)
        self.assertEqual([r.title for r in page.videos.all()], ["Only this"])

    def test_the_admin_form_still_validates(self):
        response = self.request(
            "post",
            "pages/",
            {
                "meta": {
                    "type": "sibford_sessions.SessionPage",
                    "parent_id": self.index.pk,
                },
                "title": "No date",
                "videos": [{"video_id": 99999, "visible": True}],
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertFalse(SessionPage.objects.filter(title="No date").exists())

    def test_without_a_token_nothing_is_created_or_changed(self):
        page = self.create_session()
        anonymous = [
            self.client.post(
                API + "pages/",
                json.dumps(
                    {
                        "meta": {
                            "type": "sibford_sessions.SessionPage",
                            "parent_id": self.index.pk,
                        },
                        "title": "Sneaky",
                        "date": "2026-01-01",
                    }
                ),
                content_type="application/json",
            ),
            self.client.patch(
                API + f"pages/{page.pk}/",
                json.dumps({"title": "Changed"}),
                content_type="application/json",
            ),
            self.client.delete(API + f"pages/{page.pk}/"),
            self.client.post(API + f"pages/{page.pk}/actions/publish/"),
            self.client.get(API + f"pages/{page.pk}/"),
            self.client.get(API + "mux-videos/"),
            self.client.delete(API + f"mux-videos/{self.video.pk}/"),
        ]
        self.assertEqual([r.status_code for r in anonymous], [401] * len(anonymous))
        page = SessionPage.objects.get(pk=page.pk)
        self.assertEqual(page.title, "A winter evening")
        self.assertFalse(page.live)
        self.assertFalse(SessionPage.objects.filter(title="Sneaky").exists())
        self.assertTrue(get_video_model().objects.filter(pk=self.video.pk).exists())

    def test_index_intro_is_writable(self):
        response = self.request(
            "patch",
            f"pages/{self.index.pk}/",
            {"intro": "<p>Concerts at home.</p>", "meta": {"action": "publish"}},
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.index.refresh_from_db()
        # Through the admin form, so Draftail adds its block keys, as it does there
        self.assertIn(">Concerts at home.</p>", self.index.intro)

    def test_a_row_is_replaced_whole(self):
        """Documented in CLAUDE.md: send every field of a row, "visible" above all.

        As with the admin's tick box, a row without "visible" is hidden, and
        any other field left out is emptied.
        """
        page = self.create_session()
        row = page.videos.get()
        response = self.request(
            "patch",
            f"pages/{page.pk}/",
            {"videos": [{"id": row.pk, "video_id": self.video.pk, "title": "Trio"}]},
        )
        self.assertEqual(response.status_code, 200, response.content)
        row = SessionPage.objects.get(pk=page.pk).videos.get()
        self.assertEqual(row.title, "Trio")
        self.assertEqual(row.composer, "")
        self.assertFalse(row.visible)
