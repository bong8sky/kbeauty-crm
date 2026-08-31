from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone
from datetime import timedelta


class Customer(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='customers',
    )
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    joined_date = models.DateField()

    class Meta:
        unique_together = [['user', 'email']]

    def __str__(self):
        return self.name

    def check_active_status(self):
        last_purchase = self.segment.last_purchase_date
        if last_purchase is None:
            return
        six_months_ago = timezone.now().date() - timedelta(days=180)
        self.is_active = last_purchase >= six_months_ago
        self.save()


class CustomerSegment(models.Model):

    SKIN_TYPE_CHOICES = [
        ('dry', '건성'),
        ('oily', '지성'),
        ('sensitive', '민감성'),
        ('combination', '복합성'),
        ('normal', '중성'),
    ]

    RFM_CHOICES = [
        ('vip', 'VIP'),
        ('loyal', '충성'),
        ('potential', '잠재'),
        ('churn_risk', '이탈위험'),
        ('dormant', '휴면'),
    ]

    INTEREST_CHOICES = [
        ('moisture', '수분/보습'),
        ('whitening', '미백/톤업'),
        ('trouble', '트러블/진정'),
    ]

    customer = models.OneToOneField(Customer, on_delete=models.CASCADE, related_name='segment')
    skin_type = models.CharField(max_length=20, choices=SKIN_TYPE_CHOICES, null=True, blank=True)
    rfm_grade = models.CharField(max_length=20, choices=RFM_CHOICES, null=True, blank=True)
    churn_risk = models.BooleanField(default=False)
    last_purchase_date = models.DateField(null=True, blank=True)
    interest_category = models.CharField(max_length=20, choices=INTEREST_CHOICES, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.customer.name} - {self.rfm_grade}"


class PurchaseHistory(models.Model):

    CHANNEL_CHOICES = [
        ('online', '온라인'),
        ('offline', '오프라인'),
        ('app', '앱'),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='purchases')
    product_name = models.CharField(max_length=200)
    amount = models.PositiveIntegerField()
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, null=True, blank=True)
    purchased_at = models.DateField()

    def __str__(self):
        return f"{self.customer.name} - {self.product_name} ({self.purchased_at})"


class ReviewSentiment(models.Model):

    SENTIMENT_CHOICES = [
        ('positive', '긍정'),
        ('negative', '부정'),
        ('neutral', '중립'),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, null=True, blank=True, related_name='reviews')
    content = models.TextField()
    sentiment = models.CharField(max_length=20, choices=SENTIMENT_CHOICES)
    is_noise = models.BooleanField(default=False)
    source = models.CharField(max_length=100, null=True, blank=True)
    reviewed_at = models.DateField()

    def __str__(self):
        return f"{self.sentiment} - {self.content[:30]}"


class UploadedCSV(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='uploaded_csvs',
    )
    file = models.FileField(upload_to='csv_uploads/')
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    recommendation = models.TextField(blank=True)
    column_meta = models.JSONField(default=dict, blank=True)
    scenario_dashboard_cache = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=False)
    imported_rows = models.PositiveIntegerField(default=0)
    imported_customers = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.original_name} ({self.uploaded_at:%Y-%m-%d %H:%M})"


class CSVDataRow(models.Model):
    """업로드 CSV 원본 행 (유연한 컬럼 구조 보존)."""
    upload = models.ForeignKey(UploadedCSV, on_delete=models.CASCADE, related_name='rows')
    data = models.JSONField()

    class Meta:
        indexes = [models.Index(fields=['upload'])]

    def __str__(self):
        return f"Row #{self.pk} ({self.upload.original_name})"


@receiver(post_delete, sender=UploadedCSV)
def delete_csv_file_on_record_delete(sender, instance, **kwargs):
    """UploadedCSV 레코드 삭제 시 실제 파일도 디스크에서 제거."""
    if instance.file.name:
        instance.file.delete(save=False)
