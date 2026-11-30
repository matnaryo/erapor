import glob
import os
import socket
import requests
from django.conf import settings
from django.core.cache import cache
from .models import Sekolah, Pendidik
from apps.master_akademik.models import TahunAjaran, Semester, Kelas


def get_system_resource_stats():
    """
    Membaca statistik penggunaan resource komputer (CPU %, RAM %, RAM aplikasi MB, dan suhu bila tersedia)
    secara ringan dari /proc dan /sys/class/thermal tanpa dependensi eksternal.
    """
    cpu_percent = None
    ram_percent = None
    app_ram_mb = None
    temp_c = None

    # 1. CPU % (delta /proc/stat via cache) & Load Average keseluruhan
    load_1m = None
    cpu_cores = os.cpu_count() or 1
    try:
        load_1m = round(os.getloadavg()[0], 2)
    except Exception:
        load_1m = 0.0

    try:
        with open('/proc/stat', 'r') as f:
            parts = f.readline().split()
        if len(parts) >= 5 and parts[0] == 'cpu':
            vals = [int(x) for x in parts[1:8]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            total = sum(vals)
            prev = cache.get('sys_cpu_prev')
            cache.set('sys_cpu_prev', (idle, total), 60)
            if prev and total > prev[1]:
                d_idle = idle - prev[0]
                d_total = total - prev[1]
                cpu_percent = round((1.0 - (d_idle / d_total)) * 100.0, 1)
    except Exception:
        pass

    if cpu_percent is None:
        cpu_percent = round(min(100.0, (load_1m / cpu_cores) * 100.0), 1)

    # 2. RAM keseluruhan komputer (/proc/meminfo) & RAM proses aplikasi (/proc/self/status VmRSS)
    ram_used_gb = None
    ram_total_gb = None
    try:
        meminfo = {}
        with open('/proc/meminfo', 'r') as f:
            for line in f:
                if ':' in line:
                    k, v = line.split(':', 1)
                    meminfo[k.strip()] = int(v.strip().split()[0])
        total_kb = meminfo.get('MemTotal', 0)
        avail_kb = meminfo.get('MemAvailable', meminfo.get('MemFree', 0))
        if total_kb > 0:
            used_kb = total_kb - avail_kb
            ram_percent = round((used_kb / total_kb) * 100.0, 1)
            ram_used_gb = round(used_kb / (1024.0 * 1024.0), 1)
            ram_total_gb = round(total_kb / (1024.0 * 1024.0), 1)
    except Exception:
        pass

    try:
        with open('/proc/self/status', 'r') as f:
            for line in f:
                if line.startswith('VmRSS:'):
                    rss_kb = int(line.split(':', 1)[1].strip().split()[0])
                    app_ram_mb = round(rss_kb / 1024.0, 1)
                    break
    except Exception:
        pass

    # 3. Suhu CPU (utamakan sensor CPU seperti k10temp/coretemp/zenpower sebelum sensor lain)
    cpu_sensor_candidates = []
    other_sensor_candidates = []
    for path in sorted(glob.glob('/sys/class/hwmon/hwmon*/temp*_input')):
        try:
            name_path = os.path.join(os.path.dirname(path), 'name')
            sensor_name = open(name_path).read().strip().lower() if os.path.exists(name_path) else ''
            with open(path, 'r') as f:
                raw = int(f.read().strip())
            val = raw / 1000.0 if raw > 1000 else float(raw)
            if 10.0 <= val <= 120.0:
                if any(k in sensor_name for k in ('k10temp', 'coretemp', 'zenpower', 'cpu', 'acpitz')):
                    cpu_sensor_candidates.append(round(val, 1))
                else:
                    other_sensor_candidates.append(round(val, 1))
        except Exception:
            continue

    if cpu_sensor_candidates:
        temp_c = cpu_sensor_candidates[0]
    else:
        for path in sorted(glob.glob('/sys/class/thermal/thermal_zone*/temp')):
            try:
                with open(path, 'r') as f:
                    raw = int(f.read().strip())
                val = raw / 1000.0 if raw > 1000 else float(raw)
                if 10.0 <= val <= 120.0:
                    temp_c = round(val, 1)
                    break
            except Exception:
                continue
        if temp_c is None and other_sensor_candidates:
            temp_c = other_sensor_candidates[0]

    # 4. RAM proses Ollama (scan /proc/*/comm untuk 'ollama', fallback ke /api/ps)
    ollama_ram_mb = 0.0
    found_ollama_proc = False
    try:
        for comm_path in glob.glob('/proc/[0-9]*/comm'):
            try:
                with open(comm_path, 'r') as f:
                    comm = f.read().strip().lower()
                if comm.startswith('ollama'):
                    found_ollama_proc = True
                    status_path = comm_path.replace('/comm', '/status')
                    with open(status_path, 'r') as sf:
                        for line in sf:
                            if line.startswith('VmRSS:'):
                                rss_kb = int(line.split(':', 1)[1].strip().split()[0])
                                ollama_ram_mb += rss_kb / 1024.0
                                break
            except Exception:
                continue
    except Exception:
        pass

    if not found_ollama_proc:
        try:
            base_url = getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434').rstrip('/')
            ps_resp = requests.get(f"{base_url}/api/ps", timeout=0.4)
            if ps_resp.status_code == 200:
                models = ps_resp.json().get('models') or []
                ollama_ram_mb = sum(m.get('size', 0) for m in models) / (1024.0 * 1024.0)
        except Exception:
            pass

    return {
        'cpu_percent': cpu_percent if cpu_percent is not None else 0.0,
        'load_1m': load_1m,
        'cpu_cores': cpu_cores,
        'ram_percent': ram_percent if ram_percent is not None else 0.0,
        'ram_used_gb': ram_used_gb,
        'ram_total_gb': ram_total_gb,
        'app_ram_mb': app_ram_mb,
        'ollama_ram_mb': round(ollama_ram_mb, 1),
        'temp_c': temp_c,
    }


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
        'system_stats': get_system_resource_stats(),
    }
