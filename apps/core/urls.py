from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('sekolah/profil/', views.sekolah_profil_view, name='sekolah_profil'),
    path('pengguna/', views.user_list_view, name='user_list'),
    path('pengguna/tambah/', views.user_create_view, name='user_create'),
    path('pengguna/<int:pk>/edit/', views.user_update_view, name='user_update'),
    path('guru/', views.guru_list_view, name='guru_list'),
    path('guru/tambah/', views.guru_create_view, name='guru_create'),
    path('guru/<int:pk>/edit/', views.guru_update_view, name='guru_update'),
    path('guru/template-excel/', views.guru_excel_template_view, name='guru_excel_template'),
    path('guru/upload-excel/', views.guru_excel_upload_view, name='guru_excel_upload'),
    path('api/system-stats/', views.system_stats_api_view, name='system_stats_api'),
]
