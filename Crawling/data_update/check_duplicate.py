from django.db import transaction

from Crawling.crawl.meta_storage import TEAM_CODE_COMMENT, is_summon, name_key
from Crawling.utils import same_deck_at_other_level
from Meta.models import Comment, LolMeta, MetaReaction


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
        }
    return profiles


def _keep_order(profile):
    """Reactions first, then decks with a source description and more collected boards."""
    meta = profile['meta']
    guides = [guide for guide in meta.guides.all() if guide.source != 'ai']
    return (-meta.like_count,
            not any(guide.level == 0 and guide.content for guide in guides),
            -len({guide.level for guide in guides if guide.champions}),
            -meta.default_level, meta.pk)


def find_duplicate_lolmeta():
    """Pairs of (kept deck, duplicate): same roster, or the same deck at another level."""
    kept, duplicates = [], []
    for profile in sorted(deck_profiles().values(), key=_keep_order):
        if not profile['챔프']:
            continue
        match = next((old for old in kept if old['챔프'] == profile['챔프']
                      or same_deck_at_other_level(old, profile)), None)
        if match is None:
            kept.append(profile)
        else:
            duplicates.append((match['meta'], profile['meta']))
    return duplicates


@transaction.atomic
def merge_duplicate(keep, duplicate):
    """Move user comments and reactions to the kept deck, then delete the duplicate."""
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
