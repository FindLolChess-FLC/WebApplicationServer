"""Write each meta's team planner code as one superadmin comment."""
import json
import re
from collections import Counter

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from Crawling.crawl.meta_storage import name_key
from Meta.models import Comment, LolMeta

SLOTS_PATH = settings.BASE_DIR / 'Crawling/data/team_slots.json'
PREFIX = '팀 코드:'


def load_slots(path=SLOTS_PATH):
    """Champion name -> 3-hex team planner number, with the code's version and set suffix."""
    data = json.loads(path.read_text(encoding='utf-8'))
    slots = {name_key(name): number for name, number in data['slots'].items()}
    if (not re.fullmatch(r'[0-9a-f]{2}', data['version']) or not data['suffix'].startswith('TFTSet')
            or any(not re.fullmatch(r'[0-9a-f]{3}', number) for number in slots.values())
            or len(set(slots.values())) != len(slots)):
        raise ValueError(f'팀 코드 번호 파일이 올바르지 않습니다: {path}')
    return slots, data['version'], data['suffix']


def is_summon(champion):
    """Summons (봉고, 지옥의 우상 ...) have no traits; the server keeps their price at 1."""
    return champion.price == 0 or not champion.synergy.all()


def team_code(placements, slots, version, suffix):
    """Return (code, unknown names): one number per placed shop champion in board order.

    The code is None when any champion has no confirmed number.
    """
    names = [placed.champion.name
             for placed in sorted(placements, key=lambda placed: placed.location)
             if not is_summon(placed.champion)]
    numbers = [slots.get(name_key(name)) for name in names]
    unknown = [name for name, number in zip(names, numbers) if number is None]
    if not numbers or unknown or len(numbers) > 10:
        return None, unknown
    return version + ''.join(numbers + ['000'] * (10 - len(numbers))) + suffix, unknown


class Command(BaseCommand):
    help = '덱 배치로 게임 팀 플래너 코드를 만들어 슈퍼관리자 댓글로 남깁니다.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        try:
            slots, version, suffix = load_slots()
        except (OSError, KeyError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        writer = get_user_model().objects.filter(is_superuser=True).order_by('pk').first()
        if writer is None:
            raise CommandError('댓글을 작성할 슈퍼관리자 계정이 없습니다.')

        made, skipped, changed = 0, [], 0
        unknown_names = Counter()
        with transaction.atomic():
            for meta in LolMeta.objects.order_by('pk').prefetch_related(
                    'lolmetachampion_set__champion__synergy'):
                code, unknown = team_code(meta.lolmetachampion_set.all(), slots, version, suffix)
                unknown_names.update(set(unknown))
                existing = list(Comment.objects.filter(lol_meta=meta, writer=writer,
                                                       content__startswith=PREFIX).order_by('pk'))
                if code is None:
                    skipped.append(meta.title)
                    continue
                made += 1
                content = f'{PREFIX} {code}'
                if [comment.content for comment in existing] == [content]:
                    continue
                changed += 1
                if options['dry_run']:
                    continue
                # Keep exactly one team code comment per meta.
                Comment.objects.filter(pk__in=[comment.pk for comment in existing[1:]]).delete()
                if existing:
                    existing[0].content = content
                    existing[0].save(update_fields=['content'])
                else:
                    Comment.objects.create(writer=writer, lol_meta=meta, content=content)

        action = '변경 예정' if options['dry_run'] else '변경'
        self.stdout.write(self.style.SUCCESS(
            f'팀 코드 {made}개 / {action} {changed}개 / 번호 없는 챔피언으로 건너뜀 {len(skipped)}개'))
        if skipped:
            self.stdout.write('건너뜀: ' + ', '.join(skipped))
        if unknown_names:
            self.stdout.write('번호 없는 챔피언(덱 수): ' + ', '.join(
                f'{name}({count})' for name, count in unknown_names.most_common()))
