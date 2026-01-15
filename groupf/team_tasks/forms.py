from django import forms
from django.contrib.auth import get_user_model
from .models import Task, Tag # TaskモデルとTagモデルをインポート
from .models import Manual

User = get_user_model()

# ==========================================
# 1. CSVアップロード用フォーム (変更なし)
# ==========================================
class CSVUploadForm(forms.Form):
    file = forms.FileField(label='CSVファイル (列順: 社員番号, メール, 姓, 名)')


# ==========================================
# 2. プロフィール編集用フォーム
# ==========================================
class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        # models.py の定義に合わせてフィールドを指定
        fields = [
            'last_name', 'first_name', 
            'last_name_kana', 'first_name_kana', 
            'email',
            'department', 'phone_number', 'avatar'
        ]
        labels = {
            'last_name': '姓',
            'first_name': '名',
            'last_name_kana': '姓（カナ）',
            'first_name_kana': '名（カナ）',
            'department': '所属グループ', # ForeignKeyなのでプルダウンになります
            'email': 'メールアドレス',
            'phone_number': '電話番号',
            'avatar': 'アイコン画像',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 所属グループのプルダウンで「---------」という表示を「選択してください」に変える
        self.fields['department'].empty_label = "所属グループを選択してください"
        
        # Bootstrapのデザインを適用
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


class TaskRegisterForm(forms.ModelForm):
    # due_date フィールドを DateTimeInput ウィジェットでオーバーライド
    # HTML5のdatetime-local形式を使うことで、ブラウザ標準の日時ピッカーを期待する
    due_date = forms.DateTimeField(
        label="期限",
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        input_formats=['%Y-%m-%dT%H:%M'], # HTML5のdatetime-local形式に対応
        help_text="タスクの完了期限を入力してください。カレンダーと時計アイコンから選択できます。"
    )

    class Meta:
        model = Task
        fields = ['title', 'due_date', 'notes'] # フォームで入力させるフィールドを指定

        labels = {
            'title': 'タスク名',
            'notes': 'タスク備考欄',
        }
        
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': '例: 議事録の作成', 'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'rows': 4, 'placeholder': 'タスクの詳細や補足事項を入力してください', 'class': 'form-control'}),
            # due_date は上でオーバーライドしているのでここには記述しない
        }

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
        # 例: 過去の日付を設定できないようにするバリデーション
        # if due_date < timezone.now():
        #     raise forms.ValidationError("期限は未来の日付を設定してください。")
        return due_date

# ★★★ ここからログインフォームを追記 ★★★
class LoginForm(forms.Form):
    employee_id = forms.CharField(
        label='社員番号',
        max_length=100,
        widget=forms.TextInput(attrs={'placeholder': '社員番号を入力'})
    )
    password = forms.CharField(
        label='パスワード',
        # ↓↓↓ この widget の指定を追加 ↓↓↓
        widget=forms.PasswordInput(attrs={'placeholder': 'パスワードを入力'})
    )

class ManualCreateForm(forms.ModelForm):

    class Meta:
        model = Manual
        fields = ['title', 'description', 'file']

