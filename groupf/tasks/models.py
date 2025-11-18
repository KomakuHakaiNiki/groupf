from django.db import models
from django.contrib.auth.models import User # Djangoの標準ユーザーモデルをインポート

# ==============================================================================
# Tagモデルの定義
# ==============================================================================
class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name="タグ名")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "タグ"
        verbose_name_plural = "タグ"
        ordering = ['name'] # タグ名をアルファベット順で並び替える

# ==============================================================================
# Taskモデルの定義
# ==============================================================================
class Task(models.Model):
    # --- フィールド定義 ---
    title = models.CharField(max_length=200, verbose_name="タスク名")
    due_date = models.DateTimeField(verbose_name="期限")
    tags = models.ManyToManyField(Tag, blank=True, related_name='tasks', verbose_name="タグ")
    
    STATUS_CHOICES = [
        ('unstarted', '未着手'),
        ('in_progress', '取り掛かり中'),
        ('pending_review', '確認待ち'),
        ('completed', '完了'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unstarted', verbose_name="タスク状態")
    completed_users = models.ManyToManyField(User, related_name='completed_tasks', blank=True, verbose_name="完了とした人")
    assigned_users = models.ManyToManyField(User, related_name='assigned_tasks', blank=True, verbose_name="取り掛かり中の人")
    notes = models.TextField(blank=True, verbose_name="タスク備考欄")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="作成日時")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新日時")

    # --- メソッド定義 ---
    def __str__(self):
        return self.title

    # --- Metaクラス (モデルの追加情報) ---
    class Meta:
        verbose_name = "タスク"
        verbose_name_plural = "タスク"
        ordering = ['due_date', 'status'] # 期限が近い順、状態順で並び替え

# ==============================================================================
# Manualモデルの定義
# ==============================================================================
class Manual(models.Model):
    # --- フィールド定義 ---
    title = models.CharField("マニュアル名", max_length=200)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="作成者")
    content = models.TextField("内容", blank=True, null=True)
    created_at = models.DateTimeField("作成日", auto_now_add=True)

    # --- メソッド定義 ---
    def __str__(self):
        return self.title

    # --- Metaクラス (モデルの追加情報) ---
    class Meta:
        verbose_name = "マニュアル"
        verbose_name_plural = "マニュアル"
        ordering = ['-created_at'] # 作成日が新しい順に並び替え

    # (from django.db import models, from django.contrib.auth.models import User は既にあるはず)

# ... Task, Manual モデルの定義の下に追記 ...

class UserProfile(models.Model):
    # Django標準のUserモデルと1対1で紐付ける
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile', primary_key=True)

    # 画像に表示されている項目をフィールドとして定義
    age_group = models.CharField("年代", max_length=10, blank=True)
    gender = models.CharField("性別", max_length=10, blank=True)
    current_task = models.CharField("現在の担当業務", max_length=200, blank=True)
    
    strengths = models.TextField("得意分野", blank=True)
    weaknesses = models.TextField("苦手分野", blank=True)
    ideal_boss = models.TextField("理想の上司像", blank=True)
    motivation = models.TextField("モチベーション", blank=True)
    communication_frequency = models.TextField("推奨CM頻度", blank=True)
    growth_support = models.TextField("成長支援", blank=True)
    
    boss_memo = models.TextField("上司メモ", blank=True) # 上司が書き込むメモ欄

    def __str__(self):
        return f"{self.user.username}のプロフィール"

    class Meta:
        verbose_name = "ユーザープロフィール"
        verbose_name_plural = "ユーザープロフィール"