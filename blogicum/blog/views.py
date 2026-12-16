from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Post, User


def select_posts(posts):
    return posts.select_related('author', 'category', 'location')


def filtered_select_posts(posts):
    return select_posts(posts).filter(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    )


def get_page(request, posts):
    posts = posts.prefetch_related('comments')
    paginator = Paginator(posts, POSTS_BY_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))
    for post in page_obj:
        post.comment_count = len(post.comments.all())
    return page_obj


def index(request):
    posts = filtered_select_posts(Post.objects)
    return render(request, 'blog/index.html', {
        'page_obj': get_page(request, posts),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = filtered_select_posts(category.posts)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': get_page(request, posts),
    })


def profile(request, username):
    profile = get_object_or_404(User, username=username)
    if request.user == profile:
        posts = select_posts(profile.posts)
    else:
        posts = filtered_select_posts(profile.posts)
    return render(request, 'blog/profile.html', {
        'profile': profile,
        'page_obj': get_page(request, posts),
    })


@login_required
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )
    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def get_visible_post(request, post_id):
    post = get_object_or_404(select_posts(Post.objects), pk=post_id)
    if post.author == request.user:
        return post
    if not post.is_published or post.pub_date > now():
        raise Http404
    if not post.category or not post.category.is_published:
        raise Http404
    return post


def render_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': post.comments.select_related('author'),
        'form': form,
    })


def post_detail(request, post_id):
    post = get_visible_post(request, post_id)
    return render_post(request, post, CommentForm())


@login_required
def post_form(request, post_id=None):
    post = None
    if post_id is not None:
        post = get_object_or_404(Post, pk=post_id)
        if post.author != request.user:
            return redirect('blog:post_detail', post_id=post_id)

    form = PostForm(
        request.POST if request.method == 'POST' else None,
        files=request.FILES or None,
        instance=post,
    )
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        if post_id is None:
            return redirect('blog:profile', username=request.user.username)
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id, author=request.user)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def add_comment(request, post_id):
    post = get_visible_post(request, post_id)
    form = CommentForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render_post(request, post, form)


def get_own_comment(request, post_id, comment_id):
    post = get_visible_post(request, post_id)
    return get_object_or_404(post.comments, pk=comment_id, author=request.user)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_own_comment(request, post_id, comment_id)
    form = CommentForm(
        request.POST if request.method == 'POST' else None,
        instance=comment,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_own_comment(request, post_id, comment_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
