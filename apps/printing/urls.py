from django.urls import path
from . import views

urlpatterns = [
    path('', views.class_print_list_view, {'mode': 'all'}, name='class_print_default'),
    path('kelas/<int:kelas_id>/', views.class_print_list_view, {'mode': 'all'}, name='class_print_list'),
    path('cover/', views.class_print_list_view, {'mode': 'cover'}, name='class_cover_default'),
    path('cover/kelas/<int:kelas_id>/', views.class_print_list_view, {'mode': 'cover'}, name='class_cover_list'),
    path('intrakurikuler/', views.class_print_list_view, {'mode': 'rapor'}, name='class_rapor_default'),
    path('intrakurikuler/kelas/<int:kelas_id>/', views.class_print_list_view, {'mode': 'rapor'}, name='class_rapor_list'),
    path('bpi/', views.class_print_list_view, {'mode': 'bpi'}, name='class_rapor_bpi_default'),
    path('bpi/kelas/<int:kelas_id>/', views.class_print_list_view, {'mode': 'bpi'}, name='class_rapor_bpi_list'),
    path('rapor/<int:anggota_id>/', views.rapor_print_view, name='rapor_print'),
    path('rapor-bpi/<int:anggota_id>/', views.rapor_bpi_print_view, name='rapor_bpi_print'),
    path('kover/<int:anggota_id>/', views.cover_print_view, name='cover_print'),
]
