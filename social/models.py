from django.conf import settings
from django.db import models


class ExternalComment(models.Model):
    user          = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='external_comments',
    )
    platform      = models.CharField(max_length=20)
    brand_name    = models.CharField(max_length=50)
    video_id      = models.CharField(max_length=20)
    comment_id    = models.CharField(max_length=100)
    comment_text  = models.TextField()
    author_name   = models.CharField(max_length=100)
    like_count    = models.IntegerField(default=0)
    published_at  = models.DateTimeField(null=True, blank=True)
    trust_score   = models.IntegerField(default=0)
    is_trusted    = models.BooleanField(default=False)
    created_at    = models.DateTimeField(auto_now_add=True)
    trust_account       = models.IntegerField(default=0)
    trust_time_pattern  = models.IntegerField(default=0)
    trust_language      = models.IntegerField(default=0)
    sentiment            = models.CharField(max_length=20, null=True, blank=True)
    sentiment_confidence = models.FloatField(default=0.0)
    keywords = models.JSONField(default=list, blank=True)

    class Meta:
        unique_together = [['user', 'comment_id']]

    def __str__(self):
        return f"[{self.brand_name}] {self.comment_text[:30]}"


class KeywordConfig(models.Model):
    user       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='keyword_configs',
    )
    brand_name = models.CharField(max_length=50, default='롬앤')
    keyword    = models.CharField(max_length=100)
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.brand_name}] {self.keyword}"
