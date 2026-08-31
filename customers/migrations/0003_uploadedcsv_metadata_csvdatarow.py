# Generated manually for API+Vue migration

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('customers', '0002_uploadedcsv'),
    ]

    operations = [
        migrations.AddField(
            model_name='uploadedcsv',
            name='column_meta',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name='uploadedcsv',
            name='is_active',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='uploadedcsv',
            name='imported_rows',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='uploadedcsv',
            name='imported_customers',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.CreateModel(
            name='CSVDataRow',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('data', models.JSONField()),
                ('upload', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='rows', to='customers.uploadedcsv')),
            ],
            options={
                'indexes': [models.Index(fields=['upload'], name='customers_c_upload__a1b2c3_idx')],
            },
        ),
    ]
