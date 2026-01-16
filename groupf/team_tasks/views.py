# groupf/tasks/views.py
from django.shortcuts import render, redirect ,get_object_or_404
from django.contrib.auth import logout # logout関数をインポート
from django.contrib import messages # メッセージフレームワークをインポート
from django.conf import settings # settings.pyからAPIキーを読み込む
from django.shortcuts import render, redirect, get_object_or_404 # get_object_or_404をインポート
from .models import Task, Tag,TaskStatusMaster, RoleMaster # Manual
import google.generativeai as genai # Gemini SDKをインポート
from django.views.decorators.http import require_POST
from django.core.mail import send_mail

from .forms import TaskRegisterForm # 作成したフォームをインポート
from .models import Task, Tag,User # TaskとTagモデルをインポート
from datetime import datetime # 日付/時刻の操作に必要 (必要に応じて)
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth import logout
from django.contrib import messages
from django.conf import settings
from .models import Task, Tag, Manual,ViewingHistory
import google.generativeai as genai

import json
from django.db.models import Q
from .forms import TaskRegisterForm
from datetime import datetime
from django.contrib.auth.decorators import login_required

import random
from django.contrib.auth.views import LoginView


import csv
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.core.mail import send_mail
from django.urls import reverse
from django.contrib.sites.shortcuts import get_current_site
from .forms import CSVUploadForm # TaskRegisterFormなどの後ろに追加
from .models import RoleMaster
from .forms import ProfileEditForm # 追加
from django.contrib.auth import login
from django.contrib.auth.views import PasswordResetConfirmView
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from .models import (
    Manual,
    ManualStatusMaster,
    ManualVisibilityMaster,
)

from .forms import ManualCreateForm

# --- Gemini API設定 (変更なし) ---
genai.configure(api_key=settings.GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash-latest')

TAG_GENERATION_PROMPT_TEMPLATE = """
以下のタスク名から、ハッシュタグ形式で20個以内の関連タグを生成してください。
タグには必ず #難易度 (高、中、低) のいずれか一つを含めてください。
例: 議事録の製作
出力: #議事録 #文章作成 #ドキュメント作成 #ビジネス文書 #情報整理 #効率化 #会議 #記録 #難易度中
タスク名: {task_title}
出力:
"""

# (このファイル内の他のビュー関数は、簡潔さのために省略しています。
# 実際には top_page, task_assign など他の関数もこのファイルに存在します。)

@login_required
def top_page(request):
    """
    トップページを表示するビュー
    マネージャーの場合は、部下のタスク状況を集計したダッシュボードを表示する
    """
    
    # ユーザーの権限コードを取得
    role_code = request.user.role.code if request.user.role else None

    # --- マネージャー (manager) または 管理者 (admin) の場合 ---
    if role_code == 'manager' or role_code == 'admin':
        
        # 1. 表示対象のメンバーを取得 (自分以外のアクティブなユーザー)
        # ※必要に応じて department で絞り込むなどしてください
        members = User.objects.filter(is_active=True).exclude(id=request.user.id)
        
        dashboard_data = []

        for member in members:
            # --- 基本情報 ---
            # スキル: 完了済みタスクのタグ上位3つを取得
            skills = [tag.name for tag in member.get_completed_tags()][:3]
            
            # 等級: Roleの名前を入れる (例: 一般社員)
            grade = member.role.name if member.role else "-"

            # --- タスク集計 ---
            # 完了以外のタスクを取得
            active_tasks = member.assigned_tasks.exclude(status__code='completed')
            
            own_tasks = []     # 自作 (自分が依頼者、または依頼者なし)
            request_tasks = [] # 依頼 (他人が依頼者)
            difficulty_counts = {'high': 0, 'mid': 0, 'low': 0}

            for task in active_tasks:
                # 期限 (YYYY-MM-DD形式文字列に変換)
                deadline_str = task.due_date.strftime('%Y-%m-%d') if task.due_date else ''
                
                # 自作 vs 依頼 の判定
                if task.requested_by and task.requested_by != member:
                    request_tasks.append({'deadline': deadline_str})
                else:
                    own_tasks.append({'deadline': deadline_str})

                # 難易度の集計 (タグ名に「難易度」が含まれるか判定)
                task_tags = [t.name for t in task.tags.all()]
                is_high = any('難易度高' in t or '高' in t for t in task_tags if '難易度' in t)
                is_mid = any('難易度中' in t or '中' in t for t in task_tags if '難易度' in t)
                is_low = any('難易度低' in t or '低' in t for t in task_tags if '難易度' in t)

                if is_high: difficulty_counts['high'] += 1
                elif is_mid: difficulty_counts['mid'] += 1
                elif is_low: difficulty_counts['low'] += 1
                else:
                    difficulty_counts['mid'] += 1 # デフォルト

            # JSに渡すデータ構造を作成
            dashboard_data.append({
                'id': member.id,
                'name': f"{member.last_name} {member.first_name}",
                'grade': grade,
                'skills': skills,
                'tasks': {
                    'own': own_tasks,
                    'request': request_tasks,
                    'difficulty': difficulty_counts
                }
            })

        context = {
            'page_title': 'チームダッシュボード',
            'members_json': json.dumps(dashboard_data, ensure_ascii=False)
        }
        # 提示された index.html を使います
        return render(request, 'index.html', context)
    
    else:
        # --- 一般社員の場合 ---
        # 既存の index.html のロジックがあればそれを表示
        # ここでは仮に空の context を渡しています
        return render(request, 'index.html', {'page_title': 'マイダッシュボード'})
    
def task_assign(request):
    context = {}
    return render(request, 'tasks/task_assign.html', context)

def task_board(request):
    context = {}
    return render(request, 'tasks/task_board.html', context)

def task_register(request):
    context = {}
    return render(request, 'tasks/task_register.html', context)
def management_support_page(request):
    context = {
        'page_title': 'マネジメント支援'
    }
    return render(request, 'tasks/management_support.html', context)
@login_required
def task_assign_page(request):
    """
    タスク割り当て画面（初期表示）
    """
    context = {
        'page_title': 'タスク割り当て',
    }
    return render(request, 'tasks/task_assign.html', context)


@login_required
def api_search_tasks(request):
    """
    【API】タスク検索機能
    検索ワードを受け取り、割り当て可能なタスク一覧をJSONで返す
    """
    keyword = request.GET.get('keyword', '')
    
    # 検索対象: 「確認待ち」「完了」以外のタスク
    # つまり「未着手」か「着手中」 (マスタのコードで指定)
    target_statuses = ['unstarted', 'in_progress']
    
    tasks = Task.objects.filter(
        status__code__in=target_statuses
    ).select_related('status').prefetch_related('tags')

    if keyword:
        # タスク名で部分一致検索
        tasks = tasks.filter(title__icontains=keyword)

    # JSON形式に変換して返す
    data = []
    for task in tasks:
        data.append({
            'id': task.id,
            'title': task.title,
            'status': task.status.name,
            'due_date': task.due_date.strftime('%Y-%m-%dT%H:%M') if task.due_date else '',
            'tags': [tag.name for tag in task.tags.all()],
            'notes': task.notes,
        })
    
    return JsonResponse({'tasks': data})


@login_required
def api_recommend_users(request):
    """
    【API】ユーザー推奨・検索機能
    タスクIDまたはユーザー名を受け取り、マッチするユーザーリストを返す
    """
    task_id = request.GET.get('task_id')
    user_name_keyword = request.GET.get('user_name', '')
    
    # 全ユーザー（一応、有効な社員のみ）
    users = User.objects.filter(is_active=True).prefetch_related('assigned_tasks')

    # 1. 名前での絞り込み（入力がある場合）
    if user_name_keyword:
        users = users.filter(
            Q(last_name__icontains=user_name_keyword) | 
            Q(first_name__icontains=user_name_keyword)
        )

    # 2. タスクとのマッチング計算
    user_data = []
    
    target_task_tags = []
    if task_id:
        try:
            task = Task.objects.get(id=task_id)
            target_task_tags = list(task.tags.all())
        except Task.DoesNotExist:
            pass

    for user in users:
        # A. 現在抱えている仕事の数（着手中のみ）
        current_load = user.assigned_tasks.filter(status__code='in_progress').count()
        
        # B. タグの一致数（過去の完了タスクから動的に取得したタグと比較）
        match_count = 0
        if target_task_tags:
            # ユーザーが得意なタグ（完了済みタスクのタグ）を取得
            user_skill_tags = user.get_completed_tags()
            # 今回のタスクのタグが、得意タグの中にいくつ含まれているか
            for tag in target_task_tags:
                if tag in user_skill_tags:
                    match_count += 1
        
        user_data.append({
            'id': user.id,
            'name': f"{user.last_name} {user.first_name}",
            'avatar_url': user.avatar.url if user.avatar else None, # 画像URL
            'current_load': current_load,
            'match_count': match_count,
            'department': user.department.name if user.department else "未所属",
        })

    # 3. ソート（並び替え）
    # 優先順位1: マッチ数が多い順 (降順)
    # 優先順位2: 抱えている仕事が少ない順 (昇順)
    user_data.sort(key=lambda x: (-x['match_count'], x['current_load']))

    return JsonResponse({'users': user_data})


@require_POST
@login_required
def api_execute_assignment(request):
    """
    【API】タスク割り当て実行
    """
    try:
        data = json.loads(request.body)
        task_id = data.get('task_id')
        user_id = data.get('user_id')
        new_due_date = data.get('due_date')
        notes = data.get('notes')

        task = Task.objects.get(id=task_id)
        user = User.objects.get(id=user_id)

        # 1. 担当者に追加
        task.assigned_users.add(user)
        
        # 2. 期限の更新（変更があれば）
        if new_due_date:
            task.due_date = new_due_date
            
        # 3. 備考の追記（上書きではなく追記にする例）
        if notes:
            if task.notes:
                task.notes += f"\n\n【割当指示】{notes}"
            else:
                task.notes = notes

        # 4. ステータスを「着手中」に変更（未着手だった場合）
        if task.status.code == 'unstarted':
            try:
                in_progress = TaskStatusMaster.objects.get(code='in_progress')
                task.status = in_progress
            except:
                pass

        task.save()

        # 5. 通知の作成
        from .models import Notification, NotificationTypeMaster
        try:
            type_assign = NotificationTypeMaster.objects.get(code='task_assign')
            Notification.objects.create(
                recipient=user,
                title="新しいタスクが割り当てられました",
                message=f"タスク「{task.title}」の担当に指名されました。",
                notification_type=type_assign,
                related_object_id=task.id,
                link_url='/task-board/' # タスクボードへ誘導
            )
        except Exception as e:
            print(f"通知作成エラー: {e}")

        return JsonResponse({'status': 'success', 'message': f'{user.last_name}さんに割り当てました'})

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

def task_board_page(request):
    """
    タスクボード表示
    ★修正: status__code を使ってフィルタリングする
    """
    tasks = Task.objects.all().prefetch_related('assigned_users', 'tags', 'status')

    context = {
        'page_title': 'タスクボード',
        # マスタテーブルの code フィールドで検索します
        'tasks_unstarted': tasks.filter(status__code='unstarted'),
        'tasks_in_progress': tasks.filter(status__code='in_progress'),
        'tasks_pending': tasks.filter(status__code='pending_review'),
        'tasks_completed': tasks.filter(status__code='completed'),
    }
    return render(request, 'tasks/task_board.html', context)

def task_register_page(request):
    """
    タスク登録
    ★修正: status に文字列ではなく、マスタテーブルのオブジェクトをセットする
    """
    if request.method == 'POST':
        form = TaskRegisterForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            
            # Geminiタグ生成
            task_title = task.title
            generated_tags_str = generate_tags_with_gemini(task_title)
            tag_names = [name.strip().lstrip('#') for name in generated_tags_str.split() if name.strip().startswith('#')]
            
            # ★修正ポイント: ステータスの初期値をマスタから取得
            try:
                unstarted_status = TaskStatusMaster.objects.get(code='unstarted')
                task.status = unstarted_status
            except TaskStatusMaster.DoesNotExist:
                # マスタデータが無い場合の安全策（エラーにするか、とりあえずNoneにするか）
                messages.error(request, 'システムエラー: タスク状態マスタ(unstarted)が見つかりません。')
                return redirect('task_register_page')

            # 一度保存
            task.save()

            # タグ保存
            for tag_name in tag_names:
                tag, created = Tag.objects.get_or_create(name=tag_name)
                task.tags.add(tag)

            # 依頼者設定（ログインしていれば）
            if request.user.is_authenticated:
                task.requested_by = request.user
            
            task.save()

            messages.success(request, 'タスクの登録が完了しました！')
            return redirect('task_register_page')
        else:
            messages.error(request, '入力内容にエラーがあります。')
    else:
        form = TaskRegisterForm()

    context = {
        'page_title': 'タスク登録',
        'form': form,
    }
    return render(request, 'tasks/task_register.html', context)

@login_required
def assign_task_to_self(request, task_id):
    """
    自分に割り当てて着手中にする
    ★修正: ステータス比較と更新をマスタ対応に変更
    """
    task = get_object_or_404(Task, id=task_id)
    
    task.assigned_users.add(request.user)
    
    # ステータスが「未着手」なら「着手中」へ
    # task.status はオブジェクトなので、task.status.code で比較
    if task.status and task.status.code == 'unstarted':
        try:
            in_progress_status = TaskStatusMaster.objects.get(code='in_progress')
            task.status = in_progress_status
        except TaskStatusMaster.DoesNotExist:
            pass # マスタがない場合はステータス変更をスキップ
    
    task.save()
    messages.success(request, f'タスク「{task.title}」に着手しました！')
    return redirect('task_board_page')

@login_required
def complete_task_by_user(request, task_id):
    """
    完了処理
    ★修正: ステータス更新をマスタ対応に変更
    """
    task = get_object_or_404(Task, id=task_id)
    
    if request.user not in task.assigned_users.all():
        return redirect('task_board_page')

    task.completed_users.add(request.user)
    task.save()

    assigned_set = set(task.assigned_users.all())
    completed_set = set(task.completed_users.all())
    
    if assigned_set.issubset(completed_set):
        # 全員完了 -> 確認待ちへ
        try:
            pending_status = TaskStatusMaster.objects.get(code='pending_review')
            task.status = pending_status
            messages.success(request, f'タスク「{task.title}」は全員完了し、確認待ちになりました！')
        except TaskStatusMaster.DoesNotExist:
            messages.error(request, 'ステータスマスタが見つかりません。')
    else:
        remaining = len(assigned_set) - len(completed_set.intersection(assigned_set))
        messages.success(request, f'タスク「{task.title}」のあなたの作業を完了しました。（他 {remaining} 名待ち）')

    task.save()
    return redirect('task_board_page')

def task_guide_page(request):
    context = { 'page_title': 'タスクガイド' }
    return render(request, 'tasks/task_guide.html', context)

def account_create_page(request):
    if request.method == 'POST':
        return redirect('account_create_success_page')
    return render(request, 'accounts/account_create.html')

def account_create_success_page(request):
    return render(request, 'accounts/account_create_success.html')
def account_management_page(request):
    context = { 'page_title': 'アカウント管理' }
    return render(request, 'accounts/account_management.html', context)

def account_list_page(request):
    return render(request, 'accounts/account_list.html')

def account_detail_page(request):
    return render(request, 'accounts/account_detail.html')

def account_logout_view_page(request):
     return redirect('logout_success')

def account_logout_success_page(request):
     return render(request, 'accounts/account_logout_success.html')
# --- マニュアル一覧 (タブ切り替え対応) ---
@login_required
def manual_list(request):
    active_tab = request.GET.get('tab', 'all') # URLの ?tab=... を取得
    
    if active_tab == 'recent':
        # 【閲覧履歴順】自分が最近見た順
        histories = ViewingHistory.objects.filter(user=request.user).select_related('manual')
        manuals = [h.manual for h in histories]
        
    elif active_tab == 'bookmark':
        # 【ブックマーク順】自分がお気に入り登録したもの
        manuals = request.user.bookmarked_manuals.all()
        
    else:
        # 【すべて見る】作成日順（ManualモデルのMetaで決めた順）
        manuals = Manual.objects.all()

    context = {
        'manuals': manuals,
        'active_tab': active_tab,
        'page_title': 'マニュアル一覧'
    } 
    return render(request, 'manual/manual_list.html', context)


# --- マニュアル詳細 (閲覧時に履歴を記録) ---
def manual_detail(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    
    # ログインしていれば閲覧履歴を作成・更新
    if request.user.is_authenticated:
        ViewingHistory.objects.update_or_create(
            user=request.user,
            manual=manual
        )
    
    context = { 
        'manual': manual, 
        'page_title': manual.title, 
    }
    return render(request, 'manual/manual_detail.html', context)


# --- ブックマークの登録・解除 (エラーが出ていた関数) ---
@login_required
def toggle_manual_favorite(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    
    # bookmarksフィールド（ManyToManyField）を使って切り替え
    if manual.bookmarks.filter(id=request.user.id).exists():
        manual.bookmarks.remove(request.user)
        messages.success(request, f'「{manual.title}」をブックマークから外しました。')
    else:
        manual.bookmarks.add(request.user)
        messages.success(request, f'「{manual.title}」をブックマークしました。')
    
    # 元いたページにリダイレクト
    return redirect(request.META.get('HTTP_REFERER', 'manual_list'))
def interview_request_page(request):
    context = { 'page_title': '面談依頼' }
    return render(request, 'manual/interview_request.html', context)
def interview_advice_menu_page(request):
    context = { 'page_title': '面談アドバイス' }
    return render(request, 'tasks/interview_advice_menu.html', context)

genai.configure(api_key=settings.GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')
TAG_GENERATION_PROMPT_TEMPLATE = """
以下のタスク名から、ハッシュタグ形式で20個以内の関連タグを生成してください。
タグには必ず #難易度 (高、中、低) のいずれか一つを含めてください。

例: 議事録の製作
出力: #議事録 #文章作成 #ドキュメント作成 #ビジネス文書 #情報整理 #効率化 #会議 #記録 #難易度中

タスク名: {task_title}
出力:
"""

def generate_tags_with_gemini(task_title):
    try:
        prompt = TAG_GENERATION_PROMPT_TEMPLATE.format(task_title=task_title)
        response = model.generate_content(prompt)
        generated_text = response.text.strip()
        raw_tags = [tag.strip() for tag in generated_text.split('#') if tag.strip()]
        processed_tags = []
        for tag in raw_tags:
            if not tag.startswith('#'):
                tag = '#' + tag
            if tag not in processed_tags:
                processed_tags.append(tag)
            if len(processed_tags) >= 20:
                break
        return " ".join(processed_tags)
    except Exception as e:
        print(f"Gemini API呼び出しエラー: {e}")
        return "#エラー #タグ生成失敗 #難易度不明"

def manual_approval_list(request):
    unapproved_manuals = [
        {'name': '天才入部届', 'date': '2025/11/10', 'type': 'PDF'},
        {'name': '厳正猫飯指南', 'date': '2025/11/10', 'type': 'Excel'},
    ]
    context = { 'unapproved_manuals': unapproved_manuals, }
    return render(request, 'manual/manual_approval.html', context)

def manual_create_view(request):
    if request.method == 'POST':
        return redirect('manual_list')
    return render(request, 'manual/manual_create.html')

def manual_detail(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    context = { 'manual': manual, 'page_title': manual.title, }
    return render(request, 'manual/manual_detail.html', context)

def manual_delete_select_list(request):
    query = request.GET.get('q')
    if query:
        manuals = Manual.objects.filter(title__icontains=query)
    else:
        manuals = Manual.objects.all()
    context = { 'manuals': manuals, }
    return render(request, 'manual/manual_delete_select_list.html', context)

def manual_delete_preview(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    context = { 'manual': manual }
    return render(request, 'manual/manual_delete_preview.html', context)

def manual_delete_execute(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    if request.method == 'POST':
        manual_title = manual.title
        manual.delete()
        messages.success(request, f'マニュアル「{manual_title}」を削除しました。')
        return redirect('manual_delete_select_list')
    context = { 'manual': manual }
    return render(request, 'manual/manual_confirm_delete_final.html', context)

def user_profile_detail(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    profile, created = UserProfile.objects.get_or_create(user=target_user)
    if request.method == 'POST':
        memo_text = request.POST.get('boss_memo')
        profile.boss_memo = memo_text
        profile.save()
        messages.success(request, 'メモを保存しました。')
        return redirect('user_profile_detail', pk=target_user.pk)
    context = { 'target_user': target_user, 'profile': profile, }
    return render(request, 'tasks/user_profile_detail.html', context)

def member_list_view(request):
    members = User.objects.exclude(pk=request.user.pk).order_by('last_name', 'first_name')
    context = { 'members': members, 'page_title': 'メンバー一覧' }
    return render(request, 'tasks/member_list.html', context)

 

# ==========================================================
# ★★★ ここからが修正対象のビュー関数です ★★★
# ==========================================================

@login_required
def my_tasks_page(request):
    """
    MYタスク一覧と、モーダル表示用の詳細データも一緒に渡すビュー
    """
    active_tab = request.GET.get('tab', 'upcoming')

    # ダミーデータ：キーをハイフン(-)からアンダースコア(_)に変更
    upcoming_tasks = {
        "10月31日 期限：7日前": [
            {
                'id': 101, 'title': 'タスク１', 'due_date_full': '10月31日 23:59', 'department': '〇〇部',
                'detail': { 'due_date': '2025/10/31', 'assignee': '佐藤 花子', 'description': 'タスク１の詳細説明です。', 'manual': '基本操作マニュアル' }
            },
            {
                'id': 102, 'title': 'タスク２', 'due_date_full': '10月31日 23:59', 'department': '〇〇部',
                'detail': { 'due_date': '2025/10/31', 'assignee': '鈴木 一郎', 'description': 'タスク２の詳しい内容はこちら。', 'manual': '応用操作マニュアル' }
            },
            {
                'id': 103, 'title': 'タスク３', 'due_date_full': '10月31日 23:59', 'department': '〇〇部',
                'detail': { 'due_date': '2025/10/31', 'assignee': '高橋 次郎', 'description': 'タスク３の補足事項です。', 'manual': 'トラブルシューティング' }
            },
        ],
        "11月5日 期限：12日前": [
            {
                'id': 104, 'title': '企画書レビュー', 'due_date_full': '11月5日 18:00', 'department': '企画部',
                'detail': { 'due_date': '2025/11/05', 'assignee': '田中 三郎', 'description': 'A企画のレビューをお願いします。', 'manual': '企画書作成ガイドライン' }
            }
        ]
    }
    overdue_tasks = {
        "10月20日 期限：4日超過": [
            {
                'id': 201, 'title': '週報の提出', 'due_date_full': '10月20日 17:00', 'department': '営業部',
                'detail': { 'due_date': '2025/10/20', 'assignee': '渡辺 四郎', 'description': '先週分の週報提出が遅れています。', 'manual': '週報テンプレート' }
            }
        ]
    }
    completed_tasks = {
        "10月15日完了": [
            {
                'id': 301, 'title': '経費精算', 'due_date_full': '10月15日 23:59', 'department': '経理部',
                'detail': { 'due_date': '2025/10/15', 'assignee': '伊藤 五郎', 'description': '9月分の経費精算が完了しました。', 'manual': '経費精算システムの使い方' }
            }
        ]
    }

    if active_tab == 'overdue':
        tasks_to_display = overdue_tasks
    elif active_tab == 'completed':
        tasks_to_display = completed_tasks
    else:
        tasks_to_display = upcoming_tasks

    # テンプレートのデータ属性で安全に使うために、各タスクをJSON文字列に変換したバージョンを用意する
    tasks_with_json = {}
    for group_header, tasks in tasks_to_display.items():
        tasks_with_json[group_header] = []
        for task in tasks:
            # 各タスク辞書に 'json_string' というキーで、そのタスク自身のJSON文字列を追加
            task['json_string'] = json.dumps(task)
            tasks_with_json[group_header].append(task)

    context = {
        'page_title': 'MYタスク',
        'tasks_to_display': tasks_with_json, # JSON文字列付きの辞書を渡す
        'active_tab': active_tab,
    }
    return render(request, 'tasks/my_tasks.html', context)


# (my_task_detail_page は不要になったのでコメントアウトまたは削除)

@login_required
def task_transfer_page(request, task_id):
    """
    タスク譲渡フォームを表示・処理するビュー
    """
    if request.method == 'POST':
        task_title = request.POST.get('task_title', '選択されたタスク')
        messages.success(request, f'タスク「{task_title}」の譲渡処理を行いました。')
        return redirect('my_tasks_page')

    # GETリクエスト時のダミーデータ
    task_data = {
        'id': task_id,
        'title': 'A画面設計',
        'due_date': '2025/11/10 10:56',
        'tags_placeholder': 'タグをすべて表示',
    }
    
    context = {
        'page_title': 'タスクの譲渡',
        'task': task_data,
    }
    return render(request, 'tasks/task_transfer.html', context)

def login_page(request):
    """
    ログイン画面の表示と認証処理
    """
    # 既にログイン済みの場合はトップページにリダイレクト
    # if request.user.is_authenticated:
    #     return redirect('top_page')

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            employee_id = form.cleaned_data['employee_id']
            password = form.cleaned_data['password']
            
            # Djangoの認証機能を使用
            # usernameフィールドに社員番号を渡す
            user = authenticate(request, username=employee_id, password=password)
            
            if user is not None:
                # 認証成功
                login(request, user)
                # ログイン後のリダイレクト先 (例: トップページ)
                return redirect('top_page')
            else:
                # 認証失敗
                messages.error(request, 'ログイン情報が間違っています。忘れた場合は「パスワードをお忘れの方はこちら>>>」をご利用ください')
    else:
        # GETリクエストの場合、空のフォームを表示
        form = LoginForm()

    context = {
        'form': form
    }
    return render(request, 'accounts/login.html', context)

# ログアウト処理
def account_logout_view_page(request):
    logout(request)
    # ログアウト成功画面へリダイレクト
    return redirect('logout_success') 

# ログアウト成功画面表示
def account_logout_success_page(request):
    return render(request, 'accounts/account_logout_success.html')

def initial_login_page(request):
    """
    1. 初回ログイン画面を表示するビュー
    """
    # 実際にはここで認証処理を行いますが、今回は単純にテンプレートを表示します。
    # もしPOSTリクエストでID/Passが送られてきたら認証し、成功したら次のページへリダイレクトします。
    if request.method == 'POST':
        # employee_id = request.POST.get('employee_id')
        # password = request.POST.get('password')
        # user = authenticate(username=employee_id, password=password)
        # if user is not None and user.profile.is_first_login:
        #     login(request, user)
        #     return redirect('profile_registration_page')
        # else:
        #     # エラーメッセージなどを追加
        #     pass
        
        # 今回は画面遷移のデモとして、GETリクエストで次の画面に遷移させているので
        # ここでの処理はシンプルにします。
        pass
        
    return render(request, 'newemployee/initial_login.html')


def profile_registration_page(request):
    """
    2. プロフィール登録画面を表示するビュー
    """
    # ログインしていないユーザーはアクセスできないようにする等の制御をここに書きます。
    # @login_required デコレータを使うのが一般的です。
    return render(request, 'newemployee/profile_registration.html')

def process_registration(request):
    """
    3. プロフィール情報を受け取り、DBに保存するビュー
    """
    if request.method == 'POST':
        try:
            # ログインしているユーザーオブジェクトを取得
            # user = request.user 
            
            # (デモ用) 実際には↑を使いますが、ここでは仮のユーザーを取得します
            user, created = User.objects.get_or_create(username="testuser_01")
            
            # POSTデータから情報を取得
            user.last_name = request.POST.get('last_name')
            user.first_name = request.POST.get('first_name')
            user.email = request.POST.get('email')
            
            # Userモデルにない追加情報は、関連するProfileモデルなどに保存します
            # (例: user.profile.last_name_kana = request.POST.get('last_name_kana'))
            
            # ここで取得した他の情報（カナ氏名、生年月日、電話番号など）も
            # 同様にモデルにセットしていきます。
            
            # データを保存
            user.save()
            
            # (例: user.profile.save())
            
            # is_first_login フラグを False に更新して、次回以降このページに来ないようにする
            # user.profile.is_first_login = False
            # user.profile.save()
            
            # 成功したことを示すJSONを返す
            return JsonResponse({'status': 'success', 'message': 'プロフィールが正常に登録されました。'})

        except Exception as e:
            # エラーが発生した場合
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

    # POST以外のメソッドでアクセスされた場合はエラーを返す
    return JsonResponse({'status': 'error', 'message': '無効なリクエストです。'}, status=405)

def password_reset_request_view(request):
    """パスワードリセット申請画面を表示するだけのビュー"""
    return render(request, 'accounts/password_reset_request.html')


def manager_dashboard_view(request):
    """上司のダッシュボード画面を表示するだけのビュー"""
    return render(request, 'tasks/manager_dashboard.html')

class CustomLoginView(LoginView):
    template_name = 'accounts/login.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # ここに「気の利いたワード」のリストを作ります
        quotes = [
            "今日の積み重ねが、未来の自分を楽にします。",
            "完璧を目指すより、まずは終わらせよう。",
            "休息も立派な仕事の一部です。",
            "Ctrl + S はこまめにね。",
            "困ったときは、周りを頼ってもいいんです。",
            "焦らず、一歩ずつ進みましょう。",
            "今日のあなたは、昨日より賢くなっている。",
            "タスクの完了は、心の完了。",
            "「忙しい」を「充実している」と言い換えてみる。",
            "とりあえず、コーヒーでも飲みませんか？",
        ]
        
        # ランダムに1つ選んでテンプレートに渡す
        context['daily_quote'] = random.choice(quotes)
        return context
    
def my_tasks_view(request):
    # 画像の内容を再現するためのダミーデータ
    task_groups = {
        '今日': [
            {'title': '○○依頼のお願い', 'desc': '○○を作成してください', 'priority': '高', 'date': '2025/11/28'},
            {'title': '○○依頼のお願い', 'desc': '○○を作成してください', 'priority': '高', 'date': '2025/11/28'},
        ],
        '昨日': [
            {'title': '○○依頼のお願い', 'desc': '○○を作成してください', 'priority': '高', 'date': '2025/11/27'},
            {'title': '○○依頼のお願い', 'desc': '○○を作成してください', 'priority': '高', 'date': '2025/11/27'},
        ],
        '今週': [
            {'title': '○○依頼のお願い', 'desc': '○○を作成してください', 'priority': '高', 'date': '2025/11/27'},
            {'title': '○○依頼のお願い', 'desc': '○○を作成してください', 'priority': '高', 'date': '2025/11/27'},
        ]
    }

    context = {
        'task_groups': task_groups
    }
    
    # ↓ この return もインデントして関数の中に入れます
    return render(request, 'tasks/inbox.html', context)

@login_required
def admin_csv_import_page(request):
    """
    管理者用：CSV一括登録画面
    社員番号, メール, 姓, 名 の順で記載されたCSVを読み込む
    """
    # 管理者チェック (roleが設定されており、かつcodeが'admin'であるか)
    # ※ role が NULL の可能性も考慮して安全にアクセス
    if not request.user.role or request.user.role.code != 'admin':
        messages.error(request, '管理者権限が必要です。')
        return redirect('top_page')

    if request.method == 'POST':
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = request.FILES['file']
            
            # テキストモード変換
            try:
                decoded_file = csv_file.read().decode('utf-8-sig').splitlines()
            except UnicodeDecodeError:
                messages.error(request, 'ファイルの文字コードを読み取れませんでした(UTF-8推奨)。')
                return redirect('admin_csv_import_page')

            reader = csv.reader(decoded_file)
            
            success_count = 0
            error_count = 0
            
            # ★重要: ループの外で「一般社員」ロールを取得しておく (高速化)
            # もしマスタになければ、この場で作成してしまう (安全策)
            try:
                employee_role, _ = RoleMaster.objects.get_or_create(
                    code='employee', 
                    defaults={'name': '一般社員'}
                )
            except Exception as e:
                messages.error(request, f'ロールマスタの取得に失敗しました: {e}')
                return redirect('admin_csv_import_page')

            for row in reader:
                # CSV形式: [0]社員番号, [1]メール, [2]姓, [3]名
                if len(row) < 4:
                    continue
                
                emp_num = row[0].strip()
                email = row[1].strip()
                last_name = row[2].strip()
                first_name = row[3].strip()

                # ヘッダー行っぽいものが混ざっていたらスキップ
                if emp_num == '社員番号' or 'code' in emp_num.lower():
                    continue

                try:
                    # ユーザー作成 (employee_numberで判定)
                    user, created = User.objects.get_or_create(
                        employee_number=emp_num, 
                        defaults={
                            'email': email,
                            'last_name': last_name,
                            'first_name': first_name,
                            'is_active': True,
                            # ★ここで RoleMaster のオブジェクトをセット
                            'role': employee_role 
                        }
                    )
                    
                    if created:
                        # もしデフォルトでroleが入らなかった場合のための念押し保存
                        if not user.role:
                            user.role = employee_role
                            user.save()

                        # 招待リンク生成
                        token = default_token_generator.make_token(user)
                        uid = urlsafe_base64_encode(force_bytes(user.pk))
                        
                        domain = get_current_site(request).domain
                        protocol = 'https' if request.is_secure() else 'http'
                        
                        link = reverse('password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
                        full_url = f"{protocol}://{domain}{link}"

                        # メール送信
                        subject = "【プロジェクト管理システム】アカウント招待"
                        message = f"""
{last_name} {first_name} さん

プロジェクト管理システムのアカウントが発行されました。
以下のリンクからパスワードを設定し、利用を開始してください。

■パスワード設定URL
{full_url}
                        """
                        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [email])
                        success_count += 1
                    else:
                        # 既にユーザーがいる場合
                        print(f"Skipped: {emp_num} (Already exists)")

                except Exception as e:
                    print(f"Error importing {emp_num}: {e}")
                    error_count += 1

            if success_count > 0:
                messages.success(request, f'{success_count}件の招待メールを送信しました。')
            elif error_count > 0:
                messages.warning(request, '登録できたユーザーはありませんでした。エラーログを確認してください。')
            else:
                messages.info(request, 'CSVに有効なデータがありませんでした。')

            return redirect('admin_csv_import_page')
    else:
        form = CSVUploadForm()

    context = {
        'page_title': '社員一括登録 (CSV)',
        'form': form
    }
    return render(request, 'management/csv_import.html', context)

# ★1. プロフィール編集画面
@login_required
def profile_edit_page(request):
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'プロフィールを登録しました！ようこそ！')
            return redirect('top_page') # 登録後はトップページへ
    else:
        form = ProfileEditForm(instance=request.user)
    
    context = {
        'page_title': 'プロフィール登録',
        'form': form
    }
    return render(request, 'accounts/profile_edit.html', context)


# ★2. パスワード設定完了後に自動ログイン＆リダイレクトするビュー
class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'accounts/password_set.html'
    
    def form_valid(self, form):
        # パスワードを保存
        user = form.save()
        
        # ★ここで自動的にログインさせる
        login(self.request, user, backend='django.contrib.auth.backends.ModelBackend')
        
        # プロフィール登録画面へリダイレクト
        return redirect('profile_edit_page')
    
    # =========================
# 一覧（公開中のみ）
# =========================
@login_required
def manual_list_view(request):
    manuals = Manual.objects.filter(
        status__code='approved',
        is_deleted=False
    )

    return render(request, 'manual/list.html', {
        'manuals': manuals
    })


# =========================
# 投稿
# =========================
@login_required
def manual_create_view(request):
    if request.method == 'POST':
        form = ManualCreateForm(request.POST, request.FILES)
        if form.is_valid():
            manual = form.save(commit=False)
            manual.created_by = request.user

            # manager以上なら即公開
            if request.user.role.code in ['admin', 'manager']:
                manual.status = ManualStatusMaster.objects.get(code='approved')
                manual.approved_at = timezone.now()
                manual.approved_by = request.user
            else:
                manual.status = ManualStatusMaster.objects.get(code='pending')

            manual.save()
            form.save_m2m()
            return redirect('manual_list')
    else:
        form = ManualCreateForm()

    return render(request, 'manual/create.html', {
        'form': form
    })


# =========================
# 承認待ち一覧（manager以上）
# =========================
@login_required
def manual_pending_list_view(request):
    if request.user.role.code not in ['admin', 'manager']:
        return redirect('manual_list')

    manuals = Manual.objects.filter(
        status__code='pending',
        is_deleted=False
    )

    return render(request, 'manual/pending_list.html', {
        'manuals': manuals
    })


# =========================
# 詳細
# =========================
@login_required
def manual_detail_view(request, pk):
    manual = get_object_or_404(
        Manual,
        pk=pk,
        is_deleted=False
    )

    return render(request, 'manual/manual_detail.html', {
        'manual': manual
    })

# =========================
# 完了タスク一覧画面
# =========================
@login_required
def completed_task_list_view(request):
    """
    完了したタスクを一覧表示する（2列カード形式）
    """
    # ステータスコードが 'completed' のタスクを取得
    # モデルの構成に合わせて Task.objects.filter を実行
    completed_tasks = Task.objects.filter(
        status__code='completed'
    ).order_by('-id') 

    return render(request, 'tasks/completed_task_list.html', {
        'page_title': '完了タスク一覧',
        'completed_tasks': completed_tasks,
    })