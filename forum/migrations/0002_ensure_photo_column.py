from django.db import migrations


def ensure_photo_column(apps, schema_editor):
    table_name = "forum_post"
    column_name = "photo"

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = [row[1] for row in cursor.fetchall()]

    if column_name not in columns:
        schema_editor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} varchar(100) NULL")


class Migration(migrations.Migration):
    dependencies = [
        ("forum", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(ensure_photo_column, migrations.RunPython.noop),
    ]

