from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.core.decorators import role_required
from apps.master_akademik.models import Kelas, AnggotaKelas, Semester, TahunAjaran, Fase
from apps.penilaian.services import get_koku_predikat_and_ket
from .models import SKLBPI, NilaiBPI
from .ai_service import generate_bpi_saran_ai


MAX_SKL_ROWS = 20


def _get_allowed_kelas_for_bpi(request, ta_aktif):
    user = request.user
    pendidik = getattr(user, 'profil_pendidik', None)
    is_admin = user.is_superuser or (pendidik and pendidik.role in ['SUPERADMIN', 'KURIKULUM', 'KEPALA_SEKOLAH'])
    base_qs = Kelas.objects.filter(tahun_ajaran=ta_aktif).order_by('tingkat', 'nama') if ta_aktif else Kelas.objects.all().order_by('tingkat', 'nama')

    if is_admin:
        return base_qs, True
    if pendidik and pendidik.role == 'WALI_KELAS':
        qs = pendidik.kelas_asuhan.filter(tahun_ajaran=ta_aktif).order_by('tingkat', 'nama') if ta_aktif else pendidik.kelas_asuhan.all().order_by('tingkat', 'nama')
        return qs, False
    if pendidik and pendidik.role == 'GURU_QURAN':
        return base_qs, True
    return Kelas.objects.none(), False


def _bpi_skl_manage(request, kategori):
    pendidik = getattr(request.user, 'profil_pendidik', None)
    ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
    sem_aktif = Semester.objects.filter(is_active=True).first()

    if pendidik and pendidik.role == 'WALI_KELAS' and not request.user.is_superuser:
        kelas_asuhan = pendidik.kelas_asuhan.filter(tahun_ajaran=ta_aktif).first() or pendidik.kelas_asuhan.first()
        selected_tingkat = kelas_asuhan.tingkat if kelas_asuhan else 1
    else:
        selected_tingkat = int(request.GET.get('tingkat', 1))

    selected_sem = int(request.GET.get('sem', sem_aktif.semester if sem_aktif else 1))
    fase_kode = 'A' if selected_tingkat in [1, 2] else ('B' if selected_tingkat in [3, 4] else 'C')
    fase = Fase.objects.filter(kode=fase_kode).first()

    if request.method == 'POST':
        saved_num = 0
        for i in range(1, MAX_SKL_ROWS + 1):
            no_skl = request.POST.get(f"skl_{i}_no", "").strip()
            deskripsi = request.POST.get(f"skl_{i}_deskripsi", "").strip()
            if deskripsi:
                saved_num += 1
                SKLBPI.objects.update_or_create(
                    kategori=kategori,
                    tingkat=selected_tingkat,
                    semester=selected_sem,
                    nomor=saved_num,
                    defaults={
                        'no_skl': no_skl or f"SKL {saved_num}",
                        'deskripsi': deskripsi,
                    },
                )
        # Hapus baris sisa di atas jumlah yang disimpan
        SKLBPI.objects.filter(
            kategori=kategori,
            tingkat=selected_tingkat,
            semester=selected_sem,
            nomor__gt=saved_num,
        ).delete()

        label = "Kognitif" if kategori == "KOGNITIF" else "Praktik"
        messages.success(request, f"SKL {label} BPI Kelas {selected_tingkat} Semester {selected_sem} berhasil disimpan ({saved_num} baris).")
        return redirect(f"{request.path}?tingkat={selected_tingkat}&sem={selected_sem}")

    existing = list(
        SKLBPI.objects.filter(
            kategori=kategori,
            tingkat=selected_tingkat,
            semester=selected_sem,
        ).order_by('nomor')
    )
    skl_items = [
        {
            'nomor': idx,
            'no_skl': item.no_skl,
            'deskripsi': item.deskripsi,
        }
        for idx, item in enumerate(existing, start=1)
    ]
    if not skl_items:
        skl_items = [{'nomor': 1, 'no_skl': 'SKL 1', 'deskripsi': ''}]

    label = "Kognitif" if kategori == "KOGNITIF" else "Praktik"
    return render(request, 'bpi/skl_list.html', {
        'kategori': kategori,
        'kategori_label': label,
        'selected_tingkat': selected_tingkat,
        'selected_sem': selected_sem,
        'fase': fase,
        'skl_items': skl_items,
        'max_rows': MAX_SKL_ROWS,
        'tingkat_list': list(range(1, 7)),
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN', 'KEPALA_SEKOLAH', 'KURIKULUM', 'WALI_KELAS', 'GURU_QURAN'])
def bpi_kognitif_view(request):
    """Input SKL Kognitif BPI (maksimal 20 baris)."""
    return _bpi_skl_manage(request, 'KOGNITIF')


@login_required(login_url='login')
@role_required(['SUPERADMIN', 'KEPALA_SEKOLAH', 'KURIKULUM', 'WALI_KELAS', 'GURU_QURAN'])
def bpi_praktik_view(request):
    """Input SKL Praktik BPI (maksimal 20 baris)."""
    return _bpi_skl_manage(request, 'PRAKTIK')


def _get_active_skl_columns(tingkat, semester_num):
    kognitif = list(SKLBPI.objects.filter(kategori='KOGNITIF', tingkat=tingkat, semester=semester_num).order_by('nomor'))
    praktik = list(SKLBPI.objects.filter(kategori='PRAKTIK', tingkat=tingkat, semester=semester_num).order_by('nomor'))
    cols = []
    for item in kognitif:
        cols.append({
            'key': f"KOG_{item.nomor}",
            'kategori': 'Kognitif',
            'no_skl': item.no_skl,
            'deskripsi': item.deskripsi,
        })
    for item in praktik:
        cols.append({
            'key': f"PRA_{item.nomor}",
            'kategori': 'Praktik',
            'no_skl': item.no_skl,
            'deskripsi': item.deskripsi,
        })
    return cols


@login_required(login_url='login')
@role_required(['SUPERADMIN', 'KEPALA_SEKOLAH', 'KURIKULUM', 'WALI_KELAS', 'GURU_QURAN'])
def bpi_matrix_view(request, kelas_id=None):
    """
    Matriks Penilaian BPI dengan format & standar nilai Skala 4 yang sama dengan Matriks Kokurikuler
    (Observasi & Juri per SKL Kognitif & Praktik aktif).
    """
    ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
    sem_aktif = Semester.objects.filter(is_active=True).first()
    kelas_list, is_full_access = _get_allowed_kelas_for_bpi(request, ta_aktif)

    requested_kelas_id = request.GET.get('kelas') or kelas_id
    if requested_kelas_id:
        selected_kelas = get_object_or_404(Kelas, id=requested_kelas_id)
        if not is_full_access and not kelas_list.filter(id=selected_kelas.id).exists():
            messages.error(request, "Anda hanya berwenang mengelola data kelas yang Anda ampu.")
            return redirect('dashboard')
    else:
        selected_kelas = kelas_list.first()

    skl_cols = []
    matrix_sections = []

    if selected_kelas and sem_aktif:
        skl_cols = _get_active_skl_columns(selected_kelas.tingkat, sem_aktif.semester)
        section_configs = [
            {'kategori': 'Kognitif', 'code': 'KOG'},
            {'kategori': 'Praktik', 'code': 'PRA'},
        ]
        for section in section_configs:
            section['cols'] = [col for col in skl_cols if col['kategori'] == section['kategori']]
        anggota_list = AnggotaKelas.objects.filter(kelas=selected_kelas).select_related('murid').order_by('nomor_absen', 'murid__nama_lengkap')
        nilai_map = {
            n.anggota_kelas_id: n
            for n in NilaiBPI.objects.filter(anggota_kelas__in=anggota_list, semester=sem_aktif)
        }

        if request.method == 'POST':
            for anggota in anggota_list:
                scores_json = {}
                total_avg_list = []

                for col in skl_cols:
                    k = col['key']
                    val_str = request.POST.get(f"murid_{anggota.id}_{k}", "").strip().replace(',', '.')

                    if val_str:
                        try:
                            val = round(min(4.0, max(1.0, float(val_str))), 2)
                            pred, ket = get_koku_predikat_and_ket(val)
                            scores_json[k] = {
                                'nilai': val,
                                'avg': val,
                                'predikat': pred,
                                'ket': ket,
                            }
                            total_avg_list.append(val)
                        except ValueError:
                            pass

                overall_avg = round(sum(total_avg_list) / len(total_avg_list), 2) if total_avg_list else None
                overall_pred = get_koku_predikat_and_ket(overall_avg)[0] if overall_avg is not None else ""

                NilaiBPI.objects.update_or_create(
                    anggota_kelas=anggota,
                    semester=sem_aktif,
                    defaults={
                        'nilai_json': scores_json,
                        'rata_rata': overall_avg,
                        'predikat': overall_pred,
                    },
                )

            messages.success(request, f"Data Matriks BPI Kelas {selected_kelas.nama} berhasil disimpan.")
            return redirect('bpi_matrix_kelas', kelas_id=selected_kelas.id)

        for section in section_configs:
            section_rows = []
            for anggota in anggota_list:
                obj = nilai_map.get(anggota.id)
                n_json = obj.nilai_json if obj and obj.nilai_json else {}
                cells = []
                scores = []
                for col in section['cols']:
                    entry = n_json.get(col['key'], {})
                    raw_nilai = entry.get('nilai') if entry.get('nilai') is not None else entry.get('avg')
                    if raw_nilai is not None and str(raw_nilai).strip() != '':
                        try:
                            val_f = float(str(raw_nilai).replace(',', '.'))
                            nilai_str = f"{val_f:g}"
                            scores.append(val_f)
                        except (ValueError, TypeError):
                            nilai_str = ''
                    else:
                        nilai_str = ''
                    cells.append({
                        'key': col['key'],
                        'nilai': nilai_str,
                        'predikat': entry.get('predikat', ''),
                    })

                average = round(sum(scores) / len(scores), 2) if scores else None
                predicate = get_koku_predikat_and_ket(average)[0] if average is not None else ''
                section_rows.append({
                    'anggota': anggota,
                    'cells': cells,
                    'rata_rata': average,
                    'predikat': predicate,
                })

            if section['cols']:
                matrix_sections.append({
                    **section,
                    'rows': section_rows,
                })

    return render(request, 'bpi/bpi_matrix.html', {
        'selected_kelas': selected_kelas,
        'kelas_list': kelas_list,
        'sem_aktif': sem_aktif,
        'skl_cols': skl_cols,
        'matrix_sections': matrix_sections,
    })


@login_required(login_url='login')
@role_required(['SUPERADMIN', 'KEPALA_SEKOLAH', 'KURIKULUM', 'WALI_KELAS', 'GURU_QURAN'])
def bpi_saran_view(request, kelas_id=None):
    """
    Halaman Input Saran BPI terintegrasi AI:
    Membaca data Matriks BPI, menghasilkan saran relevan & humanis bernilai Islami,
    lalu guru dapat mengedit dan menyetujui.
    """
    ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
    sem_aktif = Semester.objects.filter(is_active=True).first()
    kelas_list, is_full_access = _get_allowed_kelas_for_bpi(request, ta_aktif)

    requested_kelas_id = request.GET.get('kelas') or kelas_id
    if requested_kelas_id:
        selected_kelas = get_object_or_404(Kelas, id=requested_kelas_id)
        if not is_full_access and not kelas_list.filter(id=selected_kelas.id).exists():
            messages.error(request, "Anda hanya berwenang mengelola data kelas yang Anda ampu.")
            return redirect('dashboard')
    else:
        selected_kelas = kelas_list.first()

    row_data = []
    if selected_kelas and sem_aktif:
        skl_cols = _get_active_skl_columns(selected_kelas.tingkat, sem_aktif.semester)
        anggota_list = AnggotaKelas.objects.filter(kelas=selected_kelas).select_related('murid').order_by('nomor_absen', 'murid__nama_lengkap')
        nilai_map = {
            n.anggota_kelas_id: n
            for n in NilaiBPI.objects.filter(anggota_kelas__in=anggota_list, semester=sem_aktif)
        }

        if request.method == 'POST':
            action = request.POST.get('action', 'save_all')

            if action == 'generate_all':
                for anggota in anggota_list:
                    obj = nilai_map.get(anggota.id)
                    n_json = obj.nilai_json if obj and obj.nilai_json else {}
                    skl_details = [
                        {
                            'kategori': col['kategori'],
                            'no_skl': col['no_skl'],
                            'deskripsi': col['deskripsi'],
                            'label': f"{col['kategori']} ({col['no_skl']})",
                            'avg': (n_json.get(col['key']) or {}).get('avg'),
                            'predikat': (n_json.get(col['key']) or {}).get('predikat', '-'),
                        }
                        for col in skl_cols
                    ]
                    saran_text = generate_bpi_saran_ai(
                        nama_murid=anggota.murid.nama_lengkap,
                        rata_rata=float(obj.rata_rata) if obj and obj.rata_rata is not None else None,
                        predikat=obj.predikat if obj else '',
                        skl_details=skl_details,
                    )
                    NilaiBPI.objects.update_or_create(
                        anggota_kelas=anggota,
                        semester=sem_aktif,
                        defaults={
                            'saran': saran_text,
                            'is_ai_generated': True,
                            'is_approved': False,
                        },
                    )
                messages.success(request, f"Draft Saran BPI berbasis AI untuk Kelas {selected_kelas.nama} berhasil dibuat. Silakan tinjau, sunting, dan setujui.")
                return redirect('bpi_saran_input', kelas_id=selected_kelas.id)

            elif action.startswith('generate_one_'):
                target_id = int(action.replace('generate_one_', ''))
                anggota = get_object_or_404(AnggotaKelas, id=target_id, kelas=selected_kelas)
                obj = nilai_map.get(anggota.id)
                n_json = obj.nilai_json if obj and obj.nilai_json else {}
                skl_details = [
                    {
                        'kategori': col['kategori'],
                        'no_skl': col['no_skl'],
                        'deskripsi': col['deskripsi'],
                        'label': f"{col['kategori']} ({col['no_skl']})",
                        'avg': (n_json.get(col['key']) or {}).get('avg'),
                        'predikat': (n_json.get(col['key']) or {}).get('predikat', '-'),
                    }
                    for col in skl_cols
                ]
                saran_text = generate_bpi_saran_ai(
                    nama_murid=anggota.murid.nama_lengkap,
                    rata_rata=float(obj.rata_rata) if obj and obj.rata_rata is not None else None,
                    predikat=obj.predikat if obj else '',
                    skl_details=skl_details,
                )
                NilaiBPI.objects.update_or_create(
                    anggota_kelas=anggota,
                    semester=sem_aktif,
                    defaults={
                        'saran': saran_text,
                        'is_ai_generated': True,
                        'is_approved': False,
                    },
                )
                messages.success(request, f"Draft Saran AI untuk '{anggota.murid.nama_lengkap}' berhasil dibuat.")
                return redirect('bpi_saran_input', kelas_id=selected_kelas.id)

            else:
                # save_all: simpan editan guru dan status persetujuan
                for anggota in anggota_list:
                    saran_val = request.POST.get(f"saran_{anggota.id}", "").strip()
                    approved = request.POST.get(f"approve_{anggota.id}") == 'on'
                    NilaiBPI.objects.update_or_create(
                        anggota_kelas=anggota,
                        semester=sem_aktif,
                        defaults={
                            'saran': saran_val,
                            'is_approved': approved,
                        },
                    )
                messages.success(request, f"Saran BPI dan status persetujuan Kelas {selected_kelas.nama} berhasil disimpan.")
                return redirect('bpi_saran_input', kelas_id=selected_kelas.id)

        for anggota in anggota_list:
            obj = nilai_map.get(anggota.id)
            row_data.append({
                'anggota': anggota,
                'rata_rata': obj.rata_rata if obj else None,
                'predikat': obj.predikat if obj else '',
                'saran': obj.saran if obj else '',
                'is_ai': obj.is_ai_generated if obj else False,
                'is_approved': obj.is_approved if obj else False,
            })

    return render(request, 'bpi/bpi_saran.html', {
        'selected_kelas': selected_kelas,
        'kelas_list': kelas_list,
        'sem_aktif': sem_aktif,
        'row_data': row_data,
    })
