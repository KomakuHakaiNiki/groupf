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