import cloudinary.api
from decouple import config
import unicodedata

# 수집 명령의 기본 시즌. 시즌이 바뀌면 이 값만 변경한다.
CURRENT_SEASON = 19
# 출처가 표시하는 최대 성급. 시즌 19 지옥의 우상 같은 소환 유닛은 4성으로 표시된다.
MAX_STAR = 4


# 데이터 리롤 레벨 찾기
def reroll_lv(level):
    if level == 1:
        return 5
    elif level == 2:
        return 6
    elif level == 3:
        return 7
    else:
        return 8
    
# 아이템 번역
def item_translation(data):
    if data == 'BFSword':
        return 'B.F.대검'
    elif data == 'RecurveBow':
        return '곡궁'
    elif data == 'ChainVest':
        return '쇠사슬 조끼'
    elif data == 'NegatronCloak':
        return '음전자 망토'
    elif data == 'NeedlesslyLargeRod':
        return '쓸데없이 큰 지팡이'
    elif data == 'Tearofthegoddess':
        return '여신의 눈물'
    elif data == 'GiantsBelt':
        return '거인의 허리띠'
    elif data == 'SparringGloves':
        return '연습용 장갑'
    elif data == 'Spatula':
        return '뒤집개'
    elif data == 'FryingPan':
        return '프라이팬'

# 자카드 유사도 
def _champion_key(name):
    return ''.join(unicodedata.normalize('NFKC', name).split()).casefold()


def jacaard_similarity(data, data2):
    set_data = {_champion_key(name) for name in data}
    set_data2 = {_champion_key(name) for name in data2}
    union = set_data | set_data2
    return len(set_data & set_data2) / len(union) if union else 0.0


def similar_meta_champions(data, data2, prices, threshold=0.85):
    """Match near-identical rosters while preserving meaningful unit changes."""
    left = {_champion_key(name) for name in data}
    right = {_champion_key(name) for name in data2}
    if not left or not right:
        return False
    if left == right:
        return True

    removed, added = left - right, right - left
    normalized_prices = {_champion_key(name): cost for name, cost in prices.items()}
    # Adding or replacing a 4+ cost unit can change the deck's main carry.
    if any(normalized_prices.get(name, 3) >= 4 for name in removed | added):
        return False

    return jacaard_similarity(left, right) >= threshold


def same_deck_at_other_level(deck, other):
    """True when one deck is the other with units added for a higher level.

    The units named in either title must carry items in both decks; otherwise the same
    roster is played around a different champion and stays a separate deck.
    """
    if deck['level'] == other['level']:
        return False
    low, high = sorted((deck, other), key=lambda value: value['level'])
    left = {_champion_key(name) for name in low['챔프']}
    right = {_champion_key(name) for name in high['챔프']}
    if not left or not left <= right:
        return False
    titles = _champion_key(deck['title']), _champion_key(other['title'])
    named = {name for name in left if any(name in title for title in titles)}
    return all(named <= {_champion_key(name) for name in value['carries']}
               for value in (deck, other))


# cloudnary 이미지 url 가져오기
def get_img_src(folder_name):
    cloudinary.config(
    cloud_name = config('CLOUDNARY_NAME'),
    api_key = config('CLOUDNARY_KEY'),
    api_secret = config('CLOUDNARY_SECRET'),
    
    )  
    response = cloudinary.api.resources(
        type="upload",  
        prefix=f'tft/{folder_name}', 
        max_results=400 
    )
    
    image_urls = {}

    for resource in response["resources"]:
        image_urls[resource['display_name']] = resource["secure_url"]

    return image_urls

def remove_duplicates_data(data1: dict, data2: dict, threshold=0.85, prices=None):
    """Preserve the first deck when its champion roster is equivalent.

    Inputs are not mutated. Each value must have a ``챔프`` list; callers may
    exclude summoned units before comparison. Decks that also have ``level``, ``title``
    and ``carries`` are matched across levels too.
    """
    if not 0 < threshold <= 1:
        raise ValueError('유사도 기준은 0보다 크고 1 이하여야 합니다.')
    merged = dict(data1)
    for key, value in data2.items():
        if key in merged:
            raise ValueError(f'중복 메타 덱 키: {key}')
        if any(similar_meta_champions(value['챔프'], old['챔프'], prices or {}, threshold)
               or ('level' in value and 'level' in old and same_deck_at_other_level(value, old))
               for old in merged.values()):
            continue
        merged[key] = value
    return merged
