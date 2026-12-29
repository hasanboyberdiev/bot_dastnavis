from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("api/bootstrap/", views.api_bootstrap, name="api_bootstrap"),
    path("api/generate/", views.api_generate, name="api_generate"),
    path("api/download/<str:filename>/", views.api_download, name="api_download"),
    path("api/admin/stats/", views.api_admin_stats, name="api_admin_stats"),
    path("api/admin/fonts/add/", views.api_admin_add_font, name="api_admin_add_font"),
    path("api/admin/fonts/<int:font_id>/delete/", views.api_admin_del_font, name="api_admin_del_font"),
    path("api/admin/channels/", views.api_admin_channels, name="api_admin_channels"),
    path("api/admin/channels/add/", views.api_admin_add_channel, name="api_admin_add_channel"),
    path("api/admin/channels/<int:channel_id>/delete/", views.api_admin_del_channel, name="api_admin_del_channel"),
]
