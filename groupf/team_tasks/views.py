# groupf/tasks/views.py
from django.shortcuts import render, redirect ,get_object_or_404
from django.contrib.auth import logout # logout関数をインポート
from django.contrib import messages # メッセージフレームワークをインポート
from django.conf import settings # settings.pyからAPIキーを読み込む
from django.shortcuts import render, redirect, get_object_or_404 # get_object_or_404をインポート
from .models import Task, Tag,TaskStatusMaster, RoleMaster # Manual
import google.generativeai as genai # Gemini SDKをインポート
from django.contrib.auth.models import User # Userモデルをインポート

from .forms import TaskRegisterForm # 作成したフォームをインポート
from .models import Task, Tag # TaskとTagモデルをインポート
from datetime import datetime # 日付/時刻の操作に必要 (必要に応じて)

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth import logout
from django.contrib import messages
from django.conf import settings
from .models import Task, Tag, Manual
import google.generativeai as genai
from django.contrib.auth.models import User
import json
from .forms import TaskRegisterForm
from datetime import datetime
from django.contrib.auth.decorators import login_required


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

def top_page(request):
    """
    トップページを表示するビュー
    """
    context = {}
    return render(request, 'index.html', context)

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
def task_assign_page(request):
    context = {
        'page_title': 'タスク割り当て'
    }
    return render(request, 'tasks/task_assign.html', context)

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

def account_login_view_page(request):
    return render(request, 'accounts/login.html')
def manual_list(request):
    context = {} 
    return render(request, 'manual/manual_list.html', context)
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