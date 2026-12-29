from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="HandwritingFont",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80)),
                ("filename", models.CharField(max_length=255, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Ҳуруфи дастнавис",
                "verbose_name_plural": "Ҳуруфҳои дастнавис",
                "ordering": ["-id"],
            },
        ),
        migrations.CreateModel(
            name="MandatoryChannel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("chat_id", models.CharField(max_length=120, unique=True)),
                ("title", models.CharField(max_length=80)),
                ("invite_link", models.URLField(max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Канали обунаи ҳатмӣ",
                "verbose_name_plural": "Каналҳои обунаи ҳатмӣ",
                "ordering": ["id"],
            },
        ),
        migrations.CreateModel(
            name="BotUser",
            fields=[
                ("user_id", models.BigIntegerField(primary_key=True, serialize=False)),
                ("full_name", models.CharField(default="User", max_length=180)),
                ("username", models.CharField(blank=True, max_length=120, null=True)),
                ("paper_style", models.CharField(default="lined", max_length=20)),
                ("ink_color", models.CharField(default="blue", max_length=20)),
                ("font_size", models.CharField(default="medium", max_length=20)),
                ("output_format", models.CharField(default="image", max_length=20)),
                ("docs_count", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "font",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="users",
                        to="dastnavis.handwritingfont",
                    ),
                ),
            ],
            options={
                "verbose_name": "Корбар",
                "verbose_name_plural": "Корбарон",
                "ordering": ["-updated_at"],
            },
        ),
    ]
