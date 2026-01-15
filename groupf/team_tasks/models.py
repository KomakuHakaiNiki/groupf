from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone

# ==========================================
# マスタテーブル定義 (CHOICESの代替)
# ==========================================

# 1. ユーザー役割マスタ (User.role)
class RoleMaster(models.Model):
    """
    ユーザーの役割（権限）定義
    例: admin(管理者), manager(マネージャー), employee(一般社員)
    """
    code = models.CharField(max_length=20, unique=True, verbose_name="役割コード") # システム的な識別子
    name = models.CharField(max_length=50, verbose_name="役割名") # 表示名

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "役割マスタ"
        verbose_name_plural = "役割マスタ"

# 2. タスク状態マスタ (Task.status)
class TaskStatusMaster(models.Model):
    """
    タスクの進行状態定義
    例: unstarted(未着手), completed(完了)
    """
    code = models.CharField(max_length=20, unique=True, verbose_name="状態コード")
    name = models.CharField(max_length=50, verbose_name="状態名")
    order = models.IntegerField(default=0, verbose_name="表示順") # 並び順制御用

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "タスク状態マスタ"
        verbose_name_plural = "タスク状態マスタ"
        ordering = ['order']

# 3. 相談状態マスタ (Consultation.status)
class ConsultationStatusMaster(models.Model):
    """
    相談の解決状態定義
    例: open(解決中), resolved(解決済み)
    """
    code = models.CharField(max_length=20, unique=True, verbose_name="状態コード")
    name = models.CharField(max_length=50, verbose_name="状態名")

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "相談状態マスタ"
        verbose_name_plural = "相談状態マスタ"
 


# 4. マニュアル状態マスタ (Manual.status)
class ManualStatusMaster(models.Model):
    """
    マニュアルの承認状態定義
    例: pending(承認待ち), approved(公開中)
    """
    code = models.CharField(max_length=20, unique=True, verbose_name="状態コード")
    name = models.CharField(max_length=50, verbose_name="状態名")

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "マニュアル状態マスタ"
        verbose_name_plural = "マニュアル状態マスタ"

# 5. マニュアル公開範囲マスタ (Manual.visibility)
class ManualVisibilityMaster(models.Model):
    """
    マニュアルの公開範囲定義
    例: public(全社員), manager_only(管理職のみ)
    """
    code = models.CharField(max_length=30, unique=True, verbose_name="範囲コード")
    name = models.CharField(max_length=100, verbose_name="範囲名")

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "マニュアル公開範囲マスタ"
        verbose_name_plural = "マニュアル公開範囲マスタ"

# 6. スケジュール種別マスタ (ScheduleEvent.event_type)
class ScheduleEventTypeMaster(models.Model):
    """
    予定の種類定義
    例: meeting(会議), vacation(休暇)
    """
    code = models.CharField(max_length=20, unique=True, verbose_name="種別コード")
    name = models.CharField(max_length=50, verbose_name="種別名")

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "スケジュール種別マスタ"
        verbose_name_plural = "スケジュール種別マスタ"

# 7. 面談状態マスタ (Interview.status)
class InterviewStatusMaster(models.Model):
    """
    面談の進行・承認状態定義
    例: tentative(仮予約), confirmed(確定)
    """
    code = models.CharField(max_length=20, unique=True, verbose_name="状態コード")
    name = models.CharField(max_length=50, verbose_name="状態名")

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "面談状態マスタ"
        verbose_name_plural = "面談状態マスタ"

# 8. 通知タイプマスタ (Notification.notification_type)
class NotificationTypeMaster(models.Model):
    """
    通知の種類（POP表示時の挙動制御用）定義
    例: info(一般), interview_invite(面談依頼)
    """
    code = models.CharField(max_length=30, unique=True, verbose_name="タイプコード")
    name = models.CharField(max_length=100, verbose_name="タイプ名")

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = "通知タイプマスタ"
        verbose_name_plural = "通知タイプマスタ"


# ==========================================
# メインモデル定義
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
        
        # ★修正: デフォルトの役割（admin）をマスタから取得する必要があるが、
        # 初期化前はマスタが存在しないため、運用でカバーするか初期データ投入が必要。
        # ここでは一旦、運用で「admin」というcodeのマスタデータが必須とする前提で進める。
        try:
            admin_role = RoleMaster.objects.get(code='admin')
            extra_fields.setdefault('role', admin_role)
        except RoleMaster.DoesNotExist:
             raise ValueError("RoleMasterに'admin'が存在しません。初期データを投入してください。")

        return self.create_user(employee_number, email, password, **extra_fields)


class Department(models.Model):
    name = models.CharField(max_length=50, verbose_name="グループ名(部署名)")
    description = models.TextField(blank=True, verbose_name="説明")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "グループ"
        verbose_name_plural = "グループ"


class User(AbstractBaseUser, PermissionsMixin):
    """
    社員番号でログインするカスタムユーザーモデル
    """
    employee_number = models.CharField(max_length=20, unique=True, verbose_name="社員番号", help_text="例: 000-000-000")
    last_name = models.CharField(max_length=50, verbose_name="姓")
    first_name = models.CharField(max_length=50, verbose_name="名")
    last_name_kana = models.CharField(max_length=50, verbose_name="セイ")
    first_name_kana = models.CharField(max_length=50, verbose_name="メイ")
    email = models.EmailField(unique=True, verbose_name="メールアドレス")
    phone_number = models.CharField(max_length=15, blank=True, null=True, verbose_name="電話番号")
    
    # upload_to='avatars/' は media/avatars/ フォルダに保存されます
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True, verbose_name="アイコン画像")
    
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="所属グループ")
    
    # ★修正: CHOICESをForeignKeyに変更
    # マスタデータ削除時の挙動は PROTECT (使われている間は削除不可) を推奨
    role = models.ForeignKey(RoleMaster, on_delete=models.PROTECT, null=True, verbose_name="権限")
    
    birth_date = models.DateField(null=True, blank=True, verbose_name="生年月日")
    hire_date = models.DateField(null=True, blank=True, verbose_name="入社日")
    date_joined = models.DateTimeField(default=timezone.now, verbose_name="登録日")

    is_initial_setup_completed = models.BooleanField(default=False, verbose_name="初回設定完了")
    temp_password_expires_at = models.DateTimeField(null=True, blank=True, verbose_name="仮パスワード有効期限")
    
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

    def get_completed_tags(self):
        return Tag.objects.filter(tasks__completed_users=self).distinct()
    
    def is_temp_password_active(self):
        if self.is_initial_setup_completed:
            return True
        if self.temp_password_expires_at:
            return timezone.now() < self.temp_password_expires_at
        return True


class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name="タグ名")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "タグ"
        verbose_name_plural = "タグ"
        ordering = ['name']


class Task(models.Model):
    title = models.CharField(max_length=200, verbose_name="タスク名")
    due_date = models.DateTimeField(verbose_name="期限")
    tags = models.ManyToManyField(Tag, blank=True, related_name='tasks', verbose_name="タグ")
    
    # ★修正: CHOICESをForeignKeyに変更
    status = models.ForeignKey(TaskStatusMaster, on_delete=models.PROTECT, null=True, verbose_name="タスク状態")
    
    assigned_users = models.ManyToManyField(User, related_name='assigned_tasks', blank=True, verbose_name="取り掛かり中の人")
    completed_users = models.ManyToManyField(User, related_name='completed_tasks', blank=True, verbose_name="完了とした人")
    
    requested_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='requested_tasks', 
        verbose_name="依頼者"
    )

    notes = models.TextField(blank=True, verbose_name="タスク備考欄")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="作成日時")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新日時")

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "タスク"
        verbose_name_plural = "タスク"
        ordering = ['due_date', 'status']


class ChatRoom(models.Model):
    name = models.CharField(max_length=100, blank=True, verbose_name="ルーム名")
    participants = models.ManyToManyField(User, related_name='chat_rooms', verbose_name="参加者")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="最終更新日時")

    def __str__(self):
        return self.name or "チャットルーム"

class ChatMessage(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_chat_messages')
    content = models.TextField(verbose_name="メッセージ内容")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']


class Consultation(models.Model):
    """
    「詳しい人に質問する」ための専用チャットセッション
    """
    title = models.CharField(max_length=200, verbose_name="相談タイトル")
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name='requested_consultations', verbose_name="質問者")
    respondent = models.ForeignKey(User, on_delete=models.CASCADE, related_name='responded_consultations', verbose_name="回答者")
    
    # ★修正: CHOICESをForeignKeyに変更
    status = models.ForeignKey(ConsultationStatusMaster, on_delete=models.PROTECT, null=True, verbose_name="状態")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} ({self.requester} -> {self.respondent})"

class ConsultationMessage(models.Model):
    consultation = models.ForeignKey(Consultation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(verbose_name="メッセージ内容")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

class Question(models.Model):
    """
    Consultation解決後にGeminiが生成するナレッジ
    """
    source_consultation = models.OneToOneField(Consultation, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="元チャット")
    title = models.CharField(max_length=200, verbose_name="質問タイトル(要約)")
    problem_summary = models.TextField(verbose_name="課題・質問内容")
    solution_summary = models.TextField(verbose_name="解決策・操作手順")
    tags = models.ManyToManyField(Tag, blank=True, related_name='questions', verbose_name="関連タグ")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="作成者")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "ナレッジ(解決済質問)"
        verbose_name_plural = "ナレッジ(解決済質問)"


class Manual(models.Model):
    """
    業務マニュアル（承認フロー & 閲覧制限付き）
    """
    title = models.CharField(max_length=100, verbose_name="マニュアル名")
    description = models.TextField(blank=True, verbose_name="説明・備考")
    file = models.FileField(upload_to='manuals/', verbose_name="ファイル")
    
    # ★修正: CHOICESをForeignKeyに変更
    status = models.ForeignKey(ManualStatusMaster, on_delete=models.PROTECT, null=True, verbose_name="状態")
    visibility = models.ForeignKey(ManualVisibilityMaster, on_delete=models.PROTECT, null=True, verbose_name="公開範囲")
    is_deleted = models.BooleanField(default=False, verbose_name="論理削除")
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_manuals', verbose_name="作成者")
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_manuals', verbose_name="承認者")
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="関連部署")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="作成日時")
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name="承認日時")
    bookmarks = models.ManyToManyField(User, related_name='bookmarked_manuals', blank=True, verbose_name="ブックマーク")

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "マニュアル"
        verbose_name_plural = "マニュアル"
        ordering = ['-created_at']


class ScheduleEvent(models.Model):
    """
    カレンダーに表示する「タスク以外の予定」
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='schedule_events', verbose_name="ユーザー")
    title = models.CharField(max_length=100, verbose_name="予定タイトル")
    description = models.TextField(blank=True, verbose_name="詳細")
    
    start_at = models.DateTimeField(verbose_name="開始日時")
    end_at = models.DateTimeField(verbose_name="終了日時")
    
    # ★修正: CHOICESをForeignKeyに変更
    event_type = models.ForeignKey(ScheduleEventTypeMaster, on_delete=models.PROTECT, null=True, verbose_name="種類")
    
    is_private = models.BooleanField(default=False, verbose_name="非公開")

    def __str__(self):
        return f"{self.title} ({self.user})"

    class Meta:
        verbose_name = "スケジュール"
        verbose_name_plural = "スケジュール"


class Interview(models.Model):
    manager = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conducted_interviews', verbose_name="担当上司")
    employee = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_interviews', verbose_name="対象部下")
    
    scheduled_at = models.DateTimeField(verbose_name="面談日時")
    end_at = models.DateTimeField(verbose_name="終了日時", null=True, blank=True)
    
    notes = models.TextField(blank=True, verbose_name="面談メモ")
    
    # ★修正: CHOICESをForeignKeyに変更
    status = models.ForeignKey(InterviewStatusMaster, on_delete=models.PROTECT, null=True, verbose_name="状態")

    def __str__(self):
        return f"面談: {self.manager} - {self.employee}"

    class Meta:
        verbose_name = "面談"
        verbose_name_plural = "面談"


class Notification(models.Model):
    """
    ユーザーへの通知
    POP表示に対応するため、通知の種類と対象IDを保持する
    """
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', verbose_name="通知先")
    title = models.CharField(max_length=100, verbose_name="タイトル")
    message = models.TextField(verbose_name="本文")
    
    # ★修正: CHOICESをForeignKeyに変更
    notification_type = models.ForeignKey(NotificationTypeMaster, on_delete=models.PROTECT, null=True, verbose_name="通知タイプ")
    
    related_object_id = models.IntegerField(null=True, blank=True, verbose_name="関連ID")
    link_url = models.CharField(max_length=200, blank=True, null=True, verbose_name="リンクURL")
    
    is_read = models.BooleanField(default=False, verbose_name="既読")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="通知日時")

    def __str__(self):
        return f"{self.title} -> {self.recipient}"

    class Meta:
        verbose_name = "通知"
        verbose_name_plural = "通知"
        ordering = ['-created_at']
class ViewingHistory(models.Model):
    """
    マニュアルの閲覧履歴（「最近使ったもの」用）
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="閲覧ユーザー")
    manual = models.ForeignKey(Manual, on_delete=models.CASCADE, verbose_name="閲覧マニュアル")
    viewed_at = models.DateTimeField(auto_now=True, verbose_name="最終閲覧日時")

    class Meta:
        verbose_name = "閲覧履歴"
        verbose_name_plural = "閲覧履歴"
        # 1人のユーザーが1つのマニュアルに対して1つの履歴レコードだけ持つようにする
        unique_together = ('user', 'manual')
        # 閲覧が新しい順に並べる
        ordering = ['-viewed_at']

    def __str__(self):
        return f"{self.user} -> {self.manual} ({self.viewed_at})"