from django.db import migrations

TABLE = "accounts_profile"
STRAY_COLUMN = "email_verified"


def drop_stray_column(apps, schema_editor):
    """Self-heal databases created by an older version of this project.

    An earlier version added a NOT NULL ``email_verified`` column to accounts_profile. This project does not use it,
    so on such a database every new account failed while its profile was being created (the INSERT cannot fill a
    NOT NULL column it does not know about). The column is dropped only if it exists, so this is a no-op on a
    clean database and safe to run more than once.
    """
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        existing = {c.name for c in connection.introspection.get_table_description(cursor, TABLE)}
    if STRAY_COLUMN in existing:
        quote = schema_editor.quote_name
        schema_editor.execute(f"ALTER TABLE {quote(TABLE)} DROP COLUMN {quote(STRAY_COLUMN)}")


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_gemini_only"),
    ]

    operations = [
        migrations.RunPython(drop_stray_column, migrations.RunPython.noop),
    ]
