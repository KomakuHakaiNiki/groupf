from django.shortcuts import render, redirect ,get_object_or_404
from django.contrib.auth import logout # logout関数をインポート
from django.contrib import messages # メッセージフレームワークをインポート
from django.conf import settings # settings.pyからAPIキーを読み込む
from django.shortcuts import render, redirect, get_object_or_404 # get_object_or_404をインポート
from .models import Task, Tag, Manual
import google.generativeai as genai # Gemini SDKをインポート
from django.contrib.auth.models import User # Userモデルをインポート
import json # ★★★ JSONを扱うためにインポートを追加 ★★★

from .forms import TaskRegisterForm # 作成したフォームをインポート
from .models import Task, Tag # TaskとTagモデルをインポート
from datetime import datetime # 日付/時刻の操作に必要 (必要に応じて)
from django.contrib.auth.decorators import login_required


def top_page(request):
    """
    トップページを表示するビュー
    """
    # 将来的にここでデータベースからタスク情報を取得し、context経由でテンプレートに渡します。
    context = {}
    return render(request, 'index.html', context)

def task_assign(request):
    """
    タスク割り当てページを表示するビュー
    """
    context = {}
    return render(request, 'tasks/task_assign.html', context)

def task_board(request):
    """
    タスク一覧ページを表示するビュー
    """
    context = {}
    return render(request, 'tasks/task_board.html', context)

def task_register(request):
    """
    タスク登録ページを表示するビュー
    """
    context = {}
    return render(request, 'tasks/task_register.html', context)
def management_support_page(request):
    """
    マネジメント支援ページを表示するビュー
    """
    # ★★★ こちらにも、ヘッダー用のタイトルを渡します ★★★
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
    タスクボードを表示するビュー
    ステータスごとにタスクを分けてテンプレートに渡す
    """
    tasks = Task.objects.all().prefetch_related('assigned_users', 'tags') # パフォーマンス対策

    context = {
        'page_title': 'タスクボード',
        # filterを使ってステータスごとにリストを作成
        'tasks_unstarted': tasks.filter(status='unstarted'),
        'tasks_in_progress': tasks.filter(status='in_progress'),
        'tasks_pending': tasks.filter(status='pending_review'),
        'tasks_completed': tasks.filter(status='completed'),
    }
    return render(request, 'tasks/task_board.html', context)

@login_required # ログインしていないと実行できないようにする
def assign_task_to_self(request, task_id):
    """
    タスクを自分に割り当てて、ステータスを「着手中」に変更する
    """
    task = get_object_or_404(Task, id=task_id)
    
    # 1. 自分を担当者に追加 (ManyToMany)
    # "案B" なので、既に誰かいても自分を追加します
    task.assigned_users.add(request.user)
    
    # 2. ステータスを「着手中」に変更
    if task.status == 'unstarted':
        task.status = 'in_progress'
    
    task.save()
    
    messages.success(request, f'タスク「{task.title}」に着手しました！')
    return redirect('task_board_page') # "案A" リロードしてボードに戻る



@login_required
def complete_task_by_user(request, task_id):
    """
    ユーザーが自分の分のタスクを完了とする処理
    全員が完了したら、ステータスを「確認待ち」にする
    """
    task = get_object_or_404(Task, id=task_id)
    
    # 1. 担当者でなければ無視
    if request.user not in task.assigned_users.all():
        messages.error(request, 'あなたはこのタスクの担当者ではありません。')
        return redirect('task_board_page')

    # 2. 自分を「完了した人リスト」に追加
    task.completed_users.add(request.user)
    
    # 3. 全員が完了したかチェック
    # 「担当者セット」と「完了者セット」を比較
    assigned_set = set(task.assigned_users.all())
    completed_set = set(task.completed_users.all())
    
    # 担当者全員が完了者リストに含まれているか (assigned_set が completed_set の部分集合か)
    if assigned_set.issubset(completed_set):
        task.status = 'pending_review' # ステータスを「確認待ち」へ
        msg = f'タスク「{task.title}」は全員の作業が完了し、確認待ちになりました！'
    else:
        # まだ終わっていない人がいる場合
        remaining = len(assigned_set) - len(completed_set.intersection(assigned_set))
        msg = f'タスク「{task.title}」のあなたの作業を完了しました。（他 {remaining} 名の完了待ち）'

    task.save()
    messages.success(request, msg)
    
    return redirect('task_board_page')

def task_register_page(request):
    """
    タスク登録ページを表示・処理するビュー
    """
    if request.method == 'POST':
        form = TaskRegisterForm(request.POST)
        if form.is_valid():
            # フォームデータを保存するが、commit=FalseでDBにはまだ保存しない
            task = form.save(commit=False)
            
            # --- Geminiでタグ生成 ---
            task_title = task.title
            generated_tags_str = generate_tags_with_gemini(task_title) # Geminiからタグ文字列を取得
            
            # 生成されたタグ文字列を個別のタグ名に分割
            # 例: "#議事録 #難易度中" -> ["議事録", "難易度中"]
            tag_names = [name.strip().lstrip('#') for name in generated_tags_str.split() if name.strip().startswith('#')]
            
            task.save() # Taskインスタンスを先に保存してpkを確定させる (ManyToManyのため)

            # --- Tagモデルとの連携 ---
            for tag_name in tag_names:
                # 既存のタグがあれば取得、なければ新規作成
                tag, created = Tag.objects.get_or_create(name=tag_name)
                task.tags.add(tag) # タスクにタグを追加 (ManyToManyFieldの操作)

            # デフォルトで「未着手」を設定 (Modelでdefault='unstarted'済みなので不要かもしれないが明示的に)
            task.status = 'unstarted' 
            # assigned_users はblank=Trueなので、登録時は空のまま

            task.save() # 最終的な変更を保存

            messages.success(request, 'タスクの登録が完了しました！') # 成功メッセージ
            return redirect('task_register_page') # 登録後、同じページにリダイレクトしてフォームをクリア

        else:
            # バリデーションエラーがある場合
            # form.errors が自動的にテンプレートに渡される
            messages.error(request, '入力内容にエラーがあります。ご確認ください。') # エラーメッセージ

    else:
        # GETリクエストの場合、空のフォームを表示
        form = TaskRegisterForm()

    context = {
        'page_title': 'タスク登録',
        'form': form,
    }
    return render(request, 'tasks/task_register.html', context)


def task_guide_page(request):
    context = {
        'page_title': 'タスクガイド'
    }
    return render(request, 'tasks/task_guide.html', context)

def account_create_page(request):
    """
    アカウント作成フォームの表示と処理
    """
    if request.method == 'POST':

        # ここでは一旦、成功ページにリダイレクトします。
        return redirect('tasks:account_create_success')
    
    return render(request, 'accounts/account_create.html')

def account_create_success_page(request):
    """
    アカウント作成成功画面の表示
    """
    return render(request, 'accounts/account_create_success.html')
def account_management_page(request):
    context = {
        'page_title': 'アカウント管理'
    }
    return render(request, 'accounts/account_management.html', context)

def account_list_page(request):
    """
    アカウント閲覧画面を表示
    """
    # 将来的にはここで
    # users = User.objects.all() のようにデータを取得し、
    # context = {'users': users} としてテンプレートに渡します。
    
    return render(request, 'accounts/account_list.html')

def account_detail_page(request):
    """
    ログイン中のユーザー自身のアカウント詳細画面を表示
    """
    # 将来的には request.user からユーザー情報を取得してテンプレートに渡します
    # context = {'user': request.user}
    return render(request, 'accounts/account_detail.html')

def account_logout_view_page(request):
    """
    ユーザーをログアウトさせ、ログアウト成功画面にリダイレクト
    """
    #logout(request) # Django標準のログアウト処理
    return redirect('logout_success') # ログアウト成功画面へリダイレクト　ここ適当

def account_logout_success_page(request):
    """
    ログアウト成功画面を表示
    """
    return render(request, 'accounts/account_logout_success.html')

# ログイン画面のビュー (仮)
def account_login_view_page(request):
    """
    ログイン画面を表示 (実際にはdjango.contrib.auth.views.LoginViewなどを使用)
    """
    return render(request, 'accounts/login.html') # login.htmlは別途作成が必要です
def manual_list(request):
    # 今後、ここでデータベースからマニュアル一覧を取得する処理などを書きます
    context = {} 
    return render(request, 'manual/manual_list.html', context)
def interview_request_page(request):
    context = {
        'page_title': '面談依頼'
    }
    return render(request, 'manual/interview_request.html', context)
def interview_advice_menu_page(request):
    context = {
        'page_title': '面談アドバイス'
    }
    return render(request, 'tasks/interview_advice_menu.html', context)

#--- ここからタスク登録関連 ---

#Gemini API の設定 (settings.py からキーを読み込む)
genai.configure(api_key=settings.GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash') # Gemini Pro モデルを使用

# タグ生成プロンプトの定義
TAG_GENERATION_PROMPT_TEMPLATE = """
以下のタスク名から、ハッシュタグ形式で20個以内の関連タグを生成してください。
タグには必ず #難易度 (高、中、低) のいずれか一つを含めてください。

例: 議事録の製作
出力: #議事録 #文章作成 #ドキュメント作成 #ビジネス文書 #情報整理 #効率化 #会議 #記録 #難易度中

タスク名: {task_title}
出力:
"""

def generate_tags_with_gemini(task_title):
    """
    Gemini APIを使用してタスク名からタグを生成する
    """
    try:
        prompt = TAG_GENERATION_PROMPT_TEMPLATE.format(task_title=task_title)
        response = model.generate_content(prompt)
        # 応答からテキストを抽出し、ハッシュタグ部分のみを整形
        generated_text = response.text.strip()
        
        # タグの整形 (ハッシュタグとスペースで区切り、重複を削除)
        # まず、応答テキストからタグ部分を抽出し、#で分割
        raw_tags = [tag.strip() for tag in generated_text.split('#') if tag.strip()]
        
        # 各タグの先頭に#を付け直し、重複を削除し、最大20個に制限
        processed_tags = []
        for tag in raw_tags:
            if not tag.startswith('#'):
                tag = '#' + tag
            if tag not in processed_tags:
                processed_tags.append(tag)
            if len(processed_tags) >= 20: # 最大20個
                break
        
        return " ".join(processed_tags) # スペース区切りで返す
        
    except Exception as e:
        print(f"Gemini API呼び出しエラー: {e}")
        # エラー時はデフォルトタグを返すか、エラーとして処理
        return "#エラー #タグ生成失敗 #難易度不明" # エラー時のフォールバック


# --- 既存のビュー関数は省略 ---


def manual_approval_list(request):
    unapproved_manuals = [
        {'name': '天才入部届', 'date': '2025/11/10', 'type': 'PDF'},
        {'name': '厳正猫飯指南', 'date': '2025/11/10', 'type': 'Excel'},
    ]
    context = {
        'unapproved_manuals': unapproved_manuals,
    }
    return render(request, 'manual/manual_approval.html', context)
def manual_create_view(request):

    if request.method == 'POST':
        uploaded_file = request.FILES.get('manual_file')
        description = request.POST.get('manual_description')
        return redirect('manual_list') # 'manual_list'はマニュアル一覧ページのURL名と仮定
    return render(request, 'manual/manual_create.html')

def manual_detail(request, pk):
    # URLのpkを使って、特定のマニュアルを1件取得
    # もし存在しないIDが指定された場合は404エラーを返す
    manual = get_object_or_404(Manual, pk=pk)
    
    context = {
        'manual': manual,
        'page_title': manual.title, # ヘッダー等で使う場合
    }
    return render(request, 'manual/manual_detail.html', context)
def manual_delete_select_list(request):
    # 検索機能は、必要であれば通常の manual_list ビューからコピーできます
    query = request.GET.get('q')
    if query:
        manuals = Manual.objects.filter(title__icontains=query)
    else:
        manuals = Manual.objects.all()
    
    context = {
        'manuals': manuals,
    }
    return render(request, 'manual/manual_delete_select_list.html', context)

# 【画面3用ビュー】削除前の詳細確認
def manual_delete_preview(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    context = {
        'manual': manual
    }
    return render(request, 'manual/manual_delete_preview.html', context)

# 【画面4用ビュー】最終確認と削除実行
def manual_delete_execute(request, pk):
    manual = get_object_or_404(Manual, pk=pk)
    
    if request.method == 'POST':
        # フォームが送信されたら（最終確認で「削除」が押されたら）
        manual_title = manual.title # 削除前にタイトルを保存
        manual.delete()
        messages.success(request, f'マニュアル「{manual_title}」を削除しました。')
        return redirect('manual_delete_select_list') # 削除後は一覧ページに戻る
    
    # GETリクエストの場合（詳細確認から遷移してきた場合）は最終確認ページを表示
    context = {
        'manual': manual
    }
    return render(request, 'manual/manual_confirm_delete_final.html', context)
def user_profile_detail(request, pk):
    # URLのpkを使って、対象のユーザーを取得
    target_user = get_object_or_404(User, pk=pk)
    
    # ユーザーに紐づくプロフィールを取得。なければ作成する。
    profile, created = UserProfile.objects.get_or_create(user=target_user)

    if request.method == 'POST':
        # 上司メモのフォームが送信された場合
        memo_text = request.POST.get('boss_memo')
        profile.boss_memo = memo_text
        profile.save()
        messages.success(request, 'メモを保存しました。')
        # 同じページにリダイレクトして、多重投稿を防ぐ
        return redirect('user_profile_detail', pk=target_user.pk)

    context = {
        'target_user': target_user,
        'profile': profile,
    }
    return render(request, 'tasks/user_profile_detail.html', context)
def member_list_view(request):
    """
    メンバー（部下）の一覧を表示するビュー
    """
    # ここでは、ログインしている上司以外の全ユーザーを「メンバー」として取得します。
    # より高度な実装では、自分に紐づく部下のみをフィルタリングします。
    members = User.objects.exclude(pk=request.user.pk).order_by('last_name', 'first_name')
    
    context = {
        'members': members,
        'page_title': 'メンバー一覧'
    }
    return render(request, 'tasks/member_list.html', context)
    

# ★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★
# ★★★ ここから、新しく作成・修正したビュー関数 ★★★
# ★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★★

@login_required
def my_tasks_page(request):
    """
    ログインユーザー自身のタスク一覧（MYタスク）を新しいレイアウトで表示するビュー
    タブ（今後のタスク、期限を超過、完了）の切り替えに対応
    """
    active_tab = request.GET.get('tab', 'upcoming')

    # ダミーデータ
    upcoming_tasks = {
        "10月31日 期限：7日前": [
            {'id': 101, 'title': 'タスク１', 'due_date_full': '10月31日 23:59', 'department': '〇〇部'},
            {'id': 102, 'title': 'タスク２', 'due_date_full': '10月31日 23:59', 'department': '〇〇部'},
            {'id': 103, 'title': 'タスク３', 'due_date_full': '10月31日 23:59', 'department': '〇〇部'},
        ],
        "11月5日 期限：12日前": [
            {'id': 104, 'title': '企画書レビュー', 'due_date_full': '11月5日 18:00', 'department': '企画部'},
        ]
    }
    overdue_tasks = {
        "10月20日 期限：4日超過": [
            {'id': 201, 'title': '週報の提出', 'due_date_full': '10月20日 17:00', 'department': '営業部'},
        ]
    }
    completed_tasks = {
        "10月15日完了": [
            {'id': 301, 'title': '経費精算', 'due_date_full': '10月15日 23:59', 'department': '経理部'},
        ]
    }

    if active_tab == 'overdue':
        tasks_to_display = overdue_tasks
    elif active_tab == 'completed':
        tasks_to_display = completed_tasks
    else:
        tasks_to_display = upcoming_tasks

    context = {
        'page_title': 'MYタスク',
        'tasks_to_display': tasks_to_display,
        'active_tab': active_tab,
    }
    return render(request, 'tasks/my_tasks.html', context)


@login_required
def my_task_detail_page(request, task_id):
    """
    個別のタスク詳細を表示するビュー (JavaScriptで描画)
    """
    # ダミーのタスクデータをPythonの辞書として作成
    task_data = {
        'id': task_id,
        'title': 'A画面設計',
        'due_date': '2025/11/27',
        'assignee': '金子ケビン',
        'description': 'ログイン画面の設計です',
        'manual': '画面設計の極意',
    }
    
    context = {
        'page_title': task_data['title'],
        # テンプレートのjson_scriptタグで安全に使うために辞書をJSON文字列に変換
        'task_data_json': json.dumps(task_data)
    }
    return render(request, 'tasks/my_task_detail.html', context)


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