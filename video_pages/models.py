"""A page holding one video (at Mux, through wagtail-mux), for people who
have its link."""

from django.db import models
from django.utils.html import strip_tags
from wagtail.admin.panels import FieldPanel
from wagtail.api import APIField
from wagtail.fields import RichTextField
from wagtail.models import Page
from wagtail_mux.models import get_video_model_string


class VideoPage(Page):
    """A single video on a page of its own.

    It is listed nowhere, and search engines are asked not to index it.
    """

    video = models.ForeignKey(
        get_video_model_string(),
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    intro = RichTextField(
        blank=True,
        features=["bold", "italic", "link"],
        help_text="Optional text shown under the title.",
    )
    show_site_header = models.BooleanField(
        default=True,
        verbose_name="Show the top menu",
        help_text="Untick for a page with just the title and the video.",
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("video"),
        FieldPanel("show_site_header"),
    ]

    api_fields = [
        APIField(name, writable=True) for name in ["video", "intro", "show_site_header"]
    ]

    parent_page_types = ["home.HomePage"]
    subpage_types = []

    class Meta:
        verbose_name = "video page"

    @property
    def has_intro(self):
        """Whether the intro has any text: a blank one can be saved as <p></p>."""
        return bool(strip_tags(self.intro).strip())
