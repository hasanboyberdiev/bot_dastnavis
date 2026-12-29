from django.contrib import admin

from .models import BotUser, HandwritingFont, MandatoryChannel


@admin.register(BotUser)
class BotUserAdmin(admin.ModelAdmin):
    list_display = ("user_id", "full_name", "username", "docs_count", "paper_style", "ink_color", "output_format", "updated_at")
    search_fields = ("user_id", "full_name", "username")
    list_filter = ("paper_style", "ink_color", "output_format")


@admin.register(HandwritingFont)
class HandwritingFontAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "filename", "created_at")
    search_fields = ("name", "filename")


@admin.register(MandatoryChannel)
class MandatoryChannelAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "chat_id", "invite_link", "created_at")
    search_fields = ("title", "chat_id")
