from forum.utils import build_menu


def get_forum_context(request):
    return {"menu": build_menu(request.user)}
