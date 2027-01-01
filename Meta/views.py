from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from .models import Champion, Synergy, Item, LolMeta, LolMetaChampion, Augmenter, MetaReaction, Comment
from .serializers import ChampionSerializer, ItemSerializer, SynergySerializer, AugmenterSerializer, ReactionSerializer, CommentSerializer
from django.utils import timezone
from django.db.models import F, Q

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

from User.permission import IsAuthenticatedAndTokenVerified
from .schema import (augmenter_schema, auth_header, auth_responses, champion_response_schema,
                     champion_schema, comment_result_schema, comment_schema, fail_response,
                     item_schema, level_parameter, lol_meta_schema, message_response,
                     meta_results_schema, name_parameter, reaction_count_schema, reaction_schema,
                     success_response, synergy_info_schema)
from .utils import find_db
from .meta_response import meta_response_data
from rest_framework.exceptions import ValidationError



# 챔피언 조회
class ChampionSearchView(APIView):
    @swagger_auto_schema(
        operation_description='챔피언 조회',
        operation_summary='챔피언 조회',
        operation_id='기본_챔피언',
        tags=['기본'],
        manual_parameters=[name_parameter('챔피언')],
        responses={
            200: success_response(
                '챔피언 정보를 조회했습니다. name이 있으면 data는 챔피언 1개, '
                '없으면 코스트 내림차순 배열입니다(소환 유닛 포함).', champion_schema),
            404: fail_response('해당 챔피언 정보를 찾을 수 없습니다.', '해당하는 챔피언이 없습니다'),
        }
    )

    def get(self, request):
        name = request.query_params.get('name')
        if name:
            champion_instance = Champion.objects.filter(name = name).first()
            
            if champion_instance:
                serializer = ChampionSerializer(champion_instance)       
                return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({'resultcode': 'FAIL', 'message': '해당하는 챔피언이 없습니다'}, status=status.HTTP_404_NOT_FOUND)
                
        else:
            champions = Champion.objects.all().order_by('-price') 
            serializer = ChampionSerializer(champions, many=True)
            return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
        

# 메타 사용 챔피언 조회
class UseChampionSearchView(APIView):
    @swagger_auto_schema(
        operation_summary='사용 챔피언 조회',
        operation_id='기본_사용 챔피언',
        tags=['기본'],
        operation_description='메타 배치에 한 번 이상 쓰인 챔피언 이름 목록(중복 제거)',
        responses={
            200: openapi.Response(
                description='사용 챔피언 이름을 조회했습니다.',
                schema=champion_response_schema,
            )
        }
    )

    def get(self, request):
        champions = list(dict.fromkeys(
            LolMetaChampion.objects.values_list('champion__name', flat=True)))

        return Response({'resultcode': 'SUCCESS', 'data': champions}, status=status.HTTP_200_OK)
        

# 시너지 조회
class SynergySearchView(APIView):
    @swagger_auto_schema(
        operation_description='시너지 조회',
        operation_summary='시너지 조회',
        operation_id='기본_시너지',
        tags=['기본'],
        manual_parameters=[name_parameter('시너지')],
        responses={
            200: success_response(
                '시너지 정보와 해당 시너지 챔피언 이름을 조회했습니다. name이 있으면 data는 '
                '시너지 1개, 없으면 배열입니다.', synergy_info_schema),
            404: fail_response('해당 시너지 정보를 찾을 수 없습니다.', '해당하는 시너지가 없습니다'),
        }
    )

    def get(self, request):
        synergy = request.query_params.get('name')
        if synergy:
            synergy_instance = Synergy.objects.filter(name = synergy).first()

            if synergy_instance:
                serializer = SynergySerializer(synergy_instance)
                champion_data = [champ.name for champ in synergy_instance.champion_set.all()]
                data = {**serializer.data, 'champion': champion_data}

                return Response({'resultcode': 'SUCCESS', 'data': data}, status=status.HTTP_200_OK)
            else:
                return Response({'resultcode': 'FAIL', 'message': '해당하는 시너지가 없습니다'}, status=status.HTTP_404_NOT_FOUND)
            
        else:
            synergys = Synergy.objects.all().order_by('id')
            champion_instances =  [synergy_champ.champion_set.all() for synergy_champ in synergys]
            champion_data = [[champion.name for champion in champion_set] for champion_set in champion_instances]
            
            serializer = SynergySerializer(synergys, many=True)
            data = [{**synergy, 'champion': champion_data[index]} for index,synergy in enumerate(serializer.data)]
            return Response({'resultcode': 'SUCCESS', 'data': data}, status=status.HTTP_200_OK)


# 아이템 조회
class ItemSearchView(APIView):
    @swagger_auto_schema(
        operation_description='아이템 조회',
        operation_summary='아이템 조회',
        operation_id='기본_아이템',
        tags=['기본'],
        manual_parameters=[name_parameter('아이템')],
        responses={
            200: success_response(
                '아이템 정보를 조회했습니다. name이 있으면 data는 아이템 1개, 없으면 배열입니다.',
                item_schema),
            404: fail_response('해당 아이템 정보를 찾을 수 없습니다.', '해당하는 아이템이 없습니다'),
        }
    )

    def get(self, request):
        item = request.query_params.get('name')
        if item:
            item_instance = Item.objects.filter(name = item).first()

            if item_instance:
                serializer = ItemSerializer(item_instance)
                return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({'resultcode': 'FAIL', 'message': '해당하는 아이템이 없습니다'}, status=status.HTTP_404_NOT_FOUND)
            
        else:
            items = Item.objects.all().order_by('id') 
            serializer = ItemSerializer(items, many=True)
            return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)


# 증강체 조회
class AugmenterSearchView(APIView):
    @swagger_auto_schema(
        operation_description='증강체 조회',
        operation_summary='증강체 조회',
        operation_id='기본_증강체',
        tags=['기본'],
        manual_parameters=[
            openapi.Parameter(
                'tier', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=False,
                description='이 티어의 증강체 배열을 반환합니다. name보다 우선합니다.'),
            name_parameter('증강체'),
        ],
        responses={
            200: success_response(
                '증강체 정보를 조회했습니다. tier가 있거나 둘 다 없으면 배열(전체는 티어순), '
                'name만 있으면 증강체 1개입니다.', augmenter_schema),
            404: fail_response('해당 증강체 정보를 찾을 수 없습니다.',
                               '해당하는 티어가 없습니다', '해당하는 증강체가 없습니다'),
        }
    )

    def get(self, request):
        augmenter_name = request.query_params.get('name')
        augmenter_tier = request.query_params.get('tier')

        if augmenter_tier:
            augmenter_instance = Augmenter.objects.filter(tier=augmenter_tier)
            if augmenter_instance:
                serializer = AugmenterSerializer(augmenter_instance, many=True)
                return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({'resultcode': 'FAIL', 'message': '해당하는 티어가 없습니다'}, status=status.HTTP_404_NOT_FOUND)
            
        if augmenter_name:
            augmenter_instance = Augmenter.objects.filter(name=augmenter_name).first()

            if augmenter_instance:
                serializer = AugmenterSerializer(augmenter_instance)
                return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({'resultcode': 'FAIL', 'message': '해당하는 증강체가 없습니다'}, status=status.HTTP_404_NOT_FOUND)
            
        else:
            augmenters = Augmenter.objects.all().order_by('tier') 
            serializer = AugmenterSerializer(augmenters, many=True)
            return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)


# 커스텀 페이지네이션
class MetaPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size' 
    max_page_size = 100 

    def get_paginated_response(self, data):
        return Response({
            'count': self.page.paginator.count,  
            'previous_page_url': self.get_previous_link(),
            'next_page_url': self.get_next_link(),   
            'page': self.page.number,  
            'page_size': self.page_size,  
            'total_pages': self.page.paginator.num_pages,  
            'resultcode': 'SUCCESS',
            'data': data,
    })


# 메타 조회
class MetaSearchView(APIView):
    @staticmethod
    def selected_level(value):
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise ValidationError({'level': 'level은 1~10 사이의 정수여야 합니다.'})
        try:
            level = int(value)
        except (TypeError, ValueError):
            raise ValidationError({'level': 'level은 1~10 사이의 정수여야 합니다.'})
        if not 1 <= level <= 10:
            raise ValidationError({'level': 'level은 1~10 사이의 정수여야 합니다.'})
        return level

    @swagger_auto_schema(
        operation_description='전체 메타 조회',
        operation_summary='전체 메타 조회',
        operation_id='메타_전체메타',
        tags=['메타'],
        manual_parameters=[
            level_parameter,
            openapi.Parameter(
                'type',
                openapi.IN_QUERY,
                description='best: 좋아요가 싫어요 이상인 메타 중 좋아요 상위 3개. '
                            '생략하면 전체를 좋아요 내림차순으로 반환합니다.',
                type=openapi.TYPE_STRING,
                enum=['best'],
                required=False
            ),
            openapi.Parameter(
                'page',
                openapi.IN_QUERY,
                description='요청할 페이지 번호입니다. 기본값은 1입니다.',
                type=openapi.TYPE_INTEGER,
                required=False
            ),
            openapi.Parameter(
                'page_size',
                openapi.IN_QUERY,
                description='한 페이지에 포함될 항목 수. 기본값 10, 최대 100입니다.',
                type=openapi.TYPE_INTEGER,
                maximum=100,
                required=False
            )
        ],
        responses={
            200: openapi.Response(
                description='성공적으로 메타 정보를 조회했습니다.',
                schema=lol_meta_schema,
            ),
            400: openapi.Response(
                description='level이 1~10 정수가 아닙니다.',
                examples={'application/json': {'level': 'level은 1~10 사이의 정수여야 합니다.'}}),
            404: openapi.Response(
                description='없는 페이지입니다.',
                examples={'application/json': {'detail': '페이지가 유효하지 않습니다.'}}),
        }
    )

    def get(self, request):
        level = self.selected_level(request.query_params.get('level'))
        type = request.query_params.get('type')

        if type == 'best':
            metas = (
                    LolMeta.objects
                    .filter(like_count__gte=F('dislike_count')) 
                    .order_by('-like_count', '-id') 
                    [:3] 
                    )
        else:
            metas = LolMeta.objects.all().order_by('-like_count', '-id')

        paginator = MetaPagination()
        paginated_metas = paginator.paginate_queryset(metas, request)
    
        data = meta_response_data(paginated_metas, level)
        return paginator.get_paginated_response(data)
    
    @swagger_auto_schema(
        operation_description=(
            '메타 ID 또는 키워드로 검색합니다. 페이지네이션 없이 결과 전체를 반환합니다.\n\n'
            '- 첫 값이 숫자면 그 ID의 메타 1개를 찾습니다.\n'
            '- 아니면 첫 키워드가 챔피언 이름(부분 일치)·시너지 이름(일치)·제목(부분 일치) 중 '
            '하나에 맞는 메타를 찾고, 나머지 키워드는 챔피언(부분 일치)·시너지·제목(일치)으로 '
            '좁힙니다. 공백은 무시하고도 비교합니다.'),
        operation_summary='메타 조회',
        operation_id='메타_메타',
        tags=['메타'],
        request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'data': openapi.Schema(
                type=openapi.TYPE_STRING,
                description="메타 ID 또는 ','로 구분한 키워드. 예: '809', '비에고, 학살자'"),
            'level': openapi.Schema(
                type=openapi.TYPE_INTEGER, minimum=1, maximum=10,
                description='선택할 배치 레벨. 생략하거나 자료가 없으면 각 메타의 대표 배치를 반환합니다.'),
        },
        required=['data'],
    ),
        responses={
            200: success_response('성공적으로 메타 정보를 조회했습니다.', meta_results_schema),
            400: openapi.Response(
                description='data가 비었거나 level이 1~10 정수가 아닙니다.',
                examples={'application/json': [
                    {'data': '검색할 ID 또는 키워드를 입력하세요.'},
                    {'level': 'level은 1~10 사이의 정수여야 합니다.'},
                ]}),
            404: fail_response('해당 메타 정보를 찾을 수 없습니다.', '해당하는 메타가 없습니다.'),
        }
    )
    
    def post(self, request):
        level = self.selected_level(request.data.get('level'))
        value = request.data.get('data')
        if not isinstance(value, str) or not value.strip():
            raise ValidationError({'data': '검색할 ID 또는 키워드를 입력하세요.'})
        search_data = [keyword.strip() for keyword in value.split(',') if keyword.strip()]
        if not search_data:
            raise ValidationError({'data': '검색할 ID 또는 키워드를 입력하세요.'})
        
        total_data = find_db(search_data)
            
        data = meta_response_data(total_data, level)

        if data == []:
            return Response({'resultcode': 'FAIL', 'message': '해당하는 메타가 없습니다.'}, status=status.HTTP_404_NOT_FOUND)

        return Response({'resultcode': 'SUCCESS', 'data': data}, status=status.HTTP_200_OK)


# 리액션 조회
class CheckReactionView(APIView):
    permission_classes = [IsAuthenticatedAndTokenVerified]
    @swagger_auto_schema(
        operation_description='리액션 조회',
        operation_summary='리액션 조회',
        operation_id='리액션_조회',
        tags=['리액션'],
        manual_parameters=[
            auth_header,
            openapi.Parameter(
                'meta_id',
                openapi.IN_QUERY,
                description='조회할 메타 ID',
                type=openapi.TYPE_INTEGER,
                required=True
            ),
        ],
        responses={
            200: success_response(
                '내 리액션을 조회했습니다. 리액션하지 않았으면 빈 배열입니다.',
                openapi.Schema(type=openapi.TYPE_ARRAY, items=reaction_schema)),
            400: fail_response('meta_id가 없습니다.', '잘못된 토큰 또는 아이디 입니다.'),
            **auth_responses,
        }
    )

    def get(self, request):
        user = request.user
        meta_id = request.query_params.get('meta_id')
        
        if meta_id:
            data = MetaReaction.objects.filter(Q(user=user) & Q(lol_meta_id=meta_id))
            serializer = ReactionSerializer(data, many=True)
            return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
        
        return Response({'resultcode': 'FAIL', 'message': '잘못된 토큰 또는 아이디 입니다.'}, status=status.HTTP_400_BAD_REQUEST)


# 리액션 하기
class ReactionView(APIView):
    permission_classes = [IsAuthenticatedAndTokenVerified]
    @swagger_auto_schema(
        operation_summary='리액션 하기',
        operation_id='리액션_하기',
        tags=['리액션'],
        operation_description='좋아요·싫어요를 누릅니다. 반대 리액션을 이미 눌렀다면 바꿉니다.',
        manual_parameters=[auth_header],
        request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'id': openapi.Schema(
                type=openapi.TYPE_INTEGER,
                description='메타 ID'
            ),
            'action': openapi.Schema(
                type=openapi.TYPE_STRING,
                enum=['like', 'dislike'],
                description='like 또는 dislike'
            )
        },
        required=['id', 'action'],
    ),
        responses={
            200: success_response('리액션을 반영하고 메타의 좋아요·싫어요 수를 반환합니다.',
                                  reaction_count_schema),
            400: fail_response('같은 리액션을 다시 눌렀습니다.', '이미 리액션을 눌렀습니다.'),
            404: fail_response('해당하는 메타를 찾을 수 없습니다.', '해당하는 메타가 없습니다'),
            **auth_responses,
        }
    )

    def post(self, request):
        meta_id = request.data['id']
        if request.data['action'] == 'like':
            action = True
        elif request.data['action'] == 'dislike':
            action = False

        user = request.user

        if meta_id:
            meta_instance = LolMeta.objects.get(id=meta_id)

            if meta_instance:
                meta_reaction = MetaReaction.objects.filter(user=user, lol_meta=meta_instance)

                if meta_reaction:
                    if meta_reaction[0].is_like != action:
                        
                        if action == True:
                            meta_reaction.update(is_like = True)
                            meta_instance.like_count += 1
                            meta_instance.dislike_count -= 1

                        elif action == False:
                            meta_reaction.update(is_like = False)
                            meta_instance.dislike_count += 1
                            meta_instance.like_count -= 1

                        meta_instance.save()
                        return Response({'resultcode': 'SUCCESS', 'data': {'likes': meta_instance.like_count, 'dislikes': meta_instance.dislike_count}}, status=status.HTTP_200_OK)
                    
                    return Response({'resultcode': 'FAIL', 'message': '이미 리액션을 눌렀습니다.'}, status=status.HTTP_400_BAD_REQUEST)
                
                reaction, created = MetaReaction.objects.get_or_create(user=user, lol_meta=meta_instance)            
                
                if action == True:
                    reaction.is_like = True
                elif action == False:
                    reaction.is_like = False

                reaction.save()

                if action == True:
                    meta_instance.like_count += 1
                elif action == False:
                    meta_instance.dislike_count += 1

                meta_instance.save()

                return Response({'resultcode': 'SUCCESS', 'data': {'likes': meta_instance.like_count, 'dislikes': meta_instance.dislike_count}}, status=status.HTTP_200_OK)
            
            return Response({'resultcode': 'FAIL', 'message': '해당하는 메타가 없습니다'}, status=status.HTTP_404_NOT_FOUND)


# 리액션 삭제
class DeleteReactionView(APIView):
    permission_classes = [IsAuthenticatedAndTokenVerified]
    @swagger_auto_schema(
        operation_description='내 리액션을 취소합니다.',
        operation_summary='리액션 삭제',
        operation_id='리액션_삭제',
        tags=['리액션'],
        manual_parameters=[auth_header],
        request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'id': openapi.Schema(
                type=openapi.TYPE_INTEGER,
                description='메타 ID'
            ),
        },
        required=['id'], 
    ),
        responses={
            200: success_response('리액션을 취소하고 메타의 좋아요·싫어요 수를 반환합니다.',
                                  reaction_count_schema),
            400: fail_response('id가 비어 있습니다.', '잘못된 접근입니다.'),
            404: fail_response('메타가 없거나 리액션하지 않은 메타입니다.',
                               '해당하는 메타가 없습니다', '리액션한 메타가 없습니다'),
            **auth_responses,
        }
    )

    def delete(self, request):
        meta_id = request.data['id']
        user = request.user

        if meta_id:
            meta_instance = LolMeta.objects.get(id=meta_id)
            if meta_instance:
                meta_reaction = MetaReaction.objects.filter(user=user, lol_meta=meta_instance)
                if len(meta_reaction) > 0:

                    if meta_reaction[0].is_like == True:
                        meta_instance.like_count -= 1
                    elif meta_reaction[0].is_like == False:
                        meta_instance.dislike_count -= 1
                    meta_instance.save()
                    
                    meta_reaction.delete()

                    return Response({'resultcode': 'SUCCESS', 'data': {'likes': meta_instance.like_count, 'dislikes': meta_instance.dislike_count}}, status=status.HTTP_200_OK)

                return Response({'resultcode': 'FAIL', 'message': '리액션한 메타가 없습니다'}, status=status.HTTP_404_NOT_FOUND)

            return Response({'resultcode': 'FAIL', 'message': '해당하는 메타가 없습니다'}, status=status.HTTP_404_NOT_FOUND)
            
        return Response({'resultcode': 'FAIL', 'message': '잘못된 접근입니다.'}, status=status.HTTP_400_BAD_REQUEST)

# 댓글 조회
class CheckCommentView(APIView):
    @swagger_auto_schema(
        operation_description=('댓글을 ID순으로 조회합니다. 파라미터는 함께 쓸 수 있고(모두 만족), '
                               '모두 생략하면 전체 댓글을 반환합니다. 팀 코드는 첫 번째 슈퍼관리자가 '
                               "'팀 코드: <코드>' 댓글로도 남깁니다."),
        operation_summary='댓글 조회',
        operation_id='댓글_조회',
        tags=['댓글'],
        manual_parameters=[
            openapi.Parameter(
                'comment_id',
                openapi.IN_QUERY,
                description='조회할 댓글 ID',
                type=openapi.TYPE_INTEGER,
                required=False
            ),
            openapi.Parameter(
                'meta_id',
                openapi.IN_QUERY,
                description='조회할 메타 ID',
                type=openapi.TYPE_INTEGER,
                required=False
            ),
            openapi.Parameter(
                'user_id',
                openapi.IN_QUERY,
                description='조회할 작성자 유저 ID',
                type=openapi.TYPE_INTEGER,
                required=False
            )
        ],
        responses={
            200: success_response('성공적으로 댓글 정보를 조회했습니다.',
                                  openapi.Schema(type=openapi.TYPE_ARRAY, items=comment_schema)),
            404: fail_response('조건에 맞는 댓글이 없습니다.', '해당하는 댓글이 없습니다.'),
        }
    )

    def get(self, request):
        comment_id = request.query_params.get('comment_id')
        meta_id = request.query_params.get('meta_id')
        user_id = request.query_params.get('user_id')
        
        filter_conditions = {}
        if comment_id:
            filter_conditions['id'] = comment_id
        if meta_id:
            filter_conditions['lol_meta'] = meta_id
        if user_id:
            filter_conditions['writer'] = user_id

        comments = Comment.objects.filter(**filter_conditions).select_related('writer', 'lol_meta').order_by('id')

        if comments.exists():
            serializer = CommentSerializer(comments, many=True)
            return Response({'resultcode': 'SUCCESS', 'data': serializer.data}, status=status.HTTP_200_OK)
        
        return Response({'resultcode': 'FAIL', 'message': '해당하는 댓글이 없습니다.'}, status=status.HTTP_404_NOT_FOUND)


# 댓글 작성
class WriteCommentView(APIView):
    permission_classes = [IsAuthenticatedAndTokenVerified]

    @swagger_auto_schema(
        operation_description='댓글 작성',
        operation_summary='댓글 작성',
        operation_id='댓글_작성',
        tags=['댓글'],
        manual_parameters=[auth_header],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='작성할 메타 ID'),
                'content': openapi.Schema(type=openapi.TYPE_STRING, description='작성할 댓글 내용'),
            },
            required=['id', 'content'],
        ),
        responses={
            200: success_response(
                '성공적으로 댓글을 작성했습니다.', comment_result_schema,
                message=openapi.Schema(type=openapi.TYPE_STRING, example='댓글 작성이 완료되었습니다.')),
            404: fail_response('해당하는 메타가 없습니다.', '해당하는 메타가 없습니다.'),
            **auth_responses,
        }
    )

    def post(self, request):
        meta_id = request.data['id']
        content = request.data['content']
        writer = request.user

        try:
            lol_meta = LolMeta.objects.get(id=meta_id)
        except:
            return Response({'resultcode': 'FAIL', 'message': '해당하는 메타가 없습니다.'}, status=status.HTTP_404_NOT_FOUND)
        
        data = {'meta': lol_meta.title,
                'writer': writer.nickname,
                'content': content,
                'created_at': timezone.now(),}

        if lol_meta:
            Comment.objects.create(lol_meta=lol_meta, writer=writer, content=content)
            return Response({'resultcode': 'SUCCESS', 'message': '댓글 작성이 완료되었습니다.', 'data': data},status=status.HTTP_200_OK)
        
        return Response({'resultcode': 'FAIL', 'message': '잘못된 접근입니다.'}, status=status.HTTP_400_BAD_REQUEST)


# 댓글 수정
class UpdateCommentView(APIView):
    permission_classes = [IsAuthenticatedAndTokenVerified]

    @swagger_auto_schema(
        operation_description='댓글 수정',
        operation_summary='댓글 수정',
        operation_id='댓글_수정',
        tags=['댓글'],
        manual_parameters=[auth_header],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='수정할 댓글 ID'),
                'content': openapi.Schema(type=openapi.TYPE_STRING, description='수정할 댓글 내용'),
            },
            required=['id', 'content'],
        ),
        responses={
            200: success_response(
                '성공적으로 댓글을 수정했습니다.', comment_result_schema,
                message=openapi.Schema(type=openapi.TYPE_STRING, example='댓글 수정이 완료되었습니다.')),
            400: fail_response('본인이 작성한 댓글이 아닙니다.', '잘못된 접근입니다.'),
            404: fail_response('해당하는 댓글이 없습니다.', '해당하는 댓글이 없습니다.'),
            **auth_responses,
        }
    )

    def patch(self, request):
        user = request.user
        comment_id = request.data['id']
        content = request.data['content']

        try:
            comment = Comment.objects.get(id=comment_id)
        except:
            return Response({'resultcode': 'FAIL', 'message': '해당하는 댓글이 없습니다.'}, status=status.HTTP_404_NOT_FOUND)
        
        data = {'meta': comment.lol_meta.title,
                'writer': comment.writer.nickname,
                'content': content,
                'created_at': timezone.now()}
        
        if comment.writer == user:
            comment.content = content
            comment.created_at = timezone.now()
            comment.save()
            return Response({'resultcode': 'SUCCESS', 'message': '댓글 수정이 완료되었습니다.', 'data': data},status=status.HTTP_200_OK)
        
        return Response({'resultcode': 'FAIL', 'message': '잘못된 접근입니다.'}, status=status.HTTP_400_BAD_REQUEST)


# 댓글 삭제
class DeleteCommentView(APIView):
    permission_classes = [IsAuthenticatedAndTokenVerified]
    
    @swagger_auto_schema(
    operation_description='댓글 삭제',
    operation_summary='댓글 삭제',
    operation_id='댓글_삭제',
    tags=['댓글'],
    manual_parameters=[auth_header],
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='삭제할 댓글 ID')
        },
        required=['id'],
    ),
    responses={
        200: message_response('성공적으로 댓글을 삭제했습니다.', '댓글 삭제가 완료되었습니다.'),
        400: fail_response('본인이 작성한 댓글이 아닙니다.', '잘못된 접근입니다.'),
        404: fail_response('해당하는 댓글이 없습니다.', '해당하는 댓글이 없습니다.'),
        **auth_responses,
    }
)

    def delete(self,request):
        user = request.user
        comment_id = request.data['id']

        try:
            comment = Comment.objects.get(id=comment_id)
        except:
            return Response({'resultcode': 'FAIL', 'message': '해당하는 댓글이 없습니다.'}, status=status.HTTP_404_NOT_FOUND)
        
        if comment.writer == user:
            comment.delete()
            return Response({'resultcode': 'SUCCESS', 'message': '댓글 삭제가 완료되었습니다.'},status=status.HTTP_200_OK)
        
        return Response({'resultcode': 'FAIL', 'message': '잘못된 접근입니다.'}, status=status.HTTP_400_BAD_REQUEST)
