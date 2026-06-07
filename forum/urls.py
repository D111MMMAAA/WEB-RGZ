from django.urls import path, register_converter

from . import views
from .converter import UnicodeSlugConverter

app_name = "forum"

register_converter(UnicodeSlugConverter, "uslug")

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("about/", views.AboutView.as_view(), name="about"),
    path("addpage-form/", views.AddPageFormView.as_view(), name="add_page_form"),
    path("addpage/", views.AddPageView.as_view(), name="add_page"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    path("post/<uslug:post_slug>/", views.ShowPostView.as_view(), name="post"),
    path("post/<uslug:post_slug>/comment/", views.AddCommentView.as_view(), name="add_comment"),
    path("post/<uslug:post_slug>/reaction/<str:action>/", views.PostReactionView.as_view(), name="post_reaction"),
    path("post/<uslug:post_slug>/edit/", views.EditPostView.as_view(), name="edit_post"),
    path("post/<uslug:post_slug>/delete/", views.DeletePostView.as_view(), name="delete_post"),
    path("category/<uslug:cat_slug>/", views.CategoryPostListView.as_view(), name="category"),
    path("tag/<uslug:tag_slug>/", views.TagPostListView.as_view(), name="tag"),
]
