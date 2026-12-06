"""Rebuild every meta's team planner code without crawling (meta_crawl also does this)."""
from django.core.management.base import BaseCommand, CommandError

from Crawling.crawl.meta_storage import apply_team_codes, team_code_summary


class Command(BaseCommand):
    help = '덱 배치로 게임 팀 플래너 코드를 만들어 메타에 저장하고 슈퍼관리자 댓글로 남깁니다.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        try:
            result = apply_team_codes(dry_run=options['dry_run'])
        except (OSError, KeyError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        for line in team_code_summary(result, dry_run=options['dry_run']):
            self.stdout.write(line)
