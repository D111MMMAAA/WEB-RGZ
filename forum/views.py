import uuid
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Prefetch
from django.http import HttpResponseBadRequest, HttpResponseNotFound, HttpResponseServerError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.text import get_valid_filename
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView
from django.views.generic.edit import CreateView, DeleteView, FormView, UpdateView

from .forms import AddPostForm, AddPostModelForm, CommentForm, UploadFileForm
from .models import Category, Comment, Post, PostReaction, Tag
from .utils import DataMixin


def page_not_found(request, exception):
    return HttpResponseNotFound("Страница не найдена (404)")


def server_error(request):
    return HttpResponseServerError("Ошибка сервера (500)")


def parse_tag_names(raw_tags):
    seen = set()
    tag_names = []

    for raw_tag in raw_tags.split(","):
        tag_name = raw_tag.strip()
        normalized = tag_name.casefold()
        if not tag_name or normalized in seen:
            continue
        seen.add(normalized)
        tag_names.append(tag_name)

    return tag_names


def sync_post_tags(post, tag_names):
    tags = [Tag.objects.get_or_create(tag=tag_name)[0] for tag_name in tag_names]
    post.tags.set(tags)


def get_category_statistics():
    categories = list(
        Category.objects.select_related("contact")
        .annotate(posts_count=Count("posts"))
        .order_by("name")
    )
    for category in categories:
        category.safe_contact = getattr(category, "contact", None)
    return categories


def handle_uploaded_file(uploaded_file):
    uploads_dir = Path(settings.MEDIA_ROOT) / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    original_name = Path(uploaded_file.name).name
    stem = get_valid_filename(Path(original_name).stem) or "file"
    ext = Path(original_name).suffix

    unique_name = f"{stem}_{uuid.uuid4().hex}{ext}"
    file_path = uploads_dir / unique_name

    with file_path.open("wb+") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    return file_path.relative_to(settings.MEDIA_ROOT).as_posix()


def get_user_display_name(user):
    full_name = user.get_full_name().strip()
    return full_name or user.username


class PostListBaseView(DataMixin, ListView):
    template_name = "forum/index.html"
    context_object_name = "posts"

    def get_current_query(self):
        return self.request.GET.get("q", "").strip()

    def get_current_status(self):
        return self.request.GET.get("status", "all")

    def get_current_sort(self):
        return self.request.GET.get("sort", "newest")

    def apply_filters(self, queryset):
        return (
            queryset.visible_to(self.request.user)
            .with_search(self.get_current_query())
            .with_status(self.get_current_status())
            .sorted(self.get_current_sort())
        )

    def get_page_query(self):
        query_params = self.request.GET.copy()
        query_params.pop("page", None)
        encoded_params = query_params.urlencode()
        return f"{encoded_params}&" if encoded_params else ""

    def get_filter_context(self):
        return {
            "current_query": self.get_current_query(),
            "current_status": self.get_current_status(),
            "current_sort": self.get_current_sort(),
            "page_query": self.get_page_query(),
        }


class IndexView(PostListBaseView):
    title_page = "форум жителей общежитий нгту"

    def get_queryset(self):
        return self.apply_filters(Post.objects.all())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            cat_selected="",
            **self.get_filter_context(),
        )


class CategoryPostListView(PostListBaseView):
    def get_queryset(self):
        self.category = get_object_or_404(Category, slug=self.kwargs["cat_slug"])
        return self.apply_filters(Post.objects.in_category(self.category.slug))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            title=f"темы: {self.category.name}",
            cat_selected=self.category.slug,
            current_category=self.category,
            **self.get_filter_context(),
        )


class TagPostListView(PostListBaseView):
    def get_queryset(self):
        self.tag = get_object_or_404(Tag, slug=self.kwargs["tag_slug"])
        return self.apply_filters(Post.objects.with_tag(self.tag.slug)).distinct()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            title=f"тег: {self.tag.tag}",
            cat_selected="",
            current_tag=self.tag,
            **self.get_filter_context(),
        )


class ShowPostView(DataMixin, DetailView):
    model = Post
    template_name = "forum/post.html"
    context_object_name = "post"
    slug_url_kwarg = "post_slug"
    slug_field = "slug"

    def get_queryset(self):
        return (
            Post.objects.visible_to(self.request.user)
            .prefetch_related(
                Prefetch("comments", queryset=Comment.objects.select_related("author")),
                Prefetch("reactions", queryset=PostReaction.objects.select_related("user")),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        reactions = list(self.object.reactions.all())
        reaction_counts = {
            PostReaction.Value.LIKE: sum(1 for reaction in reactions if reaction.value == PostReaction.Value.LIKE),
            PostReaction.Value.DISLIKE: sum(1 for reaction in reactions if reaction.value == PostReaction.Value.DISLIKE),
        }
        user_reaction = None
        if self.request.user.is_authenticated:
            user_reaction = next(
                (reaction.value for reaction in reactions if reaction.user_id == self.request.user.id),
                None,
            )

        return self.get_mixin_context(
            context,
            title=self.object.title,
            cat_selected=self.object.category.slug,
            comments=list(self.object.comments.all()),
            comment_form=CommentForm() if self.request.user.is_authenticated else None,
            can_comment=self.request.user.is_authenticated,
            can_manage_post=self.request.user.is_authenticated
            and (self.request.user.is_staff or self.object.created_by_id == self.request.user.id),
            reaction_counts=reaction_counts,
            user_reaction=user_reaction,
        )


class AddCommentView(LoginRequiredMixin, View):
    def post(self, request, post_slug):
        post = get_object_or_404(Post.objects.visible_to(request.user), slug=post_slug)
        form = CommentForm(request.POST)

        if form.is_valid():
            Comment.objects.create(
                post=post,
                author=request.user,
                body=form.cleaned_data["body"],
            )
            messages.success(request, "Комментарий добавлен.")
        else:
            messages.error(request, "Не удалось добавить комментарий. Проверьте текст и попробуйте снова.")

        return redirect(post)


class PostReactionView(LoginRequiredMixin, View):
    def post(self, request, post_slug, action):
        if action not in PostReaction.Value.values:
            return HttpResponseBadRequest("Неверное действие.")

        post = get_object_or_404(Post.objects.visible_to(request.user), slug=post_slug)
        reaction, created = PostReaction.objects.get_or_create(
            post=post,
            user=request.user,
            defaults={"value": action},
        )

        if created:
            messages.success(request, "Реакция сохранена.")
        elif reaction.value == action:
            reaction.delete()
            messages.success(request, "Реакция удалена.")
        else:
            reaction.value = action
            reaction.save()
            messages.success(request, "Реакция изменена.")

        return redirect(post)


class AboutView(LoginRequiredMixin, DataMixin, FormView):
    template_name = "forum/about.html"
    form_class = UploadFileForm
    success_url = reverse_lazy("forum:about")
    title_page = "о форуме"

    def form_valid(self, form):
        relative_path = handle_uploaded_file(form.cleaned_data["file"])
        self.request.session["uploaded_file_url"] = f"{settings.MEDIA_URL}{relative_path}"
        messages.success(self.request, "Файл успешно загружен.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        uploaded_file_url = self.request.session.pop("uploaded_file_url", "")

        return self.get_mixin_context(
            context,
            cat_selected="",
            categories_stats=get_category_statistics(),
            posts_count=Post.objects.count(),
            upload_form=context["form"],
            uploaded_file_url=uploaded_file_url,
        )


class AddPageFormView(LoginRequiredMixin, DataMixin, View):
    template_name = "forum/post_form.html"
    title_page = "добавить тему (несвязанная форма)"

    def get_form(self):
        return AddPostForm(
            initial={
                "author": get_user_display_name(self.request.user),
            }
        )

    def get_context_data(self, form):
        return self.get_mixin_context(
            {},
            form=form,
            form_title="Новая тема (Form)",
            submit_label="Создать тему",
            cat_selected="",
            form_enctype="",
        )

    def get(self, request):
        return render(request, self.template_name, self.get_context_data(self.get_form()))

    def post(self, request):
        form = AddPostForm(request.POST)
        if form.is_valid():
            cleaned_data = form.cleaned_data
            post = Post.objects.create(
                title=cleaned_data["title"],
                summary=cleaned_data["summary"],
                content=cleaned_data["content"],
                author=cleaned_data["author"],
                created_by=request.user,
                category=cleaned_data["category"],
                status=cleaned_data["status"],
            )
            sync_post_tags(post, parse_tag_names(cleaned_data["tags"]))
            messages.success(request, "Тема создана.")
            return redirect(post)

        return render(request, self.template_name, self.get_context_data(form))


class AddPageView(LoginRequiredMixin, DataMixin, CreateView):
    form_class = AddPostModelForm
    template_name = "forum/post_form.html"
    title_page = "добавить тему"

    def get_initial(self):
        initial = super().get_initial()
        initial.setdefault("author", get_user_display_name(self.request.user))
        return initial

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Тема создана.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            form_title="Новая тема",
            submit_label="Создать тему",
            cat_selected="",
            form_enctype="multipart/form-data",
        )


class EditPostView(LoginRequiredMixin, DataMixin, UpdateView):
    model = Post
    form_class = AddPostModelForm
    template_name = "forum/post_form.html"
    slug_url_kwarg = "post_slug"
    slug_field = "slug"
    title_page = "редактировать тему"

    def get_queryset(self):
        return Post.objects.visible_to(self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Тема обновлена.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            form_title=f"Редактирование: {self.object.title}",
            submit_label="Сохранить изменения",
            cat_selected=self.object.category.slug,
            post=self.object,
            form_enctype="multipart/form-data",
        )


class DeletePostView(LoginRequiredMixin, DataMixin, DeleteView):
    model = Post
    template_name = "forum/post_confirm_delete.html"
    context_object_name = "post"
    slug_url_kwarg = "post_slug"
    slug_field = "slug"
    success_url = reverse_lazy("forum:index")
    title_page = "удалить тему"

    def get_queryset(self):
        return Post.objects.visible_to(self.request.user)

    def delete(self, request, *args, **kwargs):
        messages.success(request, "Тема удалена.")
        return super().delete(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            cat_selected=self.object.category.slug,
        )


class ContactView(DataMixin, TemplateView):
    template_name = "forum/contact.html"
    title_page = "обратная связь"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context, cat_selected="")


class LoginView(DataMixin, TemplateView):
    template_name = "forum/login.html"
    title_page = "авторизация"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context, cat_selected="")
