from .models import PostStatus

BASE_MENU = [
    {"title": "О форуме", "url_name": "forum:about"},
    {"title": "Добавить тему", "url_name": "forum:add_page", "auth_only": True},
    {"title": "Обратная связь", "url_name": "forum:contact"},
]

SORT_CHOICES = [
    ("newest", "Сначала новые"),
    ("oldest", "Сначала старые"),
    ("title", "По заголовку"),
    ("author", "По автору"),
]


def build_menu(user):
    menu = []

    for item in BASE_MENU:
        if item.get("auth_only") and not (user and user.is_authenticated):
            continue
        menu.append({key: value for key, value in item.items() if key != "auth_only"})

    return menu


class DataMixin:
    paginate_by = 3
    title_page = None

    def get_menu(self):
        return build_menu(getattr(self.request, "user", None))

    def get_mixin_context(self, context, **kwargs):
        if self.title_page:
            context["title"] = self.title_page

        context["menu"] = self.get_menu()
        context["sort_choices"] = SORT_CHOICES
        context["status_choices"] = [("all", "Все статусы"), *PostStatus.choices]
        context["cat_selected"] = ""
        context.update(kwargs)
        return context
