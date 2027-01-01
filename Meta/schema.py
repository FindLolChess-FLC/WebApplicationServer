"""Swagger schemas shared by the Meta and User views; keep them in step with real responses."""
from drf_yasg import openapi


STRING = openapi.Schema(type=openapi.TYPE_STRING)
INTEGER = openapi.Schema(type=openapi.TYPE_INTEGER)


def string_list(example=None):
    return openapi.Schema(type=openapi.TYPE_ARRAY, items=STRING, example=example)


def success_schema(data=None, **extra):
    """{'resultcode': 'SUCCESS', 'data': ..., **extra} as every JSON view returns it."""
    properties = {'resultcode': openapi.Schema(type=openapi.TYPE_STRING, example='SUCCESS')}
    if data is not None:
        properties['data'] = data
    properties.update(extra)
    return openapi.Schema(type=openapi.TYPE_OBJECT, properties=properties)


def success_response(description, data=None, **extra):
    return openapi.Response(description=description, schema=success_schema(data, **extra))


def message_response(description, message, resultcode='SUCCESS'):
    return openapi.Response(description=description, examples={
        'application/json': {'resultcode': resultcode, 'message': message}})


def fail_response(description, *messages, error=False):
    """FAIL responses; several messages share one status code."""
    rows = [{'resultcode': 'FAIL', 'message': message, **({'error': {}} if error else {})}
            for message in messages]
    return openapi.Response(description=description, examples={
        'application/json': rows[0] if len(rows) == 1 else rows})


auth_header = openapi.Parameter(
    'Authorization', openapi.IN_HEADER, type=openapi.TYPE_STRING, required=True,
    description="로그인 응답의 access 토큰. 'Bearer <토큰>' 형식으로 입력하세요.")

# IsAuthenticatedAndTokenVerified failures come from DRF, not the view ({'detail': ...}).
auth_responses = {
    401: openapi.Response(
        description='토큰이 없거나 유효하지 않습니다.',
        examples={'application/json': {
            'detail': '자격 인증데이터(authentication credentials)가 제공되지 않았습니다.'}}),
    403: openapi.Response(
        description='로그아웃했거나 다른 곳에서 다시 로그인해 저장된 토큰과 다릅니다.',
        examples={'application/json': {
            'detail': '이 작업을 수행할 권한(permission)이 없습니다.'}}),
}


def name_parameter(target):
    return openapi.Parameter(
        'name', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
        description=f'조회할 {target} 이름(정확히 일치). 생략하면 전체 {target}을(를) 조회합니다.')


level_parameter = openapi.Parameter(
    'level', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, minimum=1, maximum=10,
    description='선택한 레벨의 배치를 반환합니다. 생략하거나 자료가 없으면 대표 레벨 배치를 반환합니다.',
    required=False,
)

image_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'img_src': openapi.Schema(type=openapi.TYPE_STRING),
})
item_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'name': openapi.Schema(type=openapi.TYPE_STRING, example='무한의 대검'),
    'item1': openapi.Schema(type=openapi.TYPE_STRING, description='조합 재료 1. 기본·특수 아이템은 빈 문자열'),
    'item2': openapi.Schema(type=openapi.TYPE_STRING, description='조합 재료 2. 기본·특수 아이템은 빈 문자열'),
    'effect': STRING,
    'img': image_schema,
})
champion_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'name': openapi.Schema(type=openapi.TYPE_STRING, example='베인'),
    'price': openapi.Schema(type=openapi.TYPE_INTEGER, description='코스트(0~7)', example=4),
    'synergy': string_list(['락', '재주꾼']),
    'img': image_schema,
    'unlock': openapi.Schema(
        type=openapi.TYPE_STRING,
        description='해금 조건. 해금 조건이 있는 챔피언에만 포함',
        example='서로 다른 락 또는 재주꾼 유닛 별 레벨 총합 5 + 요구 사항: 7레벨'),
}, description='특성이 없는 소환 유닛은 synergy가 빠집니다.')
synergy_info_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'id': INTEGER,
    'name': openapi.Schema(type=openapi.TYPE_STRING, example='락'),
    'effect': STRING,
    'sequence': string_list(['bronze', 'silver', 'silver', 'gold']),
    'img': image_schema,
    'champion': string_list(['올라프', '카밀', '스웨인']),
})
augmenter_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'name': STRING,
    'effect': STRING,
    'tier': openapi.Schema(type=openapi.TYPE_STRING, example='실버'),
    'img': image_schema,
})
reaction_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'lol_meta': openapi.Schema(type=openapi.TYPE_INTEGER, description='메타 ID'),
    'is_like': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='true 좋아요, false 싫어요'),
})
reaction_count_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'likes': INTEGER,
    'dislikes': INTEGER,
})
comment_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'id': INTEGER,
    'lol_meta': openapi.Schema(type=openapi.TYPE_STRING, description='메타 제목'),
    'writer': openapi.Schema(type=openapi.TYPE_STRING, description='작성자 닉네임'),
    'date': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
    'content': openapi.Schema(
        type=openapi.TYPE_STRING,
        description='슈퍼관리자가 남긴 출처 표시([롤체지지 덱 설명] 등)는 빼고 반환'),
})
comment_result_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'meta': openapi.Schema(type=openapi.TYPE_STRING, description='메타 제목'),
    'writer': openapi.Schema(type=openapi.TYPE_STRING, description='작성자 닉네임'),
    'content': STRING,
    'created_at': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATETIME),
})
placement_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'champion': champion_schema,
    'star': openapi.Schema(type=openapi.TYPE_INTEGER, description='성급(소환 유닛은 4까지)'),
    'location': openapi.Schema(type=openapi.TYPE_INTEGER,
                               description='배치 칸 1~28. 1~7이 맨 앞줄, 22~28이 맨 뒷줄'),
    'item': openapi.Schema(type=openapi.TYPE_ARRAY, items=item_schema,
                           description='장착 아이템. 없으면 키가 빠집니다.'),
})
placements_schema = openapi.Schema(type=openapi.TYPE_ARRAY, items=placement_schema)
synergy_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'number': openapi.Schema(type=openapi.TYPE_INTEGER, description='활성 수(상징 포함). K/DA는 인원수가 아니라 K/DA 챔피언의 별 레벨 총합'),
    'effect': STRING,
    'img_src': openapi.Schema(type=openapi.TYPE_STRING, x_nullable=True),
    'sequence': string_list(['bronze', 'silver', 'gold']),
})
synergies_schema = openapi.Schema(
    type=openapi.TYPE_ARRAY, items=openapi.Schema(
        type=openapi.TYPE_OBJECT, additional_properties=synergy_schema),
    description='원소 1개짜리 배열. 키는 시너지 이름, 고유 특성 다음 활성 수 내림차순')
meta_info_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'id': INTEGER,
    'title': openapi.Schema(type=openapi.TYPE_STRING, example='학살자 비에고'),
    'like_count': INTEGER,
    'dislike_count': INTEGER,
    'reroll_lv': openapi.Schema(
        type=openapi.TYPE_INTEGER,
        description='리롤 추천 레벨. 3성 유닛이 있으면 가장 비싼 3성의 코스트로 정함'
                    '(1→5, 2→6, 3→7, 4 이상→8). 없으면 대표 레벨(9 이상이면 한 단계 아래, '
                    '제목에 나온 5코스트 이상 주력이 있으면 9). 대표 레벨보다 높지 않음'),
    'default_level': openapi.Schema(type=openapi.TYPE_INTEGER, description='대표 배치의 레벨'),
    'team_code': openapi.Schema(
        type=openapi.TYPE_STRING,
        description='게임 팀 플래너 코드(소환 유닛 제외). 번호를 모르는 챔피언이 있으면 빈 문자열',
        example='024014114123fb41d4183ee43e3e9000TFTSet19'),
    'champions': placements_schema,
}, description='배치가 없으면 champions가 빠집니다.')
meta_result_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'meta': meta_info_schema,
    'synergys': synergies_schema,
    'detail_info': openapi.Schema(type=openapi.TYPE_STRING, description='줄바꿈이 포함된 덱 설명'),
    'selected_level': openapi.Schema(type=openapi.TYPE_INTEGER, description='실제로 반환한 레벨'),
    'available_levels': openapi.Schema(
        type=openapi.TYPE_ARRAY, items=INTEGER,
        description='배치가 저장된 레벨과 대표 레벨의 중복 없는 오름차순 목록'),
})
meta_results_schema = openapi.Schema(type=openapi.TYPE_ARRAY, items=meta_result_schema)
# 페이지네이션 응답(GET /meta/metasearch/)
lol_meta_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'count': openapi.Schema(type=openapi.TYPE_INTEGER, description='전체 메타 수'),
    'previous_page_url': openapi.Schema(type=openapi.TYPE_STRING, x_nullable=True),
    'next_page_url': openapi.Schema(type=openapi.TYPE_STRING, x_nullable=True),
    'page': INTEGER,
    'page_size': openapi.Schema(type=openapi.TYPE_INTEGER,
                                description='기본 페이지 크기(10). page_size 요청값과 다를 수 있음'),
    'total_pages': INTEGER,
    'resultcode': openapi.Schema(type=openapi.TYPE_STRING, example='SUCCESS'),
    'data': meta_results_schema,
})
favorite_result_schema = openapi.Schema(type=openapi.TYPE_OBJECT, properties={
    'meta': meta_info_schema,
    'synergys': synergies_schema,
}, description='메타 조회와 달리 detail_info·selected_level·available_levels가 없습니다.')

champion_response_schema = success_schema(
    string_list(['아무무', '비에고', '브라이어', '드레이븐', '카이사']))