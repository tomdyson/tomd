"""A page holding one video (at Mux, through wagtail-mux), for people who
have its link."""

from django.db import models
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

    content_panels = Page.content_panels + [FieldPanel("intro"), FieldPanel("video")]

    api_fields = [APIField("video", writable=True), APIField("intro", writable=True)]

    parent_page_types = ["home.HomePage"]
    subpage_types = []

    class Meta:
        verbose_name = "video page"
