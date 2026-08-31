from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('customers', '0006_reviewsentiment_cascade'),
    ]

    operations = [
        migrations.AddField(
            model_name='customersegment',
            name='interest_category',
            field=models.CharField(
                blank=True,
                choices=[('moisture', '수분/보습'), ('whitening', '미백/톤업'), ('trouble', '트러블/진정')],
                max_length=20,
                null=True,
            ),
        ),
    ]
