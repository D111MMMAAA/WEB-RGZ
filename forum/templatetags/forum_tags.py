from django import template

from forum.models import Category

register = template.Library()


@register.simple_tag()
def get_categories():
    return Category.objects.all()


@register.inclusion_tag("forum/list_categories.html")
def show_categories(cat_selected=""):
    return {"cats": Category.objects.all(), "cat_selected": cat_selected}
