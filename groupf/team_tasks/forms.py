from django import forms
from django.contrib.auth import get_user_model
from .models import Task, Tag, TaskStatusMaster # 必要なモデルをインポート

User = get_user_model()

# ==========================================
# 1. CSVアップロード用 (変更なし)
# ==========================================
class CSVUploadForm(forms.Form):
    file = forms.FileField(label='CSVファイル (列順: 社員番号, メール, 姓, 名)')


# ==========================================
# 2. ★追加: プロフィール登録用
#    (これが無いと views.py でエラーになります)
# ==========================================
class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            'last_name', 'first_name', 
            'last_name_kana', 'first_name_kana', 
            'department', 'phone_number', 'avatar'
        ]
        labels = {
            'last_name': '姓',
            'first_name': '名',
            'last_name_kana': '姓（カナ）',
            'first_name_kana': '名（カナ）',
            'department': '所属グループ',
            'phone_number': '電話番号',
            'avatar': 'アイコン画像',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 所属グループのプルダウン調整
        self.fields['department'].empty_label = "所属グループを選択してください"
        # デザイン適用
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


# ==========================================
# 3. タスク登録用 (機能を拡張)
# ==========================================
class TaskRegisterForm(forms.ModelForm):
    # ★追加: タグを複数選択できるようにする
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple, # チェックボックスで表示
        label="関連タグ"
    )

    # ★追加: 担当者を選べるようにする
    assigned_users = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(is_active=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="担当者"
    )

    # 既存の nice な日時入力はそのまま維持
    due_date = forms.DateTimeField(
        label="期限",
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
        input_formats=['%Y-%m-%dT%H:%M'],
        help_text="カレンダーアイコンから選択できます。"
    )

    class Meta:
        model = Task
        # status, assigned_users, tags を追加
        fields = ['title', 'due_date', 'status', 'assigned_users', 'tags', 'notes'] 

        labels = {
            'title': 'タスク名',
            'status': '状態',
            'notes': 'タスク備考欄',
        }
        
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': '例: 議事録の作成', 'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'rows': 4, 'placeholder': '詳細を入力', 'class': 'form-control'}),
            # status はプルダウン(Select)になる
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # ステータスの選択肢をマスタから取得
        self.fields['status'].queryset = TaskStatusMaster.objects.all().order_by('order')
        self.fields['status'].empty_label = None # 空選択不可

    # あなたが書いたバリデーションはそのまま残します（素晴らしいです！）
    def clean_title(self):
        title = self.cleaned_data.get('title')
        if not title:
            raise forms.ValidationError("タスク名は必須です。")
        if len(title) < 3:
            raise forms.ValidationError("タスク名は3文字以上で入力してください。")
        return title

    def clean_due_date(self):
        due_date = self.cleaned_data.get('due_date')
        if not due_date:
            raise forms.ValidationError("期限は必須です。")
        return due_date


# ==========================================
# 4. ログインフォーム (変更なし)
# ==========================================
class LoginForm(forms.Form):
    employee_id = forms.CharField(
        label='社員番号',
        max_length=100,
        widget=forms.TextInput(attrs={'placeholder': '社員番号を入力', 'class': 'form-control'})
    )
    password = forms.CharField(
        label='パスワード',
        widget=forms.PasswordInput(attrs={'placeholder': 'パスワードを入力', 'class': 'form-control'})
    )