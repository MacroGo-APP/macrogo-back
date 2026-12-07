from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_alter_hydradayuser_unique_together_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='dietdayuser',
            name='goals',
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='hydradayuser',
            name='goal',
            field=models.IntegerField(blank=True, null=True),
        ),
    ]
