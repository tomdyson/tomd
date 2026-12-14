"""A record of the Sibford Sessions.

Each session is a page with its write-up, videos (held at Mux, through
wagtail-mux) and photos. A session page is for people who have its link
unless "Show on the sessions list" is ticked.
"""

from django.db import models
from django.utils import timezone
from modelcluster.fields import ParentalKey
from wagtail import blocks
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from wagtail.api import APIField
from wagtail.embeds.blocks import EmbedBlock
from wagtail.fields import RichTextField, StreamField
from wagtail.images.blocks import ImageChooserBlock
from wagtail.models import Orderable, Page
from wagtail.search import index
from wagtail_mux.blocks import MuxVideoChooserBlock
from wagtail_mux.models import get_video_model_string

from blog.models import RichTextBlock

TICKETS_URL = "https://tickets.tomd.org"


class SessionIndexPage(Page):
    """The list of sessions. Only those marked to be shown appear on it."""

    intro = RichTextField(blank=True, features=["bold", "italic", "link"])

    content_panels = Page.content_panels + [FieldPanel("intro")]

    api_fields = [APIField("intro", writable=True)]

    max_count = 1
    parent_page_types = ["home.HomePage"]
    subpage_types = ["sibford_sessions.SessionPage"]

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        sessions = (
            SessionPage.objects.child_of(self)
            .live()
            .filter(listed=True)
            .select_related("lead_image")
        )
        today = timezone.localdate()
        context["upcoming_sessions"] = sessions.filter(date__gte=today).order_by("date")
        context["past_sessions"] = sessions.filter(date__lt=today).order_by("-date")
        return context


class SessionPage(Page):
    date = models.DateField("Date of the session")
    performers = models.CharField(
        max_length=255,
        blank=True,
        help_text="Who played, if the title doesn't say. "
        "For example the players in a named group.",
    )
    summary = models.TextField(
        blank=True,
        help_text="A sentence or two, shown on the sessions list.",
    )
    lead_image = models.ForeignKey(
        "wagtailimages.Image",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    body = StreamField(
        [
            ("heading", blocks.CharBlock(classname="full title", icon="title")),
            (
                "paragraph",
                RichTextBlock(icon="pilcrow", features=["bold", "italic", "link"]),
            ),
            ("image", ImageChooserBlock(icon="image")),
            ("video", MuxVideoChooserBlock()),
            ("embed", EmbedBlock(icon="media")),
        ],
        blank=True,
        help_text="The write-up. Videos of the pieces go in the Videos section below.",
    )
    programme = RichTextField(
        blank=True,
        features=["bold", "italic", "link", "ol", "ul"],
        help_text="What was played, if the videos don't cover it.",
    )
    listed = models.BooleanField(
        default=False,
        verbose_name="Show on the sessions list",
        help_text="Leave unticked to keep this page for people who have its link: "
        "it stays off the list, and search engines are asked not to index it.",
    )
    crm_event_slug = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Ticket event",
        help_text="The event's slug at tickets.tomd.org, for example spring-concert. "
        "A booking link shows until the day of the session.",
    )

    content_panels = Page.content_panels + [
        FieldPanel("date"),
        FieldPanel("performers"),
        FieldPanel("summary"),
        FieldPanel("lead_image"),
        FieldPanel("body"),
        InlinePanel("videos", label="Video", heading="Videos"),
        InlinePanel("photos", label="Photo", heading="Photos"),
        FieldPanel("programme"),
        InlinePanel("links", label="Link", heading="Links"),
    ]
    promote_panels = [
        MultiFieldPanel(
            [FieldPanel("listed"), FieldPanel("crm_event_slug")],
            heading="Who can find this session",
        )
    ] + Page.promote_panels

    # Read and written through the API (/api/v3-preview/pages/), for token
    # holders only. A row the request leaves out of videos, photos or links
    # is deleted, and a row's own fields are replaced as a whole.
    api_fields = [
        APIField(name, writable=True)
        for name in [
            "date",
            "performers",
            "summary",
            "lead_image",
            "body",
            "programme",
            "listed",
            "crm_event_slug",
            "videos",
            "photos",
            "links",
        ]
    ]

    search_fields = Page.search_fields + [
        index.SearchField("performers"),
        index.SearchField("summary"),
        index.SearchField("programme"),
        index.SearchField("body"),
        index.SearchField("spoken_words"),
        index.FilterField("date"),
        index.FilterField("listed"),
    ]

    parent_page_types = ["sibford_sessions.SessionIndexPage"]
    subpage_types = []

    class Meta:
        verbose_name = "session"

    @property
    def is_upcoming(self):
        return self.date >= timezone.localdate()

    @property
    def booking_url(self):
        if self.crm_event_slug and self.is_upcoming:
            return f"{TICKETS_URL}/{self.crm_event_slug}/"
        return ""

    def visible_videos(self):
        """The videos to show: marked visible, and ready to play."""
        rows = self.videos.select_related("video")
        return [row for row in rows if row.visible and row.video.is_playable]

    def spoken_words(self):
        """What is said in the session's videos, for search.

        Indexed when the page is saved, so captions that arrive afterwards
        are picked up at the next save or ``update_index``.
        """
        return "\n".join(
            row.video.transcript
            for row in self.visible_videos()
            if row.video.transcript
        )

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        videos = self.visible_videos()
        context["videos"] = videos
        context["photos"] = self.photos.select_related("image")
        context["has_video"] = bool(videos) or any(
            block.block_type == "video" for block in self.body
        )
        return context


class SessionVideo(Orderable):
    page = ParentalKey(SessionPage, on_delete=models.CASCADE, related_name="videos")
    video = models.ForeignKey(
        get_video_model_string(), on_delete=models.CASCADE, related_name="+"
    )
    title = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Piece",
        help_text="Leave blank to use the video's own title.",
    )
    composer = models.CharField(
        max_length=255, blank=True, verbose_name="By", help_text="Composer or writer."
    )
    note = models.TextField(blank=True)
    start_time = models.FloatField(
        null=True,
        blank=True,
        verbose_name="Start at",
        help_text="Seconds into the video to start playing from, "
        "to skip tuning or a long introduction.",
    )
    visible = models.BooleanField(
        default=True,
        verbose_name="Show",
        help_text="Untick to keep a video off the page, "
        "while waiting for the performer's say-so for instance.",
    )

    panels = [
        FieldPanel("video"),
        FieldPanel("title"),
        FieldPanel("composer"),
        FieldPanel("note"),
        FieldPanel("start_time"),
        FieldPanel("visible"),
    ]

    # Send "visible" every time: like the admin's tick box, leaving it out
    # of a row means unticked.
    api_fields = [
        APIField(name, writable=True)
        for name in ["video", "title", "composer", "note", "start_time", "visible"]
    ]

    @property
    def display_title(self):
        return self.title or self.video.title


class SessionPhoto(Orderable):
    page = ParentalKey(SessionPage, on_delete=models.CASCADE, related_name="photos")
    image = models.ForeignKey(
        "wagtailimages.Image", on_delete=models.CASCADE, related_name="+"
    )
    caption = models.CharField(max_length=255, blank=True)
    credit = models.CharField(
        max_length=255, blank=True, help_text="Who took it, if not Tom."
    )

    panels = [FieldPanel("image"), FieldPanel("caption"), FieldPanel("credit")]

    api_fields = [
        APIField(name, writable=True) for name in ["image", "caption", "credit"]
    ]


class SessionLink(Orderable):
    page = ParentalKey(SessionPage, on_delete=models.CASCADE, related_name="links")
    label = models.CharField(max_length=255)
    url = models.URLField("URL")

    panels = [FieldPanel("label"), FieldPanel("url")]

    api_fields = [APIField(name, writable=True) for name in ["label", "url"]]
