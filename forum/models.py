from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify


def make_unique_slug(instance, source_value):
    base_slug = slugify(source_value, allow_unicode=True) or "tema"
    slug = base_slug
    counter = 2

    while instance.__class__._default_manager.filter(slug=slug).exclude(pk=instance.pk).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


class Category(models.Model):
    name = models.CharField("Название общежития", max_length=100, unique=True)
    slug = models.SlugField("Слаг", max_length=120, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("forum:category", kwargs={"cat_slug": self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(self, self.name)
        super().save(*args, **kwargs)


class DormitoryContact(models.Model):
    category = models.OneToOneField(
        Category,
        on_delete=models.CASCADE,
        related_name="contact",
        verbose_name="Общежитие",
    )
    commandant = models.CharField("Комендант", max_length=100)
    phone = models.CharField("Телефон", max_length=20)

    class Meta:
        verbose_name = "Контакт общежития"
        verbose_name_plural = "Контакты общежитий"
        ordering = ["category__name"]

    def __str__(self):
        return f"{self.category.name}: {self.commandant}"


class PostStatus(models.TextChoices):
    DRAFT = "draft", "Черновик"
    PUBLISHED = "published", "Опубликовано"
    RESOLVED = "resolved", "Решено"


class PostQuerySet(models.QuerySet):
    def visible_to(self, user):
        if user.is_staff:
            return self

        if user.is_authenticated:
            return self.filter(Q(status=PostStatus.PUBLISHED) | Q(created_by=user))

        return self.filter(status=PostStatus.PUBLISHED)

    def published(self):
        return self.filter(status=PostStatus.PUBLISHED)

    def with_search(self, query):
        if not query:
            return self

        return self.filter(
            Q(title__icontains=query)
            | Q(summary__icontains=query)
            | Q(content__icontains=query)
            | Q(author__icontains=query)
            | Q(created_by__username__icontains=query)
        )

    def with_status(self, status):
        if not status or status == "all":
            return self

        return self.filter(status=status)

    def in_category(self, category_slug):
        if not category_slug:
            return self

        return self.filter(category__slug=category_slug)

    def with_tag(self, tag_slug):
        if not tag_slug:
            return self

        return self.filter(tags__slug=tag_slug)

    def sorted(self, sort_key):
        sort_map = {
            "newest": "-created_at",
            "oldest": "created_at",
            "title": "title",
            "author": "author",
        }
        return self.order_by(sort_map.get(sort_key, "-created_at"))


class PostManager(models.Manager.from_queryset(PostQuerySet)):
    def get_queryset(self):
        return super().get_queryset().select_related("category", "created_by").prefetch_related("tags")


class Tag(models.Model):
    tag = models.CharField("Тег", max_length=100, db_index=True, unique=True)
    slug = models.SlugField("Слаг", max_length=120, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = "Тег"
        verbose_name_plural = "Теги"
        ordering = ["tag"]

    def __str__(self):
        return self.tag

    def get_absolute_url(self):
        return reverse("forum:tag", kwargs={"tag_slug": self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(self, self.tag)
        super().save(*args, **kwargs)


class Post(models.Model):
    title = models.CharField("Заголовок", max_length=200)
    slug = models.SlugField("Слаг", max_length=220, unique=True, allow_unicode=True)
    summary = models.TextField("Краткое описание", max_length=255, blank=True)
    content = models.TextField("Содержимое")
    photo = models.ImageField(
        "Фото",
        upload_to="photos/%Y/%m/%d/",
        default=None,
        blank=True,
        null=True,
    )
    author = models.CharField("Автор", max_length=100)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="forum_posts",
        verbose_name="Создатель",
        blank=True,
        null=True,
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="posts",
        verbose_name="Общежитие",
    )
    tags = models.ManyToManyField("Tag", blank=True, related_name="tags", verbose_name="Теги")
    status = models.CharField(
        "Статус",
        max_length=10,
        choices=PostStatus.choices,
        default=PostStatus.PUBLISHED,
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    objects = PostManager()

    class Meta:
        verbose_name = "Тема форума"
        verbose_name_plural = "Темы форума"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("forum:post", kwargs={"post_slug": self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(self, self.title)
        super().save(*args, **kwargs)


class Comment(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="Тема",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="forum_comments",
        verbose_name="Автор",
    )
    body = models.TextField("Комментарий")
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Комментарий"
        verbose_name_plural = "Комментарии"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author}: {self.body[:40]}"


class PostReaction(models.Model):
    class Value(models.TextChoices):
        LIKE = "like", "Нравится"
        DISLIKE = "dislike", "Не нравится"

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="reactions",
        verbose_name="Тема",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="forum_reactions",
        verbose_name="Пользователь",
    )
    value = models.CharField("Оценка", max_length=8, choices=Value.choices)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Реакция на тему"
        verbose_name_plural = "Реакции на темы"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="unique_post_reaction_per_user"),
        ]

    def __str__(self):
        return f"{self.user} -> {self.post}: {self.get_value_display()}"
