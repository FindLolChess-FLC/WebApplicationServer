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


def find_meta(entry, metas):
    """Only the same title with the same representative board receives level boards."""
    want = board_key(entry['board'])
    for meta in metas:
        if name_key(meta.title) == name_key(entry['title']) and board_key(board_data(meta)) == want:
            return meta
    return None
