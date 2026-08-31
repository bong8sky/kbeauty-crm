# social/management/commands/extract_keywords.py
from django.core.management.base import BaseCommand
from social.keyword_extractor import run_keyword_extraction

class Command(BaseCommand):
    help = '롬앤 TF-IDF 핵심 불만 키워드 추출'

    def add_arguments(self, parser):
        parser.add_argument(
            '--top-n',
            type=int,
            default=50,
            help='상위 키워드 수 (기본: 20)',
        )

    def handle(self, *args, **options):
        run_keyword_extraction(
            top_n=options['top_n'],
        )
        self.stdout.write(self.style.SUCCESS('완료'))