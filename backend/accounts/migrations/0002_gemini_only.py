from django.db import migrations, models


def openai_profiles_to_gemini(apps, schema_editor):
    """OpenAI is no longer supported. An OpenAI key cannot work with Gemini, so it is removed too."""
    Profile = apps.get_model("accounts", "Profile")
    Profile.objects.filter(provider="openai").update(provider="gemini", model_name="", api_key_enc="")


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(openai_profiles_to_gemini, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="profile",
            name="provider",
            field=models.CharField(choices=[("gemini", "Google Gemini")], default="gemini", max_length=20),
        ),
    ]
