from django import forms
from django.core.validators import MinLengthValidator

from .models import Category, Comment, Post, PostStatus


def validate_forbidden_words(value):
    forbidden_words = ("спам", "реклама", "казино")
    normalized = value.lower()
    for word in forbidden_words:
        if word in normalized:
            raise forms.ValidationError(
                f'Текст содержит запрещенное слово: "{word}".'
            )


def validate_author_name(value):
    compact_value = "".join(value.split())
    if compact_value.isdigit():
        raise forms.ValidationError("Имя автора не должно состоять только из цифр.")


class AddPostForm(forms.Form):
    title = forms.CharField(
        label="Заголовок темы",
        max_length=200,
        validators=[MinLengthValidator(5), validate_forbidden_words],
    )
    summary = forms.CharField(
        label="Краткое описание",
        max_length=255,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    content = forms.CharField(
        label="Содержимое",
        validators=[MinLengthValidator(20), validate_forbidden_words],
        widget=forms.Textarea(attrs={"rows": 8}),
    )
    author = forms.CharField(
        label="Автор",
        max_length=100,
        validators=[MinLengthValidator(2), validate_author_name],
    )
    category = forms.ModelChoiceField(
        label="Общежитие",
        queryset=Category.objects.all(),
    )
    status = forms.ChoiceField(
        label="Статус",
        choices=PostStatus.choices,
        initial=PostStatus.PUBLISHED,
    )
    tags = forms.CharField(
        label="Теги (через запятую)",
        required=False,
        help_text="Пример: ремонт, прачечная, соседи",
    )


class AddPostModelForm(forms.ModelForm):
    title = forms.CharField(
        label="Заголовок темы",
        max_length=200,
        validators=[MinLengthValidator(5), validate_forbidden_words],
    )
    content = forms.CharField(
        label="Содержимое",
        validators=[MinLengthValidator(20), validate_forbidden_words],
        widget=forms.Textarea(attrs={"rows": 8}),
    )
    author = forms.CharField(
        label="Автор",
        max_length=100,
        validators=[MinLengthValidator(2), validate_author_name],
    )

    class Meta:
        model = Post
        fields = [
            "title",
            "slug",
            "summary",
            "content",
            "photo",
            "author",
            "category",
            "tags",
            "status",
        ]
        widgets = {
            "summary": forms.Textarea(attrs={"rows": 3}),
        }


class CommentForm(forms.ModelForm):
    body = forms.CharField(
        label="Комментарий",
        validators=[MinLengthValidator(3), validate_forbidden_words],
        widget=forms.Textarea(attrs={"rows": 4}),
    )

    class Meta:
        model = Comment
        fields = ["body"]


class UploadFileForm(forms.Form):
    file = forms.FileField(label="Файл")
