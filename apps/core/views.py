from io import BytesIO
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from apps.core.context_processors import get_system_resource_stats
from apps.core.decorators import role_required
from apps.core.forms import SekolahForm, PendidikForm, UserManageForm
from apps.core.models import Sekolah, Pendidik
from apps.master_akademik.models import Kelas, Murid, AnggotaKelas, TahunAjaran, Semester
from apps.kurikulum.models import MataPelajaran, PembelajaranKelas
from apps.penilaian.models import NilaiAkhir, CatatanWaliKelas, Ketidakhadiran

def login_view(request):
    """Halaman login e-Rapor eLHaEs."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Ahlan wa Sahlan, {user.first_name or user.username}!")
            return redirect('dashboard')
        else:
            messages.error(request, "Nama pengguna atau kata sandi tidak sesuai. Silakan periksa kembali.")

    return render(request, 'core/login.html')

def logout_view(request):
    """Keluar dari sistem e-Rapor."""
    logout(request)
    messages.info(request, "Anda telah keluar dari aplikasi e-Rapor.")
    return redirect('login')

@login_required(login_url='login')
def dashboard_view(request):
    """
    Dashboard utama yang menyesuaikan widget dan pintasan fitur
    secara dinamis berdasarkan peran RBAC pengguna yang login.
    Mendukung penuh akun Superadmin untuk memilih dan mengelola seluruh kelas.
    """
    user = request.user
    pendidik = getattr(user, 'profil_pendidik', None)
    
    # Otomatis buatkan profil Pendidik jika superuser belum memilikinya
    if user.is_superuser and not pendidik:
        pendidik, _ = Pendidik.objects.get_or_create(
            user=user,
            defaults={
                'nama_lengkap': user.get_full_name() or f"Administrator ({user.username})",
                'role': 'SUPERADMIN',
                'is_active': True,
            }
        )

    ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
    sem_aktif = Semester.objects.filter(is_active=True).first()

    is_admin = user.is_superuser or (pendidik and pendidik.role in ['SUPERADMIN', 'KURIKULUM', 'KEPALA_SEKOLAH'])
    daftar_kelas_all = Kelas.objects.filter(tahun_ajaran=ta_aktif) if ta_aktif else Kelas.objects.all()
    total_pendidik = Pendidik.objects.filter(is_active=True).count()
    total_mupel = MataPelajaran.objects.filter(is_active=True).count()

    # Statistik Murid & Kelas sesuai peran RBAC pengguna:
    if is_admin:
        # Superadmin / Kurikulum / Kepala Sekolah melihat seluruh data sekolah
        total_murid = Murid.objects.filter(is_active=True).count()
        total_kelas = daftar_kelas_all.count()
        label_murid = "Total Murid"
        label_kelas = "Rombel / Kelas"
    elif pendidik and pendidik.role == 'WALI_KELAS':
        # Wali Kelas: Disesuaikan dengan kelas binaan / asuhan yang diampunya
        kelas_wali_qs = pendidik.kelas_asuhan.filter(tahun_ajaran=ta_aktif) if ta_aktif else pendidik.kelas_asuhan.all()
        if not kelas_wali_qs.exists():
            kelas_wali_qs = pendidik.kelas_asuhan.all()

        total_kelas = kelas_wali_qs.count()
        total_murid = AnggotaKelas.objects.filter(
            kelas__in=kelas_wali_qs,
            murid__is_active=True
        ).values('murid_id').distinct().count()
        label_murid = "Murid Diampu"
        label_kelas = "Kelas Binaan"
    elif pendidik and pendidik.role == 'GURU_MAPEL':
        # Guru Mapel: Disesuaikan dengan kelas dan murid yang diajarnya
        pembelajaran_qs = PembelajaranKelas.objects.filter(guru_pengampu=pendidik)
        if sem_aktif:
            pembelajaran_qs = pembelajaran_qs.filter(semester=sem_aktif)
        elif ta_aktif:
            pembelajaran_qs = pembelajaran_qs.filter(kelas__tahun_ajaran=ta_aktif)

        kelas_diajar_ids = pembelajaran_qs.values_list('kelas_id', flat=True).distinct()
        if not kelas_diajar_ids.exists():
            pembelajaran_all = PembelajaranKelas.objects.filter(guru_pengampu=pendidik)
            kelas_diajar_ids = pembelajaran_all.values_list('kelas_id', flat=True).distinct()

        kelas_diajar_qs = Kelas.objects.filter(id__in=kelas_diajar_ids)
        total_kelas = kelas_diajar_qs.count()
        total_murid = AnggotaKelas.objects.filter(
            kelas__in=kelas_diajar_qs,
            murid__is_active=True
        ).values('murid_id').distinct().count()

        mupel_ids = pembelajaran_qs.values_list('mata_pelajaran_id', flat=True).distinct()
        if mupel_ids.exists():
            total_mupel = mupel_ids.count()
        else:
            pembelajaran_all = PembelajaranKelas.objects.filter(guru_pengampu=pendidik)
            mupel_all_ids = pembelajaran_all.values_list('mata_pelajaran_id', flat=True).distinct()
            if mupel_all_ids.exists():
                total_mupel = mupel_all_ids.count()

        label_murid = "Murid Diampu"
        label_kelas = "Kelas Diampu"
    else:
        total_murid = Murid.objects.filter(is_active=True).count()
        total_kelas = daftar_kelas_all.count()
        label_murid = "Total Murid"
        label_kelas = "Rombel / Kelas"

    context = {
        'total_murid': total_murid,
        'total_kelas': total_kelas,
        'total_mupel': total_mupel,
        'total_pendidik': total_pendidik,
        'label_murid': label_murid,
        'label_kelas': label_kelas,
        'kelas_asuhan': None,
        'murid_kelas_list': [],
        'jadwal_mengajar': [],
        'rekap_semua_kelas': [],
        'daftar_semua_kelas': daftar_kelas_all,
    }

    # Penentuan kelas aktif yang ditampilkan di dasbor:
    kelas_terpilih = None
    kelas_param = request.GET.get('kelas')

    if pendidik and pendidik.role == 'WALI_KELAS':
        kelas_terpilih = Kelas.objects.filter(wali_kelas=pendidik, tahun_ajaran=ta_aktif).first()
        if not kelas_terpilih:
            kelas_terpilih = Kelas.objects.filter(wali_kelas=pendidik).first()
    elif user.is_superuser or (pendidik and pendidik.role == 'SUPERADMIN'):
        if kelas_param:
            kelas_terpilih = Kelas.objects.filter(id=kelas_param).first()
        if not kelas_terpilih:
            kelas_terpilih = (Kelas.objects.filter(tahun_ajaran=ta_aktif) if ta_aktif else Kelas.objects.all()).order_by('tingkat', 'nama').first()

    if kelas_terpilih:
        anggota_list = AnggotaKelas.objects.filter(kelas=kelas_terpilih).select_related('murid').order_by('nomor_absen')
        total_anggota = anggota_list.count()
        catatan_terisi = CatatanWaliKelas.objects.filter(
            anggota_kelas__in=anggota_list, 
            semester=sem_aktif
        ).exclude(catatan='').count() if sem_aktif else 0

        absen_terisi = Ketidakhadiran.objects.filter(
            anggota_kelas__in=anggota_list,
            semester=sem_aktif
        ).count() if sem_aktif else 0

        context['kelas_asuhan'] = kelas_terpilih
        context['murid_kelas_list'] = anggota_list
        context['total_anggota_kelas'] = total_anggota
        context['catatan_wali_persen'] = int((catatan_terisi / total_anggota * 100)) if total_anggota > 0 else 0
        context['absen_persen'] = int((absen_terisi / total_anggota * 100)) if total_anggota > 0 else 0

    # Jika Guru Mata Pelajaran
    if pendidik:
        jadwal = PembelajaranKelas.objects.filter(
            guru_pengampu=pendidik,
            semester=sem_aktif
        ).select_related('kelas', 'mata_pelajaran')
        context['jadwal_mengajar'] = jadwal

    # Jika Superadmin, Kurikulum, atau Kepala Sekolah
    if user.is_superuser or (pendidik and pendidik.role in ['SUPERADMIN', 'KURIKULUM', 'KEPALA_SEKOLAH']):
        kelas_all = (Kelas.objects.filter(tahun_ajaran=ta_aktif) if ta_aktif else Kelas.objects.all()).select_related('wali_kelas', 'fase').order_by('tingkat', 'nama')
        rekap_list = []
        for k in kelas_all:
            jml_murid = k.anggota_list.count()
            rekap_list.append({
                'kelas': k,
                'tingkat': k.tingkat,
                'fase': k.fase.kode if k.fase else '-',
                'wali': k.wali_kelas.nama_lengkap if k.wali_kelas else 'Belum ditentukan',
                'total_murid': jml_murid,
            })
        context['rekap_semua_kelas'] = rekap_list

    return render(request, 'core/dashboard.html', context)


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def sekolah_profil_view(request):
    """Halaman pengaturan Profil Sekolah (identitas, kepala sekolah, kop & logo)."""
    sekolah = Sekolah.objects.first() or Sekolah.objects.create()
    if request.method == 'POST':
        form = SekolahForm(request.POST, request.FILES, instance=sekolah)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil sekolah berhasil diperbarui.")
            return redirect('sekolah_profil')
    else:
        form = SekolahForm(instance=sekolah)

    return render(request, 'core/sekolah_profil.html', {
        'form': form,
        'sekolah': sekolah,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def user_list_view(request):
    """Halaman Manajemen Pengguna (akun login & status)."""
    query = request.GET.get('q', '').strip()
    users_qs = User.objects.select_related('profil_pendidik').order_by('username')
    if query:
        users_qs = users_qs.filter(
            Q(username__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(email__icontains=query)
        )
    return render(request, 'core/user_list.html', {
        'users_list': users_qs,
        'query': query,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def user_create_view(request):
    """Tambah akun pengguna baru."""
    if request.method == 'POST':
        form = UserManageForm(request.POST)
        if form.is_valid():
            user_obj = form.save(commit=False)
            user_obj.set_password(form.cleaned_data['password'])
            user_obj.save()
            messages.success(request, f"Pengguna '{user_obj.username}' berhasil dibuat.")
            return redirect('user_list')
    else:
        form = UserManageForm()

    return render(request, 'core/user_form.html', {
        'form': form,
        'is_create': True,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def user_update_view(request, pk):
    """Edit akun pengguna & reset kata sandi."""
    target_user = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = UserManageForm(request.POST, instance=target_user)
        if form.is_valid():
            user_obj = form.save(commit=False)
            new_password = form.cleaned_data.get('password')
            if new_password:
                user_obj.set_password(new_password)
            user_obj.save()
            messages.success(request, f"Data pengguna '{user_obj.username}' berhasil diperbarui.")
            return redirect('user_list')
    else:
        form = UserManageForm(instance=target_user)

    return render(request, 'core/user_form.html', {
        'form': form,
        'target_user': target_user,
        'is_create': False,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def guru_list_view(request):
    """Halaman Data Guru / Pendidik."""
    query = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', '').strip()
    guru_qs = Pendidik.objects.select_related('user').order_by('nama_lengkap')

    if query:
        guru_qs = guru_qs.filter(
            Q(nama_lengkap__icontains=query) |
            Q(nip__icontains=query) |
            Q(niy__icontains=query) |
            Q(email__icontains=query) |
            Q(user__email__icontains=query) |
            Q(user__username__icontains=query)
        )
    if role_filter:
        guru_qs = guru_qs.filter(role=role_filter)

    return render(request, 'core/guru_list.html', {
        'guru_list': guru_qs,
        'query': query,
        'role_filter': role_filter,
        'role_choices': Pendidik.ROLE_CHOICES,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def guru_create_view(request):
    """Tambah data guru baru sekaligus akun login-nya."""
    if request.method == 'POST':
        form = PendidikForm(request.POST, request.FILES)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user_obj = User.objects.create_user(
                username=username,
                password=password,
                email=form.cleaned_data.get('email', ''),
                first_name=form.cleaned_data['nama_lengkap'][:30],
            )
            pendidik_obj = form.save(commit=False)
            pendidik_obj.user = user_obj
            pendidik_obj.save()
            user_obj.is_active = pendidik_obj.is_active
            user_obj.save(update_fields=['is_active'])
            messages.success(request, f"Data guru & pengguna '{pendidik_obj.nama_lengkap}' berhasil ditambahkan.")
            return redirect('guru_list')
    else:
        form = PendidikForm()

    return render(request, 'core/guru_form.html', {
        'form': form,
        'is_create': True,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def guru_update_view(request, pk):
    """Edit data guru / pendidik."""
    pendidik_obj = get_object_or_404(Pendidik, pk=pk)
    if request.method == 'POST':
        form = PendidikForm(request.POST, request.FILES, instance=pendidik_obj)
        if form.is_valid():
            saved = form.save()
            if saved.user:
                update_fields = []
                if saved.user.is_active != saved.is_active:
                    saved.user.is_active = saved.is_active
                    update_fields.append('is_active')
                if saved.user.email != saved.email:
                    saved.user.email = saved.email
                    update_fields.append('email')
                new_password = form.cleaned_data.get('password')
                if new_password:
                    saved.user.set_password(new_password)
                    update_fields.append('password')
                if update_fields:
                    saved.user.save(update_fields=update_fields)
            messages.success(request, f"Data guru & pengguna '{saved.nama_lengkap}' berhasil diperbarui.")
            return redirect('guru_list')
    else:
        form = PendidikForm(instance=pendidik_obj)

    return render(request, 'core/guru_form.html', {
        'form': form,
        'pendidik_obj': pendidik_obj,
        'is_create': False,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def guru_excel_template_view(request):
    """Mengunduh template Excel (.xlsx) untuk unggah massal Data Guru & Pengguna."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data Guru & Pengguna"

    headers = ["Nama/Profil", "Username", "Email", "Password", "Peran", "NIPY", "No WA", "Jenis Kelamin"]
    header_fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 24

    ws.append([
        "Ustadz Ahmad Fauzi, S.Pd.",
        "ahmad.fauzi",
        "ahmad.fauzi@sekolah.sch.id",
        "password123",
        "WALI_KELAS",
        "19880101201501",
        "081234567890",
        "L",
    ])
    ws.append([
        "Ustadzah Siti Aisyah, S.Pd.I.",
        "siti.aisyah",
        "",
        "password123",
        "Guru Quran",
        "",
        "",
        "P",
    ])

    ws_guide = wb.create_sheet(title="Panduan Pengisian")
    ws_guide.append(["Kolom", "Wajib / Opsional", "Keterangan"])
    ws_guide.append(["Nama/Profil", "Wajib", "Nama lengkap beserta gelar"])
    ws_guide.append(["Username", "Wajib", "Username login unik (tanpa spasi)"])
    ws_guide.append(["Email", "Opsional", "Alamat email aktif (boleh dikosongkan)"])
    ws_guide.append(["Password", "Wajib (baru)", "Kata sandi login; kosongkan jika hanya memperbarui data lama"])
    ws_guide.append(["Peran", "Wajib", ", ".join(f"{code} ({label})" for code, label in Pendidik.ROLE_CHOICES)])
    ws_guide.append(["NIPY", "Opsional", "Nomor Induk Pegawai Yayasan (boleh dikosongkan)"])
    ws_guide.append(["No WA", "Opsional", "Nomor WhatsApp aktif (boleh dikosongkan)"])
    ws_guide.append(["Jenis Kelamin", "Wajib", "L / Laki-laki atau P / Perempuan"])
    ws_guide.column_dimensions["A"].width = 18
    ws_guide.column_dimensions["B"].width = 16
    ws_guide.column_dimensions["C"].width = 75

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="template_data_guru_pengguna.xlsx"'
    return response


def _normalize_role_value(raw_role):
    val = (raw_role or "").strip()
    if not val:
        return None
    upper = val.upper().replace(" ", "_")
    valid_codes = {code for code, _ in Pendidik.ROLE_CHOICES}
    if upper in valid_codes:
        return upper
    lower = val.lower()
    for code, label in Pendidik.ROLE_CHOICES:
        if lower == label.lower() or lower in label.lower():
            return code
    if "quran" in lower or "qur'an" in lower:
        return "GURU_QURAN"
    if "wali" in lower:
        return "WALI_KELAS"
    if "mapel" in lower:
        return "GURU_MAPEL"
    if "ekskul" in lower:
        return "PEMBINA_EKSKUL"
    if "kurikulum" in lower:
        return "KURIKULUM"
    if "kepala" in lower:
        return "KEPALA_SEKOLAH"
    if "admin" in lower:
        return "SUPERADMIN"
    return None


def _normalize_gender_value(raw_gender):
    val = (raw_gender or "").strip().lower()
    if val in ("l", "laki-laki", "laki", "ikhwan", "pria"):
        return "L"
    if val in ("p", "perempuan", "wanita", "akhwat"):
        return "P"
    return None


@login_required(login_url='login')
@role_required(['SUPERADMIN'])
def guru_excel_upload_view(request):
    """Mengunggah file Excel (.xlsx) untuk membuat/memperbarui Data Guru & Pengguna secara massal."""
    if request.method != 'POST':
        return redirect('guru_list')

    excel_file = request.FILES.get('excel_file')
    if not excel_file:
        messages.error(request, "Pilih berkas Excel (.xlsx) terlebih dahulu.")
        return redirect('guru_list')

    try:
        wb = openpyxl.load_workbook(excel_file, data_only=True)
        ws = wb.active
    except Exception as e:
        messages.error(request, f"Gagal membaca file Excel: {e}")
        return redirect('guru_list')

    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        messages.error(request, "File Excel kosong atau tidak memiliki baris data.")
        return redirect('guru_list')

    header_row = [str(c).strip().lower() if c is not None else "" for c in rows[0]]

    def _find_col(*keywords):
        for idx, h in enumerate(header_row):
            for kw in keywords:
                if kw in h:
                    return idx
        return None

    idx_nama = _find_col("nama", "profil")
    idx_user = _find_col("username")
    idx_email = _find_col("email", "surel")
    idx_pass = _find_col("password", "sandi")
    idx_role = _find_col("peran", "role")
    idx_nipy = _find_col("nipy", "niy")
    idx_wa = _find_col("wa", "hp", "telp")
    idx_jk = _find_col("kelamin", "gender", "jk")

    if None in (idx_nama, idx_user, idx_pass, idx_role, idx_jk):
        messages.error(
            request,
            "Format kolom tidak sesuai. Wajib ada kolom: Nama/Profil, Username, Password, Peran, Jenis Kelamin (Email, NIPY & No WA opsional).",
        )
        return redirect('guru_list')

    created_count = 0
    updated_count = 0
    errors = []

    for row_num, row in enumerate(rows[1:], start=2):
        def _cell(idx):
            if idx is None or idx >= len(row) or row[idx] is None:
                return ""
            return str(row[idx]).strip()

        nama = _cell(idx_nama)
        username = _cell(idx_user)
        email = _cell(idx_email)
        password = _cell(idx_pass)
        peran_raw = _cell(idx_role)
        nipy = _cell(idx_nipy)
        no_wa = _cell(idx_wa)
        jk_raw = _cell(idx_jk)

        if not any([nama, username, email, password, peran_raw, nipy, no_wa, jk_raw]):
            continue

        if not nama or not username:
            errors.append(f"Baris {row_num}: Nama/Profil dan Username wajib diisi.")
            continue

        role_code = _normalize_role_value(peran_raw)
        if not role_code:
            errors.append(f"Baris {row_num}: Peran '{peran_raw}' tidak dikenali.")
            continue

        gender_code = _normalize_gender_value(jk_raw)
        if not gender_code:
            errors.append(f"Baris {row_num}: Jenis Kelamin '{jk_raw}' harus L atau P.")
            continue

        existing_user = User.objects.filter(username=username).first()
        if existing_user is None:
            if not password:
                errors.append(f"Baris {row_num}: Password wajib diisi untuk pengguna baru '{username}'.")
                continue
            user_obj = User.objects.create_user(
                username=username,
                password=password,
                email=email,
                first_name=nama[:30],
                is_active=True,
            )
            Pendidik.objects.create(
                user=user_obj,
                nama_lengkap=nama,
                email=email,
                niy=nipy,
                role=role_code,
                jenis_kelamin=gender_code,
                no_hp=no_wa,
                is_active=True,
            )
            created_count += 1
        else:
            existing_user.first_name = nama[:30]
            if email:
                existing_user.email = email
            if password:
                existing_user.set_password(password)
            existing_user.save()

            pendidik_obj, p_created = Pendidik.objects.get_or_create(
                user=existing_user,
                defaults={
                    'nama_lengkap': nama,
                    'email': email,
                    'niy': nipy,
                    'role': role_code,
                    'jenis_kelamin': gender_code,
                    'no_hp': no_wa,
                    'is_active': existing_user.is_active,
                },
            )
            if not p_created:
                pendidik_obj.nama_lengkap = nama
                pendidik_obj.role = role_code
                pendidik_obj.jenis_kelamin = gender_code
                if email:
                    pendidik_obj.email = email
                if nipy:
                    pendidik_obj.niy = nipy
                if no_wa:
                    pendidik_obj.no_hp = no_wa
                pendidik_obj.save()
            updated_count += 1

    if created_count or updated_count:
        messages.success(
            request,
            f"Impor Excel selesai: {created_count} guru/pengguna ditambahkan, {updated_count} diperbarui.",
        )
    if errors:
        messages.warning(request, "Sebagian baris dilewati: " + " | ".join(errors[:5]))

    return redirect('guru_list')


@login_required(login_url='login')
def system_stats_api_view(request):
    """Mengembalikan statistik CPU, RAM, dan suhu perangkat secara real-time."""
    return JsonResponse(get_system_resource_stats())
