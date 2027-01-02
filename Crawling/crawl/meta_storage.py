"""Persist representative meta boards shared by crawler commands."""
import json
import re
from collections import Counter

from django.db import transaction

from Crawling.utils import reroll_lv
from Meta.models import LolMeta, LolMetaChampion, MetaGuide


def name_key(name):
    return ''.join(name.split())


def unique_meta_title(title, used):
    """`used` holds name_key values, so titles that differ only in spacing also get a number."""
    if name_key(title) not in used:
        return title
    for number in range(2, 1000):
        suffix = f' {number}'
        candidate = title[:50 - len(suffix)] + suffix
        if name_key(candidate) not in used:
            return candidate
    raise ValueError(f'중복 덱 제목을 구별할 수 없습니다: {title}')


def save_records(records, champions, items):
    with transaction.atomic():
        for record in records:
            meta, _ = LolMeta.objects.get_or_create(title=record['title'])
            LolMetaChampion.objects.filter(meta=meta).delete()
            placements = []
            for slot in record['champions']:
                champion = champions[name_key(slot['name'])]
                placed = LolMetaChampion.objects.create(
                    meta=meta, champion=champion,
                    star=slot['star'], location=slot['location'])
                placed.item.set([items[name_key(name)] for name in slot['items']])
                placements.append(placed)
            unit_count = sum(not is_summon(placed.champion) for placed in placements)
            meta.default_level = record.get('default_level', min(10, max(1, unit_count)))
            meta.reroll_lv = recommend_reroll_lv(placements, meta.default_level, meta.title)
            meta.save(update_fields=['reroll_lv', 'default_level'])


def recommend_reroll_lv(placements, default_level, title=''):
    """Level to roll down at for this board.

    A 3-star shop unit means a reroll deck: roll at the level where its cost is most
    likely (1→5, 2→6, 3→7, 4+→8), using the most expensive 3-star. Without one the deck
    levels up: roll at its final level up to 8. Decks ending at 9-10 roll one level
    below, unless a champion named in the title costs 5+ and carries 2+ damage items;
    that carry is found at 9. Never above the deck's representative level.
    """
    from Crawling.crawl.authored_guides import DEFENSIVE_ITEMS

    shop = [placed for placed in placements if not is_summon(placed.champion)]
    three_star = [placed.champion.price for placed in shop if placed.star >= 3]
    if three_star:
        level = reroll_lv(max(three_star))
    elif default_level <= 8:
        level = default_level
    else:
        title_key = name_key(title)
        high_value = any(
            placed.champion.price >= 5 and name_key(placed.champion.name) in title_key
            and sum(name_key(item.name) not in DEFENSIVE_ITEMS
                    for item in placed.item.all()) >= 2
            for placed in shop)
        level = 9 if high_value else default_level - 1
    return max(1, min(level, default_level))


def apply_reroll_levels(*, dry_run=False):
    """Recompute every meta's reroll level after default levels are final."""
    changed = []
    with transaction.atomic():
        for meta in LolMeta.objects.order_by('pk').prefetch_related(
                'lolmetachampion_set__champion__synergy', 'lolmetachampion_set__item'):
            level = recommend_reroll_lv(meta.lolmetachampion_set.all(), meta.default_level,
                                        meta.title)
            if level == meta.reroll_lv:
                continue
            changed.append((meta.title, meta.reroll_lv, level))
            if not dry_run:
                meta.reroll_lv = level
                meta.save(update_fields=['reroll_lv'])
    return changed


def reroll_level_summary(changed, *, dry_run=False):
    action = '변경 예정' if dry_run else '변경'
    return [f'리롤 레벨 {action} {len(changed)}개',
            *(f'  {title}: {old} → {new}' for title, old, new in changed)]


def resolve_variant_names(sources, champion_keys):
    """Sites call both Akali '아칼리'; pick the DB variant '아칼리(K/DA)' by the slot's traits."""
    variants = {}
    for key in champion_keys:
        if match := re.fullmatch(r'(.+)\((.+)\)', key):
            variants.setdefault(match[1], {})[name_key(match[2])] = key
    resolved = 0
    for _, records in sources:
        for record in records:
            for slots in (record['champions'],
                          *(guide['champions'] for guide in record.get('guides', []))):
                for slot in slots:
                    key = name_key(slot['name'])
                    if key in champion_keys or key not in variants:
                        continue
                    matches = {variants[key][trait] for trait in map(name_key, slot.get('traits', []))
                               if trait in variants[key]}
                    if len(matches) == 1:
                        slot['name'] = matches.pop()
                        resolved += 1
    return resolved


TEAM_CODE_COMMENT = '팀 코드:'


def load_team_slots(path=None):
    """Champion name -> 3-hex team planner number, with the code's version and set suffix."""
    from django.conf import settings

    path = path or settings.BASE_DIR / 'Crawling/data/team_slots.json'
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


def build_team_code(placements, slots, version, suffix):
    """Return (code, unknown names): one number per placed shop champion in board order.

    The code is None when any champion has no confirmed number. Repeated names are clones
    on the board (라칸's 분신) and take no planner slot of their own.
    """
    names = list(dict.fromkeys(
        placed.champion.name for placed in sorted(placements, key=lambda placed: placed.location)
        if not is_summon(placed.champion)))
    numbers = [slots.get(name_key(name)) for name in names]
    unknown = [name for name, number in zip(names, numbers) if number is None]
    if not numbers or unknown or len(numbers) > 10:
        return None, unknown
    return version + ''.join(numbers + ['000'] * (10 - len(numbers))) + suffix, unknown


def apply_team_codes(*, dry_run=False):
    """Store every meta's team code and keep one '팀 코드:' comment by the first superuser.

    Metas with an unknown champion number get an empty code and keep no code comment.
    """
    from django.contrib.auth import get_user_model
    from Meta.models import Comment

    slots, version, suffix = load_team_slots()
    writer = get_user_model().objects.filter(is_superuser=True).order_by('pk').first()
    result = {'made': 0, 'changed': 0, 'skipped': [], 'unknown': Counter(),
              'comments': writer is not None}
    with transaction.atomic():
        for meta in LolMeta.objects.order_by('pk').prefetch_related(
                'lolmetachampion_set__champion__synergy'):
            code, unknown = build_team_code(meta.lolmetachampion_set.all(), slots, version, suffix)
            result['unknown'].update(set(unknown))
            if code:
                result['made'] += 1
            else:
                result['skipped'].append(meta.title)
            content = f'{TEAM_CODE_COMMENT} {code}' if code else None
            existing = (list(Comment.objects.filter(lol_meta=meta, writer=writer,
                                                    content__startswith=TEAM_CODE_COMMENT)
                             .order_by('pk')) if writer else [])
            wanted = [content] if content and writer else []
            if meta.team_code == (code or '') and [c.content for c in existing] == wanted:
                continue
            result['changed'] += 1
            if dry_run:
                continue
            if meta.team_code != (code or ''):
                meta.team_code = code or ''
                meta.save(update_fields=['team_code'])
            if writer:
                keep = existing[:1] if content else []
                Comment.objects.filter(pk__in=[c.pk for c in existing if c not in keep]).delete()
                if keep:
                    if keep[0].content != content:
                        keep[0].content = content
                        keep[0].save(update_fields=['content'])
                elif content:
                    Comment.objects.create(writer=writer, lol_meta=meta, content=content)
    return result


def team_code_summary(result, *, dry_run=False):
    action = '변경 예정' if dry_run else '변경'
    lines = [f'팀 코드 {result["made"]}개 / {action} {result["changed"]}개 / '
             f'번호 없는 챔피언으로 건너뜀 {len(result["skipped"])}개']
    if not result['comments']:
        lines.append('슈퍼관리자 계정이 없어 팀 코드 댓글은 남기지 않았습니다.')
    if result['skipped']:
        lines.append('건너뜀: ' + ', '.join(result['skipped']))
    if result['unknown']:
        lines.append('번호 없는 챔피언(덱 수): ' + ', '.join(
            f'{name}({count})' for name, count in result['unknown'].most_common()))
    return lines


def promote_one_star_board(slots, prices):
    """OP.GG level tabs omit star marks, so an all 1-star board is read as 2-star."""
    units = [slot for slot in slots if prices.get(name_key(slot['name']), 1) > 0]
    if not units or any(slot['star'] != 1 for slot in units):
        return False
    for slot in units:
        slot['star'] = 2
    return True


def promote_opgg_boards(records, prices):
    """Correct collected OP.GG boards whose stars were not observed on the page."""
    boards = (board for record in records for board in (record, *record.get('guides', [])))
    return sum(promote_one_star_board(board['champions'], prices) for board in boards
               if not board.get('stars_observed'))


def promote_stored_opgg_guides(prices, synced=()):
    """Correct OP.GG level boards saved earlier without star marks; skip this run's boards."""
    fresh = [meta_id for meta_id, source in synced if source == 'opgg']
    promoted = 0
    for guide in MetaGuide.objects.filter(source='opgg', level__gt=0).exclude(
            champions=[]).exclude(meta_id__in=fresh):
        if promote_one_star_board(guide.champions, prices):
            guide.save(update_fields=['champions'])
            promoted += 1
    return promoted
