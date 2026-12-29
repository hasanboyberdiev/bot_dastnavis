from pathlib import Path

from django.conf import settings
from django.db import models


class HandwritingFont(models.Model):
    name = models.CharField(max_length=80)
    filename = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "Ҳуруфи дастнавис"
        verbose_name_plural = "Ҳуруфҳои дастнавис"

    def __str__(self) -> str:
        return self.name

    @property
    def file_path(self) -> Path | None:
        p = settings.FONTS_DIR / self.filename
        return p if p.is_file() else None


class MandatoryChannel(models.Model):
    chat_id = models.CharField(max_length=120, unique=True)
    title = models.CharField(max_length=80)
    invite_link = models.URLField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "Канали обунаи ҳатмӣ"
        verbose_name_plural = "Каналҳои обунаи ҳатмӣ"

    def __str__(self) -> str:
        return f"{self.title} ({self.chat_id})"


class BotUser(models.Model):
    user_id = models.BigIntegerField(primary_key=True)
    full_name = models.CharField(max_length=180, default="User")
    username = models.CharField(max_length=120, null=True, blank=True)
    font = models.ForeignKey(
        HandwritingFont,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="users",
    )
    paper_style = models.CharField(max_length=20, default="lined")
    ink_color = models.CharField(max_length=20, default="blue")
    font_size = models.CharField(max_length=20, default="medium")
    output_format = models.CharField(max_length=20, default="image")
    docs_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Корбар"
        verbose_name_plural = "Корбарон"

    def __str__(self) -> str:
        return f"{self.full_name} ({self.user_id})"
