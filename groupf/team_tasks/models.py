from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone

# ==========================================
# 1. カスタムユーザーマネージャー
# ==========================================
class CustomUserManager(BaseUserManager):
    def create_user(self, employee_number, email, password=None, **extra_fields):
        if not employee_number:
            raise ValueError('社員番号は必須です')
        email = self.normalize_email(email)
        user = self.model(employee_number=employee_number, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, employee_number, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'admin') # 管理者権限

        return self.create_user(employee_number, email, password, **extra_fields)


# ==========================================
# 2. カスタムユーザーモデル
# ==========================================
class User(AbstractBaseUser, PermissionsMixin):
    """
    社員番号でログインするカスタムユーザーモデル
    """
    ROLE_CHOICES = [
        ('admin', '管理者'),       # 全機能OK
        ('manager', 'マネージャー'), # 部下の管理OK
        ('employee', '一般社員'),    # 自分のタスクのみ
    ]

    # 社員番号 (ログインIDとして使用)
    employee_number = models.CharField(max_length=20, unique=True, verbose_name="社員番号", help_text="例: 000-000-000")
    
    # 基本情報
    last_name = models.CharField(max_length=50, verbose_name="姓")
    first_name = models.CharField(max_length=50, verbose_name="名")
    last_name_kana = models.CharField(max_length=50, verbose_name="セイ")
    first_name_kana = models.CharField(max_length=50, verbose_name="メイ")
    email = models.EmailField(unique=True, verbose_name="メールアドレス")
    phone_number = models.CharField(max_length=15, blank=True, null=True, verbose_name="電話番号")
    
    # 役割・権限
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='employee', verbose_name="権限")
    
    # 日付情報
    birth_date = models.DateField(null=True, blank=True, verbose_name="生年月日")
    hire_date = models.DateField(null=True, blank=True, verbose_name="入社日")
    date_joined = models.DateTimeField(default=timezone.now, verbose_name="登録日")

    # システム管理用フィールド
    is_active = models.BooleanField(default=True, verbose_name="有効")
    is_staff = models.BooleanField(default=False, verbose_name="管理サイトアクセス権限")

    objects = CustomUserManager()

    USERNAME_FIELD = 'employee_number'
    REQUIRED_FIELDS = ['email', 'last_name', 'first_name']

    class Meta:
        verbose_name = "ユーザー"
        verbose_name_plural = "ユーザー"

    def __str__(self):
        return f"{self.last_name} {self.first_name} ({self.employee_number})"

    # 動的に得意タグを取得するメソッド
    def get_completed_tags(self):
        # 自分が完了に関わったタスクからタグを取得
        return Tag.objects.filter(tasks__completed_users=self).distinct()


# ==========================================
# 3. Tagモデル
# ==========================================
class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name="タグ名")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "タグ"
        verbose_name_plural = "タグ"
        ordering = ['name']


# ==========================================
# 4. Taskモデル
# ==========================================
class Task(models.Model):
    title = models.CharField(max_length=200, verbose_name="タスク名")
    due_date = models.DateTimeField(verbose_name="期限")
    
    # タグ (M2M)
    tags = models.ManyToManyField(Tag, blank=True, related_name='tasks', verbose_name="タグ")
    
    STATUS_CHOICES = [
        ('unstarted', '未着手'),
        ('in_progress', '取り掛かり中'),
        ('pending_review', '確認待ち'),
        ('completed', '完了'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unstarted', verbose_name="タスク状態")
    
    # 担当者 (M2M): アプリ名変更に伴い 'team_tasks.User' を指定
    assigned_users = models.ManyToManyField('team_tasks.User', related_name='assigned_tasks', blank=True, verbose_name="取り掛かり中の人")
    
    # 完了した人 (M2M)
    completed_users = models.ManyToManyField('team_tasks.User', related_name='completed_tasks', blank=True, verbose_name="完了とした人")

    notes = models.TextField(blank=True, verbose_name="タスク備考欄")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="作成日時")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新日時")

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "タスク"
        verbose_name_plural = "タスク"
        ordering = ['due_date', 'status']