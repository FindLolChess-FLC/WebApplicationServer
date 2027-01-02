"""Portable authored level boards (MetaGuide source='ai', level > 0)."""
import json
from pathlib import Path

from Crawling.crawl.authored_guides import board_data, board_key, name_key

FORMAT = 'flc-level-boards-v1'
SOURCE = 'ai'


def export_entries(metas):
    entries = []
    for meta in metas:
        # jsonb does not keep key order; fix it so exports diff cleanly.
        levels = {str(guide.level): [{'name': slot['name'], 'star': slot['star'],
                                      'location': slot['location'], 'items': slot['items']}
                                     for slot in guide.champions]
                  for guide in meta.guides.all()
                  if guide.source == SOURCE and guide.level > 0 and guide.champions}
        if levels:
            entries.append({'title': meta.title, 'default_level': meta.default_level,
                            'board': board_data(meta), 'levels': dict(sorted(levels.items(), key=lambda x: int(x[0])))})
    return entries


def validate_board(board, level):
    if not isinstance(board, list) or not board:
        raise ValueError(f'{level}레벨 보드가 비었습니다.')
    for slot in board:
        if set(slot) != {'name', 'star', 'location', 'items'}:
            raise ValueError(f'{level}레벨 슬롯 형식이 다릅니다: {slot}')
        if not 1 <= slot['location'] <= 28 or not 1 <= slot['star'] <= 4:
            raise ValueError(f'{level}레벨 위치·성급이 범위를 벗어났습니다: {slot}')
    if len({slot['location'] for slot in board}) != len(board):
        raise ValueError(f'{level}레벨 위치가 겹칩니다.')


def read_entries(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('format') != FORMAT:
        raise ValueError(f'지원하지 않는 형식입니다: {data.get("format")}')
    for entry in data['entries']:
        for level, board in entry['levels'].items():
            if not 1 <= int(level) <= 10:
                raise ValueError(f'{entry["title"]}: 레벨 {level}은 범위를 벗어났습니다.')
            validate_board(board, level)
    return data['entries']


def match_metas(entries, metas):
    """Pair every entry with one deck: the same representative board, else the same roster.

    Crawled titles are numbered per database ('비에고 2', '비에고 3') and a later crawl can
    move or re-star units, so the title only decides between equal candidates.
    """
    def roster(board):
        return frozenset(name_key(slot['name']) for slot in board)

    boards = {meta.pk: board_data(meta) for meta in metas}
    left, matched = list(metas), {}

    def assign(same):
        for index, entry in enumerate(entries):
            if index in matched:
                continue
            found = [meta for meta in left if same(entry, meta)]
            titled = [meta for meta in found if name_key(meta.title) == name_key(entry['title'])]
            if titled or len(found) == 1:
                matched[index] = (titled or found)[0]
                left.remove(matched[index])

    assign(lambda entry, meta: board_key(entry['board']) == board_key(boards[meta.pk]))
    assign(lambda entry, meta: entry['default_level'] == meta.default_level
           and roster(entry['board']) == roster(boards[meta.pk]))
    return [(entry, matched.get(index)) for index, entry in enumerate(entries)]
