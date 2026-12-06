"""Export authored level boards with portable board identities."""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from Crawling.crawl.level_boards import FORMAT, export_entries
from Meta.models import LolMeta


class Command(BaseCommand):
    help = '직접 작성한 레벨별 보드를 DB ID 없이 내보냅니다.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?',
                            default=str(settings.BASE_DIR / 'Crawling/data/meta_level_boards.json'))

    def handle(self, *args, **options):
        metas = LolMeta.objects.order_by('title').prefetch_related(
            'guides', 'lolmetachampion_set__champion', 'lolmetachampion_set__item')
        entries = export_entries(metas)
        payload = {'format': FORMAT, 'created_at': timezone.now().isoformat(), 'entries': entries}
        path = Path(options['path'])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        boards = sum(len(entry['levels']) for entry in entries)
        self.stdout.write(self.style.SUCCESS(f'덱 {len(entries)}개 / 보드 {boards}개 → {path}'))
