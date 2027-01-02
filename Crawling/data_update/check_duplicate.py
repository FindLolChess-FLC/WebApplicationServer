import re

from django.db import transaction

from Crawling.crawl.authored_guides import board_data
from Crawling.crawl.meta_storage import (TEAM_CODE_COMMENT, is_summon, name_key,
                                         unique_meta_title)
from Crawling.utils import same_deck
from Meta.models import Comment, LolMeta, MetaGuide, MetaReaction


def deck_profiles():
    """Roster, level, title and item holders of every stored deck, for duplicate checks."""
    profiles = {}
    for meta in LolMeta.objects.order_by('pk').prefetch_related(
            'guides', 'lolmetachampion_set__champion__synergy', 'lolmetachampion_set__item'):
        placed = [slot for slot in meta.lolmetachampion_set.all() if not is_summon(slot.champion)]
        profiles[meta.pk] = {
            'meta': meta, 'title': meta.title, 'level': meta.default_level,
            '챔프': sorted(name_key(slot.champion.name) for slot in placed),
            'carries': {name_key(slot.champion.name) for slot in placed
                        if len(slot.item.all()) >= 2},
            'three_star': {name_key(slot.champion.name) for slot in placed if slot.star >= 3},
        }
    return profiles


def _keep_order(profile, matches):
    """Reactions, then most duplicates, a source description and more collected boards."""
    meta = profile['meta']
    guides = [guide for guide in meta.guides.all() if guide.source != 'ai']
    return (-meta.like_count, -matches,
            not any(guide.level == 0 and guide.content for guide in guides),
            -len({guide.level for guide in guides if guide.champions}),
            -meta.default_level, meta.pk)


def _is_duplicate(left, right):
    return left['챔프'] == right['챔프'] or same_deck(left, right)


def find_duplicate_lolmeta():
    """Pairs of (kept deck, duplicate). The deck that matches the most others stays."""
    decks = [profile for profile in deck_profiles().values() if profile['챔프']]
    matches = {deck['meta'].pk: sum(_is_duplicate(deck, other) for other in decks)
               for deck in decks}
    kept, duplicates = [], []
    for deck in sorted(decks, key=lambda deck: _keep_order(deck, matches[deck['meta'].pk])):
        match = next((old for old in kept if _is_duplicate(old, deck)), None)
        if match is None:
            kept.append(deck)
        else:
            duplicates.append((match['meta'], deck['meta']))
    return duplicates


def _fill_guides(keep, duplicate):
    """Give the kept deck the description and level boards that only the duplicate has."""
    guides = MetaGuide.objects.filter(meta=keep)
    if not guides.filter(level=0).exclude(content='').exists():
        guides.filter(level=0).delete()
        MetaGuide.objects.filter(meta=duplicate, level=0).exclude(content='').update(meta=keep)
    filled = {keep.default_level, *guides.filter(level__gt=0).values_list('level', flat=True)}
    MetaGuide.objects.filter(meta=duplicate, level__gt=0).exclude(
        level__in=filled).exclude(champions=[]).update(meta=keep)
    level = duplicate.default_level
    if level not in filled and not guides.filter(level=level).exists():
        MetaGuide.objects.create(meta=keep, source='ai', level=level, champions=board_data(duplicate),
                                 source_id=f'authored-level:{keep.title}')


@transaction.atomic
def merge_duplicate(keep, duplicate):
    """Move boards, user comments and reactions to the kept deck, then delete the duplicate."""
    _fill_guides(keep, duplicate)
    Comment.objects.filter(lol_meta=duplicate).exclude(
        content__startswith=TEAM_CODE_COMMENT).update(lol_meta=keep)
    reacted = MetaReaction.objects.filter(lol_meta=keep).values_list('user_id', flat=True)
    MetaReaction.objects.filter(lol_meta=duplicate).exclude(
        user_id__in=list(reacted)).update(lol_meta=keep)
    reactions = MetaReaction.objects.filter(lol_meta=keep)
    LolMeta.objects.filter(pk=keep.pk).update(
        like_count=max(keep.like_count, reactions.filter(is_like=True).count()),
        dislike_count=max(keep.dislike_count, reactions.filter(is_like=False).count()))
    duplicate.delete()


def close_title_gaps():
    """'멜 2' becomes '멜' once no other deck uses that title. Returns (old, new) titles."""
    metas = list(LolMeta.objects.order_by('pk'))
    used = {name_key(meta.title) for meta in metas}
    renamed = []
    for meta in metas:
        # 'Rush 9' and similar endings describe a level, not a duplicate number.
        match = re.fullmatch(r'(.+?) ([2-9]|[1-9]\d)', meta.title)
        if not match or re.search(r'(?:rush|fast|lv|level)$', match[1], re.I):
            continue
        title = unique_meta_title(match[1], used - {name_key(meta.title)})
        if title != meta.title:
            renamed.append((meta.title, title))
            used = used - {name_key(meta.title)} | {name_key(title)}
            LolMeta.objects.filter(pk=meta.pk).update(title=title)
    return renamed
