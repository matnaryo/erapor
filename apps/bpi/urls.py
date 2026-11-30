from django.urls import path
from . import views

urlpatterns = [
    path('kognitif/', views.bpi_kognitif_view, name='bpi_kognitif_list'),
    path('praktik/', views.bpi_praktik_view, name='bpi_praktik_list'),
    path('matriks/', views.bpi_matrix_view, name='bpi_matrix'),
    path('matriks/<int:kelas_id>/', views.bpi_matrix_view, name='bpi_matrix_kelas'),
    path('saran/', views.bpi_saran_view, name='bpi_saran_default'),
    path('saran/<int:kelas_id>/', views.bpi_saran_view, name='bpi_saran_input'),
]
