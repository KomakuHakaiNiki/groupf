# groupf/groupf/urls.py

#aaaaaああ
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('team_tasks.urls')),  # ★ 'tasks.urls' を 'team_tasks.urls' に変更
]