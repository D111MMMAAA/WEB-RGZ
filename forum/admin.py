from django.contrib import admin
from django.utils.html import format_html

from .models import Category, Comment, DormitoryContact, Post, PostReaction, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(DormitoryContact)
class DormitoryContactAdmin(admin.ModelAdmin):
    list_display = ("id", "category", "commandant", "phone")
    search_fields = ("category__name", "commandant", "phone")


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("id", "tag", "slug")
    search_fields = ("tag", "slug")
    prepopulated_fields = {"slug": ("tag",)}


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    fields = [
        "title",
        "slug",
        "summary",
        "content",
        "photo",
        "post_photo",
        "author",
        "created_by",
        "category",
        "tags",
        "status",
        "created_at",
        "updated_at",
    ]
    readonly_fields = ["post_photo", "created_at", "updated_at"]
    list_display = ("title", "post_photo", "created_at", "status", "category", "created_by")
    list_filter = ("status", "category", "created_by")
    search_fields = ("title", "summary", "content", "author", "created_by__username")
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ("tags",)
    autocomplete_fields = ("category", "created_by")
    save_on_top = True

    @admin.display(description="Изображение")
    def post_photo(self, post):
        if post.photo:
            return format_html("<img src='{}' width='50' alt='{}'>", post.photo.url, post.title)
        return "Без фото"


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "post", "author", "created_at")
    list_filter = ("created_at", "author")
    search_fields = ("body", "post__title", "author__username")


@admin.register(PostReaction)
class PostReactionAdmin(admin.ModelAdmin):
    list_display = ("id", "post", "user", "value", "created_at")
    list_filter = ("value", "created_at")
    search_fields = ("post__title", "user__username")
