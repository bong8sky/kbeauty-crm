# social/management/commands/analyze_sentiment.py
from django.core.management.base import BaseCommand
from social.sentiment_analyzer import (
    run_sentiment_analysis,
    check_sentiment_distribution,
)

class Command(BaseCommand):
    help = '롬앤 신뢰 댓글 감성 분석 (로컬 KR-FinBert-SC 모델)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            help='최대 처리 건수 (예: --limit 100)',
        )
        parser.add_argument(
            '--check',
            action='store_true',
            help='현재 감성 분포만 확인',
        )

    def handle(self, *args, **options):
        if options['check']:
            check_sentiment_distribution()
            return

        run_sentiment_analysis(
            limit=options['limit'],
        )
        self.stdout.write(self.style.SUCCESS('완료'))