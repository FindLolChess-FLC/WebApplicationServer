"""Give recommended decks one like from a superuser account, same as the reaction API."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F

from Meta.models import LolMeta, MetaReaction


class Command(BaseCommand):
    help = '슈퍼유저 계정으로 지정한 덱에 좋아요를 1개씩 줍니다. 이미 준 덱은 건너뜁니다.'

    def add_arguments(self, parser):
        parser.add_argument('titles', nargs='+', help='덱 제목(정확히 일치)')
        parser.add_argument('--user', help='슈퍼유저 로그인 ID. 생략하면 가장 먼저 만든 슈퍼유저')
        parser.add_argument('--undo', action='store_true', help='이 계정이 준 좋아요를 취소')
        parser.add_argument('--dry-run', action='store_true', help='DB에 저장하지 않고 확인')

    def handle(self, *args, **options):
        users = get_user_model().objects.filter(is_superuser=True, is_active=True)
        if options['user']:
            user = users.filter(**{get_user_model().USERNAME_FIELD: options['user']}).first()
        else:
            user = users.order_by('pk').first()
        if user is None:
            raise CommandError('사용할 활성 슈퍼유저가 없습니다.')

        metas = {meta.title: meta for meta in LolMeta.objects.filter(title__in=options['titles'])}
        missing = [title for title in options['titles'] if title not in metas]
        if missing:
            raise CommandError(f'없는 덱: {missing}')

        done = skipped = 0
        with transaction.atomic():
            for title in options['titles']:
                meta = LolMeta.objects.select_for_update().get(pk=metas[title].pk)
                reaction = MetaReaction.objects.filter(user=user, lol_meta=meta).first()
                if options['undo']:
                    if reaction is None or not reaction.is_like:
                        skipped += 1
                        continue
                    reaction.delete()
                    LolMeta.objects.filter(pk=meta.pk).update(like_count=F('like_count') - 1)
                elif reaction is None:
                    MetaReaction.objects.create(user=user, lol_meta=meta, is_like=True)
                    LolMeta.objects.filter(pk=meta.pk).update(like_count=F('like_count') + 1)
                elif not reaction.is_like:
                    reaction.is_like = True
                    reaction.save(update_fields=['is_like'])
                    LolMeta.objects.filter(pk=meta.pk).update(
                        like_count=F('like_count') + 1, dislike_count=F('dislike_count') - 1)
                else:
                    skipped += 1
                    continue
                done += 1
                self.stdout.write(f'  {title}')
            if options['dry_run']:
                transaction.set_rollback(True)

        action = '취소' if options['undo'] else '좋아요'
        prefix = '예정 ' if options['dry_run'] else ''
        self.stdout.write(self.style.SUCCESS(
            f'{action} {prefix}{done}개 / 건너뜀 {skipped}개 (계정 {user.get_username()})'))
