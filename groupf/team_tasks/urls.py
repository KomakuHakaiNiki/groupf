from django.urls import path
from . import views
from django.contrib.auth import views as auth_views # 追加
from team_tasks.views import CustomLoginView

#app_name = 'tasks'

urlpatterns = [
    # ルートURL ('/') へのアクセスをviews.top_page関数に紐付ける
    path('', views.top_page, name='top_page'),

    # タスク割り当て画面
    path('task-assign/', views.task_assign_page, name='task_assign_page'),
    # API
    path('api/search-tasks/', views.api_search_tasks, name='api_search_tasks'),
    path('api/recommend-users/', views.api_recommend_users, name='api_recommend_users'),
    path('api/execute-assignment/', views.api_execute_assignment, name='api_execute_assignment'),

    path('task_board/', views.task_board, name='task_board'),
    path('task_register/', views.task_register, name='task_register'),
    path('management/', views.management_support_page, name='management_support_page'),
    path('task-assign/', views.task_assign_page, name='task_assign_page'),

    # タスクボード表示
    path('task-board/', views.task_board_page, name='task_board_page'),
    # ★追加: タスクを自分に割り当てて着手中にする処理
    path('task/<int:task_id>/assign/', views.assign_task_to_self, name='assign_task_to_self'),
    # ★追加: タスク完了処理（個人）
    path('task/<int:task_id>/complete/', views.complete_task_by_user, name='complete_task_by_user'),
    
    path('task-register/', views.task_register_page, name='task_register_page'),
    path('task-guide/', views.task_guide_page, name='task_guide_page'),
    path('account/create/', views.account_create_page, name='account_create_page'),
    path('account/create/success/', views.account_create_success_page, name='account_create_success_page'),
    path('account/', views.account_management_page, name='account_management_page'),
    path('accounts/', views.account_list_page, name='account_list_page'),
    path('accounts/profile/', views.account_detail_page, name='account_detail_page'),

    # ★追加: ログインログアウト機能
    # template_name で先ほど作ったHTMLを指定します
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', views.account_logout_view_page, name='account_logout_view_page'),
    path('logout/success/', views.account_logout_success_page, name='logout_success'),

    path('manuals/', views.manual_list, name='manual_list'),
    path('interview-request/', views.interview_request_page, name='interview_request_page'),
    path('interview-advice/', views.interview_advice_menu_page, name='interview_advice_menu_page'),
    path('manuals/approval/', views.manual_approval_list, name='manual_approval_list'), 
    path('manuals/create/', views.manual_create_view, name='manual_create_view'),
    path('manuals/detail/<int:pk>/', views.manual_detail, name='manual_detail'),
    
    # interview-request は重複していたので片方をコメントアウト
    # path('interview-request/', views.interview_request_page, name='interview_request_page'),
    
    # 画面2: 削除対象を選ぶマニュアル一覧ページのURL
    path('manuals/delete/select/', views.manual_delete_select_list, name='manual_delete_select_list'),
    
    # 画面3: 削除前の詳細確認ページのURL
    # manuals/delete/preview/ は重複していたので片方をコメントアウト
    path('manuals/delete/preview/<int:pk>/', views.manual_delete_preview, name='manual_delete_preview'),
    
    # 画面4: 最終確認と削除実行ページのURL
    path('manuals/delete/execute/<int:pk>/', views.manual_delete_execute, name='manual_delete_execute'),
    path('profile/<int:pk>/', views.user_profile_detail, name='user_profile_detail'),
    path('member-list/', views.member_list_view, name='member_list'),
    
    # MYタスク関連のURL
    path('my-tasks/', views.my_tasks_page, name='my_tasks_page'),
    path('my-tasks/<int:task_id>/transfer/', views.task_transfer_page, name='task_transfer_page'),

    # 1. 初回ログイン画面
    path('initial-login/', views.initial_login_page, name='initial_login_page'),

    # 2. プロフィール登録画面
    path('register-profile/', views.profile_registration_page, name='profile_registration_page'),

    # 3. プロフィール登録処理（フォームの送信先）
    path('process-registration/', views.process_registration, name='process_registration'),

    # パスワードリセット申請画面を表示するためのURL
    path('password-reset/request/', views.password_reset_request_view, name='password_reset_request'),

    # 上司のダッシュボード画面を表示するためのURL
    path('manager/dashboard/', views.manager_dashboard_view, name='manager_dashboard'),
    path('inbox/', views.my_tasks_view, name='inbox'),


    path('management/csv-import/', views.admin_csv_import_page, name='admin_csv_import_page'),  
    
    # ★修正: Django標準のビューではなく、自作した 'views.CustomPasswordResetConfirmView' を使う
    path('reset/<uidb64>/<token>/', 
         views.CustomPasswordResetConfirmView.as_view(), 
         name='password_reset_confirm'),

    # ★追加: プロフィール登録画面
    path('accounts/profile-edit/', views.profile_edit_page, name='profile_edit_page'),

    path('manuals/favorite/<int:pk>/', views.toggle_manual_favorite, name='toggle_manual_favorite'),
    path('manuals/', views.manual_list_view, name='manual_list'),
    path('manuals/create/', views.manual_create_view, name='manual_create_view'),
    path('manuals/pending/', views.manual_pending_list_view, name='manual_pending_list'),
    path('manuals/<int:pk>/', views.manual_detail_view, name='manual_detail'),
    path('completed-tasks/', views.completed_task_list_view, name='completed_task_list'),
]