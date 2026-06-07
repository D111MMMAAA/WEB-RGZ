from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Comment, Post, PostReaction, PostStatus, Tag


class ForumFeatureTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.owner = self.user_model.objects.create_user(
            username="owner",
            email="owner@example.com",
            password="testpass123",
        )
        self.editor = self.user_model.objects.create_user(
            username="editor",
            email="editor@example.com",
            password="testpass123",
        )
        self.staff = self.user_model.objects.create_user(
            username="staff",
            email="staff@example.com",
            password="testpass123",
            is_staff=True,
        )
        self.category = Category.objects.create(name="Общежитие №1", slug="obshchezhitie-1")
        self.tag = Tag.objects.create(tag="ремонт", slug="remont")
        self.published_post = Post.objects.create(
            title="Публичная тема",
            slug="public-topic",
            summary="Короткое описание",
            content="Длинный текст для публичной темы.",
            author="owner",
            created_by=self.owner,
            category=self.category,
            status=PostStatus.PUBLISHED,
        )
        self.published_post.tags.add(self.tag)
        self.draft_post = Post.objects.create(
            title="Черновик",
            slug="draft-topic",
            summary="Черновой текст",
            content="Длинный текст черновой темы.",
            author="owner",
            created_by=self.owner,
            category=self.category,
            status=PostStatus.DRAFT,
        )

    def test_anonymous_user_sees_only_published_posts(self):
        response = self.client.get(reverse("forum:index"))

        self.assertContains(response, "Публичная тема")
        self.assertNotContains(response, "draft-topic")

    def test_owner_can_open_own_draft_but_other_user_cannot(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("forum:post", kwargs={"post_slug": "draft-topic"}))
        self.assertEqual(response.status_code, 200)

        self.client.logout()
        self.client.force_login(self.editor)
        response = self.client.get(reverse("forum:post", kwargs={"post_slug": "draft-topic"}))
        self.assertEqual(response.status_code, 404)

    def test_logged_in_user_can_create_post_and_become_creator(self):
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("forum:add_page"),
            data={
                "title": "Новая тема",
                "slug": "new-topic",
                "summary": "Сводка",
                "content": "Очень содержательная новая тема для форума.",
                "photo": "",
                "author": "editor",
                "category": self.category.pk,
                "tags": [self.tag.pk],
                "status": PostStatus.PUBLISHED,
            },
        )

        self.assertEqual(response.status_code, 302)
        post = Post.objects.get(slug="new-topic")
        self.assertEqual(post.created_by, self.editor)
        self.assertTrue(post.tags.filter(pk=self.tag.pk).exists())

    def test_owner_can_edit_and_delete_own_post(self):
        self.client.force_login(self.owner)
        edit_url = reverse("forum:edit_post", kwargs={"post_slug": "public-topic"})
        response = self.client.get(edit_url)
        self.assertEqual(response.status_code, 200)

        delete_url = reverse("forum:delete_post", kwargs={"post_slug": "public-topic"})
        response = self.client.post(delete_url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Post.objects.filter(slug="public-topic").exists())

    def test_user_can_comment_and_toggle_reaction(self):
        self.client.force_login(self.editor)

        comment_url = reverse("forum:add_comment", kwargs={"post_slug": "public-topic"})
        response = self.client.post(comment_url, data={"body": "Спасибо за информацию!"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Comment.objects.filter(post=self.published_post).count(), 1)

        like_url = reverse("forum:post_reaction", kwargs={"post_slug": "public-topic", "action": "like"})
        response = self.client.post(like_url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(PostReaction.objects.filter(post=self.published_post, value=PostReaction.Value.LIKE).count(), 1)

        response = self.client.post(like_url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(PostReaction.objects.filter(post=self.published_post, user=self.editor).exists())

    def test_staff_can_access_any_post(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("forum:post", kwargs={"post_slug": "draft-topic"}))
        self.assertEqual(response.status_code, 200)
