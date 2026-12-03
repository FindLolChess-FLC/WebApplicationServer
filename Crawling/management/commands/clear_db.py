from Meta.models import *
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = '시즌 전환 시 기초 데이터와 이전 시즌 메타(설명·레벨 배치·댓글·반응·즐겨찾기 포함)를 지웁니다.'

    def handle(self, *args, **options):
        with transaction.atomic():
            # 외래 키 참조 데이터 먼저 삭제
            MetaReaction.objects.all().delete()
            LolMetaChampion.objects.all().delete()
            Comment.objects.all().delete()
            # 이전 시즌 메타. 설명·레벨 배치(MetaGuide)와 즐겨찾기는 연쇄 삭제된다.
            metas, _ = LolMeta.objects.all().delete()

            ChampionImg.objects.all().delete()
            Champion.objects.all().delete()

            ItemImg.objects.all().delete()
            Item.objects.all().delete()

            AugmenterImg.objects.all().delete()
            Augmenter.objects.all().delete()

            SynergyImg.objects.all().delete()
            Synergy.objects.all().delete()

        self.stdout.write(self.style.SUCCESS(f'모든 데이터를 성공적으로 삭제했습니다. (메타 관련 {metas}개 포함)'))
