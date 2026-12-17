from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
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
    return paginator.get_page(request.GET.get('page'))


def add_comment_count(posts):
    for post in posts:
        post.comment_count = len(post.comments.all())


def index(request):
    posts = filtered_select_posts(Post.objects)
    page_obj = get_page(request, posts)
    add_comment_count(page_obj)
    return render(request, 'blog/index.html', {
        'page_obj': page_obj,
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = filtered_select_posts(category.posts)
    page_obj = get_page(request, posts)
    add_comment_count(page_obj)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': page_obj,
    })


def profile(request, username):
    profile = get_object_or_404(User, username=username)
    if request.user == profile:
        posts = select_posts(profile.posts)
    else:
        posts = filtered_select_posts(profile.posts)
    page_obj = get_page(request, posts)
    add_comment_count(page_obj)
    return render(request, 'blog/profile.html', {
        'profile': profile,
        'page_obj': page_obj,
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
    if request.user.is_authenticated:
        post = select_posts(request.user.posts).filter(pk=post_id).first()
        if post is not None:
            return post
    return get_object_or_404(filtered_select_posts(Post.objects), pk=post_id)


def post_detail(request, post_id, form=None):
    post = get_visible_post(request, post_id)
    comments = post.comments.select_related('author')
    post.comment_count = len(comments)
    if form is None:
        form = CommentForm()
    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': comments,
        'form': form,
    })


@login_required
def post_create(request, post_id=None):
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
    form = CommentForm(request.POST if request.method == 'POST' else None)
    if not form.is_valid():
        return post_detail(request, post_id, form)

    post = get_visible_post(request, post_id)
    comment = form.save(commit=False)
    comment.author = request.user
    comment.post = post
    comment.save()
    return redirect('blog:post_detail', post_id=post_id)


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
