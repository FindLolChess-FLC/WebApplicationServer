"""Collect Tencent's official TFT comps (lol.qq.com/tft) with Korean names.

The site publishes its comp list as a static JSON file. Its unit, item and trait IDs are the
game's own, so names come from the Korean reference data instead of a translation.
"""
import json
import re
from collections import Counter

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from Crawling.crawl.lolchess_crawling import fetch_lolchess_json
from Crawling.utils import CURRENT_SEASON, MAX_STAR


LINEUP_URL = ('https://game.gtimg.cn/images/lol/act/tftzlkauto/json/lineupJson/'
              's{season}/6/lineup_detail_total.json')
PAGE_URL = 'https://lol.qq.com/tft/#/index'
EARLY_BOARDS = (('y21_early_heros', 'needLevel_early'), ('y21_metaphase_heros', 'needLevel_middle'))
MIN_LEVEL = 5
TWO_SLOT_UNITS = {'내셔 남작'}
AUGMENT_ONLY = '强化专属'  # marks comps built around the first recommended augment


def _id_key(value, season):
    """'DA_Ahri19', 'DA_19_Ahri' and 'TFT19_Ahri' name the same unit."""
    value = re.sub(rf'^(DA|TFT{season})_', '', value or '')
    return value.replace(str(season), '').replace('_', '').lower()


def _index(entries, season):
    index = {}
    for entry in entries:
        for key in {_id_key(entry.get('ingameKey'), season), _id_key(entry['key'], season)} - {''}:
            if index.setdefault(key, entry) is not entry:
                raise ValueError(f'같은 ID로 읽히는 이름이 둘입니다: {index[key]["name"]}, {entry["name"]}')
    return index


def build_slots(units, champions, items, season):
    slots = []
    for unit in units:
        champion = champions[_id_key(unit.get('hero_id') or unit.get('chess_id'), season)]
        row, column = map(int, unit['location'].split(','))
        summon = champion['cost'][0] == 0
        slots.append({
            'name': champion['name'],
            'location': (row - 1) * 7 + column,
            # Only key units carry stars. 3 is the goal for reroll costs (1-3); on 4+ cost
            # units it marks priority, so those and unmarked units are read as 2-star.
            'star': 1 if summon else 3 if unit['numStar'] >= 3 and champion['cost'][0] <= 3 else 2,
            'items': [items[_id_key(item, season)]['name']
                      for item in (unit.get('equipment_id') or '').split(',') if item],
            'traits': champion['trait_names'],
            'is_summon': summon,
            'is_carry': bool(unit.get('is_carry_hero')),
        })
    locations = [slot['location'] for slot in slots]
    if (len(set(locations)) != len(locations) or any(
            not 1 <= slot['location'] <= 28 or not 1 <= slot['star'] <= MAX_STAR
            or len(slot['items']) > 3 for slot in slots)):
        raise ValueError('배치 위치, 별 또는 아이템 정보가 올바르지 않습니다.')
    return slots


def team_size(slots):
    return sum(1 + (slot['name'] in TWO_SLOT_UNITS) for slot in slots if not slot['is_summon'])


def korean_title(slots, augment=None):
    """'재즈 제리': the carry's largest trait on the board, then the carries.

    Comps that need one augment are named after it like stored decks: '[펀치라인] 세트'.
    """
    counts = Counter()
    for slot in slots:
        counts.update({trait: slot['star'] if trait == 'K/DA' else 1 for trait in slot['traits']})
    carries = [slot for slot in slots if slot['is_carry']] or sorted(
        slots, key=lambda slot: (len(slot['items']), slot['star']), reverse=True)[:1]
    lead = f'[{augment}]' if augment else max(carries[0]['traits'], key=counts.__getitem__)
    return f'{lead} ' + '/'.join(slot['name'] for slot in carries)


def build_qq_records(lineups, champion_refs, item_refs, trait_refs, augment_refs,
                     season=CURRENT_SEASON):
    traits = {trait['key']: trait['name'] for trait in trait_refs['traits']}
    for champion in champion_refs['champions']:
        champion['trait_names'] = [traits[key] for key in champion.get('traits') or []
                                   if key in traits]
    champions = _index(champion_refs['champions'], season)
    items = _index(item_refs['items'], season)
    augments = {entry.get('ingameKey'): entry['name'] for entry in augment_refs['augments']}
    records, titles = [], Counter()
    for lineup in lineups:
        # Author notes inside this JSON string contain raw line breaks.
        detail = json.loads(lineup['detail'], strict=False)
        if detail.get('mode_season') != f's{season}':
            continue
        name = detail.get('line_name') or lineup['id']
        try:
            augment = None
            if AUGMENT_ONLY in name:
                augment = augments[detail['hexbuff']['recomm'].split(',')[0]]
            slots = build_slots(detail['hero_location'], champions, items, season)
            guides = []
            for board, level in EARLY_BOARDS:
                units = build_slots(detail.get(board) or [], champions, items, season)
                size = team_size(units)
                if size >= MIN_LEVEL and size == int(detail[level]):
                    guides.append({'level': size, 'content': '', 'champions': units})
        except KeyError as exc:
            raise ValueError(f'텐센트 덱 {name}: 한국어 이름을 찾지 못한 ID {exc}') from exc
        except ValueError as exc:
            raise ValueError(f'텐센트 덱 {name}: {exc}') from exc
        level = team_size(slots)
        title = korean_title(slots, augment)
        titles[title] += 1
        records.append({
            'id': lineup['id'],
            'title': title if titles[title] == 1 else f'{title} {titles[title]}',
            'season': season,
            'source_url': PAGE_URL,
            'champions': slots,
            'default_level': level,
            'complete': True,
            'guides': [guide for guide in guides if guide['level'] != level],
        })
    if not records:
        raise ValueError(f'텐센트 공식 사이트에서 시즌 {season} 덱을 찾지 못했습니다.')
    return records


def collect_qq_meta(season=CURRENT_SEASON, *, timeout=30):
    with requests.Session() as client:
        # The CDN in China sometimes stalls; a new connection usually answers at once.
        client.mount('https://', HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=('GET',), respect_retry_after_header=True)))
        response = client.get(LINEUP_URL.format(season=season), timeout=timeout)
        response.raise_for_status()
        lineups = response.json()['lineup_list']
    params = {'hl': 'ko', 'season': f'set{season}'}
    refs = [fetch_lolchess_json(f'data/{name}', params=params, timeout=timeout)
            for name in ('champions', 'items', 'traits', 'augments')]
    return build_qq_records(lineups, *refs, season=season)
