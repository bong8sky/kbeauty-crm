# social/management/commands/score_comments.py
from django.core.management.base import BaseCommand
from social.trust_scorer import run_scoring

class Command(BaseCommand):
    help = '롬앤 수집 댓글 신뢰도 스코어링'

    def add_arguments(self, parser):
        parser.add_argument(
            '--use-api',
            action='store_true',
            help='YouTube 채널 API 호출 (할당량 소모, 더 정확)',
        )

    def handle(self, *args, **options):
        run_scoring(
            use_youtube_api=options['use_api'],
        )
        self.stdout.write(self.style.SUCCESS('완료'))