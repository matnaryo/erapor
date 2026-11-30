import socket
import requests
from django.conf import settings
from django.core.cache import cache
from .models import Sekolah, Pendidik
from apps.master_akademik.models import TahunAjaran, Semester, Kelas


def _get_ollama_runtime_status():
    """
    Mengecek status real Ollama lokal dan model yang sedang aktif/terpasang.
    Hasil di-cache singkat (30 detik) agar tidak membebani setiap request.
    """
    cached = cache.get('ollama_runtime_status')
    if cached is not None:
        return cached

    configured_model = getattr(settings, 'OLLAMA_MODEL', 'qwen2.5:1.5b') or 'qwen2.5:1.5b'
    base_url = getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434').rstrip('/')
    status = {'ready': False, 'model': configured_model}

    try:
        ps_resp = requests.get(f"{base_url}/api/ps", timeout=0.5)
        if ps_resp.status_code == 200:
            status['ready'] = True
            running = ps_resp.json().get('models') or []
            if running and running[0].get('name'):
                status['model'] = running[0]['name']
            else:
                tags_resp = requests.get(f"{base_url}/api/tags", timeout=0.5)
                if tags_resp.status_code == 200:
                    installed = [m.get('name') for m in (tags_resp.json().get('models') or []) if m.get('name')]
                    if installed and configured_model not in installed:
                        status['model'] = installed[0]
    except Exception:
        status['ready'] = False

    cache.set('ollama_runtime_status', status, 30)
    return status


def global_school_context(request):
    """
    Context processor global untuk seluruh template:
    Profil sekolah, tahun ajaran aktif, semester aktif, profil pendidik, default kelas,
    nama perangkat server, serta status & nama model AI aktif.
    Mengutamakan profil peran Pendidik terdaftar (Wali Kelas, Guru Mapel, Superadmin).
    """
    sekolah = Sekolah.objects.first()
    ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
    sem_aktif = Semester.objects.filter(is_active=True).first()

    pendidik = None
    role = None
    kelas_wali = []
    default_kelas = None

    if request.user.is_authenticated:
        pendidik = getattr(request.user, 'profil_pendidik', None)

        if pendidik:
            role = pendidik.role
            if pendidik.role == 'WALI_KELAS':
                kelas_wali = pendidik.kelas_asuhan.all()
                default_kelas = kelas_wali.first() if hasattr(kelas_wali, 'first') else (kelas_wali[0] if kelas_wali else None)
            elif pendidik.role == 'SUPERADMIN':
                kelas_wali = Kelas.objects.filter(tahun_ajaran=ta_aktif) if ta_aktif else Kelas.objects.all()
                default_kelas = kelas_wali.first() if hasattr(kelas_wali, 'first') else (kelas_wali[0] if kelas_wali else None)
        elif request.user.is_superuser:
            pendidik, _ = Pendidik.objects.get_or_create(
                user=request.user,
                defaults={
                    'nama_lengkap': request.user.get_full_name() or f"Administrator ({request.user.username})",
                    'role': 'SUPERADMIN',
                    'is_active': True,
                }
            )
            role = 'SUPERADMIN'
            kelas_wali = Kelas.objects.filter(tahun_ajaran=ta_aktif) if ta_aktif else Kelas.objects.all()
            default_kelas = kelas_wali.first() if hasattr(kelas_wali, 'first') else (kelas_wali[0] if kelas_wali else None)

    device_name = getattr(settings, 'DEVICE_NAME', '') or socket.gethostname()
    ollama_status = _get_ollama_runtime_status()

    return {
        'sekolah_aktif': sekolah,
        'tahun_ajaran_aktif': ta_aktif,
        'semester_aktif': sem_aktif,
        'profil_pendidik': pendidik,
        'user_role': role,
        'kelas_wali_list': kelas_wali,
        'default_kelas': default_kelas,
        'server_device_name': device_name,
        'ai_model_name': ollama_status['model'],
        'ai_ready': ollama_status['ready'],
    }
