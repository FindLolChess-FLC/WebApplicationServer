from django.core.management.base import BaseCommand

from Crawling.data_update.check_duplicate import (close_title_gaps, find_duplicate_lolmeta,
                                                  merge_duplicate)


class Command(BaseCommand):
    help = '같은 덱의 레벨·한 명 차이 변형을 하나만 남깁니다.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true',
                            help='DB를 바꾸지 않고 지울 덱만 표시')

    def handle(self, *args, **options):
        duplicates = find_duplicate_lolmeta()
        for keep, duplicate in duplicates:
            self.stdout.write(f'{duplicate.title}({duplicate.default_level}레벨, ID {duplicate.pk}) → '
                              f'{keep.title}({keep.default_level}레벨, ID {keep.pk})')
            if not options['dry_run']:
                merge_duplicate(keep, duplicate)
        if not options['dry_run']:
            for old, new in close_title_gaps():
                self.stdout.write(f'제목 번호 정리: {old} → {new}')
        action = '삭제 예정' if options['dry_run'] else '삭제'
        self.stdout.write(self.style.SUCCESS(f'중복 메타 {action}: {len(duplicates)}개'))
