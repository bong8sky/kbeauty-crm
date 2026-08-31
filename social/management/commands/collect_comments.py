# social/management/commands/collect_comments.py
from django.core.management.base import BaseCommand
from social.youtube_collector import run_collection

class Command(BaseCommand):
    help = '롬앤 유튜브 댓글 수집'

    def add_arguments(self, parser):
        parser.add_argument(
            '--max-videos',
            type=int,
            default=5,
            help='키워드당 최대 영상 수 (기본: 5)',
        )
        parser.add_argument(
            '--max-pages',
            type=int,
            default=3,
            help='영상당 최대 댓글 페이지 수 (기본: 3)',
        )

    def handle(self, *args, **options):
        run_collection(
            max_videos = options['max_videos'],
            max_pages  = options['max_pages'],
        )
        self.stdout.write(self.style.SUCCESS('완료'))