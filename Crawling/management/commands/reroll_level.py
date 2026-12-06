"""Recompute every meta's reroll level without crawling (meta_crawl also does this)."""
from django.core.management.base import BaseCommand

from Crawling.crawl.meta_storage import apply_reroll_levels, reroll_level_summary


class Command(BaseCommand):
    help = '덱의 3성 유닛과 대표 레벨로 리롤 레벨을 다시 계산합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        changed = apply_reroll_levels(dry_run=options['dry_run'])
        for line in reroll_level_summary(changed, dry_run=options['dry_run']):
            self.stdout.write(line)
