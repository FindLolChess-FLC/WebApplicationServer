"""Apply authored level boards only to decks whose title and board still match."""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from Crawling.crawl.level_boards import SOURCE, find_meta, read_entries
from Meta.models import Champion, LolMeta, MetaGuide


class Command(BaseCommand):
    help = '제목과 대표 배치가 같은 덱에 직접 작성한 레벨별 보드를 채웁니다. 다른 출처 보드가 있는 레벨은 건너뜁니다.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?',
                            default=str(settings.BASE_DIR / 'Crawling/data/meta_level_boards.json'))
        parser.add_argument('--dry-run', action='store_true', help='DB에 저장하지 않고 확인')

    def handle(self, *args, **options):
        entries = read_entries(options['path'])
        champions = set(Champion.objects.values_list('name', flat=True))
        created = updated = skipped = 0
        unmatched = []
        with transaction.atomic():
            metas = list(LolMeta.objects.select_for_update().order_by('pk').prefetch_related(
                'lolmetachampion_set__champion', 'lolmetachampion_set__item'))
            for entry in entries:
                meta = find_meta(entry, metas)
                if meta is None:
                    unmatched.append(entry['title'])
                    continue
                guides = {(guide.source, guide.level): guide
                          for guide in MetaGuide.objects.select_for_update().filter(meta=meta)}
                taken = {level for (source, level), guide in guides.items()
                         if source != SOURCE and guide.champions}
                for level, board in entry['levels'].items():
                    level = int(level)
                    missing = {slot['name'] for slot in board} - champions
                    if level == meta.default_level or level in taken or missing:
                        skipped += 1
                        if missing:
                            self.stderr.write(f'{entry["title"]} {level}레벨: 없는 챔피언 {sorted(missing)}')
                        continue
                    guide = guides.get((SOURCE, level))
                    if guide is not None and guide.champions == board:
                        continue
                    if options['dry_run']:
                        pass
                    elif guide is None:
                        MetaGuide.objects.create(meta=meta, source=SOURCE, level=level,
                                                 source_id=f'authored-level:{entry["title"]}',
                                                 champions=board)
                    else:
                        guide.champions = board
                        guide.save(update_fields=['champions'])
                    if guide is None:
                        created += 1
                    else:
                        updated += 1
            if options['dry_run']:
                transaction.set_rollback(True)
        action = '적용 예정' if options['dry_run'] else '적용'
        self.stdout.write(self.style.SUCCESS(
            f'{action}: 생성 {created}개 / 갱신 {updated}개 / 건너뜀 {skipped}개 / 일치 덱 없음 {len(unmatched)}개'))
        for title in unmatched:
            self.stdout.write(f'  일치 덱 없음: {title}')
