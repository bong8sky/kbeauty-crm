from django.contrib import admin

# Register your models here.
from django.contrib import admin
from social.models import KeywordConfig

@admin.register(KeywordConfig)
class KeywordConfigAdmin(admin.ModelAdmin):
    list_display  = ['brand_name', 'keyword', 'is_active', 'created_at']
    list_filter   = ['is_active']
    list_editable = ['is_active']