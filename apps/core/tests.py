from io import BytesIO
import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from apps.core.models import Sekolah, Pendidik
from apps.master_akademik.models import TahunAjaran, Semester, Fase, Kelas, Murid, AnggotaKelas
from apps.kurikulum.models import MataPelajaran, PembelajaranKelas
import datetime

class AuthAndDashboardTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.sekolah = Sekolah.objects.create(
            nama="SD Islam Terpadu Luqman Al Hakim Sleman",
            npsn="20401127",
            titimangsa_default="Sleman"
        )
        self.user = User.objects.create_user(
            username='irsyad_wali',
            password='bismillah123',
            first_name='Muhammad Nur Irsyad'
        )
        self.pendidik = Pendidik.objects.create(
            user=self.user,
            nama_lengkap='Muhammad Nur Irsyad Maulana, S.Pd.',
            role='WALI_KELAS'
        )
        self.ta = TahunAjaran.objects.create(
            nama='2026/2027',
            tanggal_mulai=datetime.date(2026, 7, 1),
            tanggal_selesai=datetime.date(2027, 6, 30),
            is_active=True
        )
        self.sem = Semester.objects.create(
            tahun_ajaran=self.ta,
            semester=1,
            titimangsa_tanggal=datetime.date(2026, 12, 18),
            is_active=True
        )
        self.fase_a = Fase.objects.create(kode='A', nama='Fase A')
        self.kelas = Kelas.objects.create(
            tahun_ajaran=self.ta,
            fase=self.fase_a,
            tingkat=1,
            nama='I',
            wali_kelas=self.pendidik
        )

    def test_login_page_renders_cleanly(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'e-Rapor eLHaEs')
        self.assertContains(response, 'SD Islam Terpadu Luqman Al Hakim Sleman')

    def test_login_success_and_dashboard_access(self):
        login_response = self.client.post(reverse('login'), {
            'username': 'irsyad_wali',
            'password': 'bismillah123'
        }, follow=True)
        self.assertEqual(login_response.status_code, 200)
        self.assertContains(login_response, 'Ahlan wa Sahlan')
        self.assertContains(login_response, 'Wali Kelas')
        self.assertContains(login_response, 'Kelas I')

    def test_unauthenticated_dashboard_redirects_to_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith('/login/'))

    def test_logout(self):
        self.client.login(username='irsyad_wali', password='bismillah123')
        response = self.client.get(reverse('logout'), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Anda telah keluar')

    def test_wali_kelas_has_no_rombel_dropdown_selectors(self):
        # Buat kelas lain agar terbukti dropdown rombel tidak muncul bagi wali kelas
        Kelas.objects.create(
            tahun_ajaran=self.ta,
            fase=self.fase_a,
            tingkat=2,
            nama='II Umar bin Khattab',
            wali_kelas=None
        )
        self.client.login(username='irsyad_wali', password='bismillah123')

        # 1. Matriks Nilai Rapor
        res = self.client.get(reverse('nilai_matrix'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('<select name="kelas"', html)
        self.assertIn('Rombel Anda:', html)
        self.assertIn('Kelas I', html)

        # 2. Matriks Kokurikuler
        res = self.client.get(reverse('kokurikuler_matrix'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('<select name="kelas"', html)

        # 3. Matriks Ekstrakurikuler
        res = self.client.get(reverse('ekskul_matrix'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('<select name="kelas"', html)

        # 4. Matriks Prestasi Murid
        res = self.client.get(reverse('prestasi_matrix'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('<select name="kelas"', html)

        # 5. Leger Nilai Excel
        res = self.client.get(reverse('export_import_center'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('<select name="kelas"', html)

        # 6. Buku Induk Murid
        res = self.client.get(reverse('murid_list'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('<select name="kelas"', html)

        # 7. Catatan Wali Kelas
        res = self.client.get(reverse('catatan_wali_input', kwargs={'kelas_id': self.kelas.id}))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('id="selectRombelManual"', html)

        # 8. Asisten AI Catatan Kelas
        res = self.client.get(reverse('ai_generate_notes_kelas', kwargs={'kelas_id': self.kelas.id}))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertNotIn('id="selectRombelAI"', html)

        # 9. Form Tambah Murid (Hanya kelas binaan yang dapat dipilih)
        res = self.client.get(reverse('murid_create'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertIn('Kelas I', html)
        self.assertNotIn('II Umar bin Khattab', html)

        # 10. Menu Rombel / Kelas (/akademik/kelas/)
        res = self.client.get(reverse('kelas_list'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        self.assertIn('Kelas I', html)
        self.assertNotIn('II Umar bin Khattab', html)
        self.assertIn('Rombel Kelas Binaan Saya', html)

    def test_guru_mapel_menu_and_access_restrictions(self):
        user_mapel = User.objects.create_user(
            username='guru_mapel',
            password='password123',
            first_name='Ustadz Mapel'
        )
        Pendidik.objects.create(
            user=user_mapel,
            nama_lengkap='Ustadz Mapel, S.Pd.',
            role='GURU_MAPEL'
        )
        self.client.login(username='guru_mapel', password='password123')
        
        # 1. Cek tampilan sidebar navigasi
        dash_res = self.client.get(reverse('dashboard'))
        self.assertEqual(dash_res.status_code, 200)
        html = dash_res.content.decode('utf-8')
        
        # Menu yang WAJIB disembunyikan untuk Guru Mapel
        self.assertNotIn('Input Prestasi', html)
        self.assertNotIn('Leger Nilai', html)
        self.assertNotIn('Data Murid', html)
        self.assertNotIn('Data Kelas', html)
        
        # Menu yang WAJIB tampil untuk Guru Mapel
        self.assertIn('11 Mata Pelajaran', html)
        self.assertIn('Tujuan Pembelajaran', html)
        self.assertIn('Matriks Intrakurikuler', html)

        # 2. Cek proteksi akses URL langsung
        murid = Murid.objects.create(
            nama_lengkap="Murid Uji",
            nis="2601099",
            nisn="0151239999",
            jenis_kelamin="L",
            tempat_lahir="Sleman",
            tanggal_lahir=datetime.date(2019, 1, 1)
        )
        anggota = AnggotaKelas.objects.create(kelas=self.kelas, murid=murid, nomor_absen=1)

        self.assertEqual(self.client.get(reverse('kelas_list')).status_code, 302)
        self.assertEqual(self.client.get(reverse('murid_list')).status_code, 302)
        self.assertEqual(self.client.get(reverse('kokurikuler_input', kwargs={'kelas_id': self.kelas.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('ekskul_matrix_kelas', kwargs={'kelas_id': self.kelas.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('prestasi_matrix_kelas', kwargs={'kelas_id': self.kelas.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('ekskul_prestasi_kelas', kwargs={'kelas_id': self.kelas.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('ekskul_prestasi_input', kwargs={'anggota_id': anggota.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('rekap_absen_input', kwargs={'kelas_id': self.kelas.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('catatan_wali_input', kwargs={'kelas_id': self.kelas.id})).status_code, 302)
        self.assertEqual(self.client.get(reverse('class_print_list', kwargs={'kelas_id': self.kelas.id})).status_code, 302)

    def test_guru_mapel_only_sees_assigned_mupel(self):
        user_mapel = User.objects.create_user(username='guru_mtk', password='password123')
        pendidik_mapel = Pendidik.objects.create(
            user=user_mapel,
            nama_lengkap='Guru Matematika, S.Pd.',
            role='GURU_MAPEL'
        )
        mupel_mtk = MataPelajaran.objects.create(kode='MTK', nama='Matematika', urutan=4, kategori='UMUM')
        mupel_pkn = MataPelajaran.objects.create(kode='PKN', nama='Pendidikan Pancasila', urutan=2, kategori='UMUM')
        
        pem_mtk = PembelajaranKelas.objects.create(
            kelas=self.kelas,
            mata_pelajaran=mupel_mtk,
            guru_pengampu=pendidik_mapel,
            semester=self.sem
        )
        pem_pkn = PembelajaranKelas.objects.create(
            kelas=self.kelas,
            mata_pelajaran=mupel_pkn,
            guru_pengampu=self.pendidik,
            semester=self.sem
        )

        self.client.login(username='guru_mtk', password='password123')

        # 1. Pada halaman Mata Pelajaran (mupel_list), hanya mupel yang diampu (MTK) yang tampil
        res_mupel = self.client.get(reverse('mupel_list'))
        self.assertEqual(res_mupel.status_code, 200)
        self.assertContains(res_mupel, 'Matematika')
        self.assertNotContains(res_mupel, 'Pendidikan Pancasila')

        # 2. Pada halaman TP (tp_list), dropdown mupel hanya berisi mupel yang diampu
        res_tp = self.client.get(reverse('tp_list'))
        self.assertEqual(res_tp.status_code, 200)
        tp_mupel_list = list(res_tp.context['mupel_list'])
        self.assertIn(mupel_mtk, tp_mupel_list)
        self.assertNotIn(mupel_pkn, tp_mupel_list)

        # 3. Pada halaman Matriks Nilai (nilai_matrix), hanya jadwal pembelajaran MTK yang muncul
        res_matrix = self.client.get(reverse('nilai_matrix'))
        self.assertEqual(res_matrix.status_code, 200)
        matrix_pem_list = list(res_matrix.context['pembelajaran_list'])
        self.assertIn(pem_mtk, matrix_pem_list)
        self.assertNotIn(pem_pkn, matrix_pem_list)

        # 4. Guru mapel tidak boleh mengakses input nilai mupel yang tidak diampunya
        res_input_pkn = self.client.get(reverse('nilai_mupel_input', kwargs={'pembelajaran_id': pem_pkn.id}))
        self.assertEqual(res_input_pkn.status_code, 302)

    def test_dashboard_stats_for_wali_kelas_and_guru_mapel(self):
        # Buat murid untuk kelas binaan Wali Kelas (self.kelas)
        m1 = Murid.objects.create(
            nama_lengkap="Murid Satu", nis="101", nisn="201", jenis_kelamin="L",
            tempat_lahir="Sleman", tanggal_lahir=datetime.date(2019, 1, 1), is_active=True
        )
        m2 = Murid.objects.create(
            nama_lengkap="Murid Dua", nis="102", nisn="202", jenis_kelamin="P",
            tempat_lahir="Sleman", tanggal_lahir=datetime.date(2019, 2, 2), is_active=True
        )
        AnggotaKelas.objects.create(kelas=self.kelas, murid=m1, nomor_absen=1)
        AnggotaKelas.objects.create(kelas=self.kelas, murid=m2, nomor_absen=2)

        # Buat kelas lain dan murid lain
        kelas_lain = Kelas.objects.create(
            tahun_ajaran=self.ta, fase=self.fase_a, tingkat=2, nama="2C", wali_kelas=None
        )
        m3 = Murid.objects.create(
            nama_lengkap="Murid Tiga", nis="103", nisn="203", jenis_kelamin="P",
            tempat_lahir="Sleman", tanggal_lahir=datetime.date(2018, 3, 3), is_active=True
        )
        AnggotaKelas.objects.create(kelas=kelas_lain, murid=m3, nomor_absen=1)

        # 1. Login sebagai Wali Kelas (irsyad_wali mengampu self.kelas saja)
        self.client.login(username='irsyad_wali', password='bismillah123')
        res_wali = self.client.get(reverse('dashboard'))
        self.assertEqual(res_wali.status_code, 200)
        self.assertEqual(res_wali.context['total_kelas'], 1)
        self.assertEqual(res_wali.context['total_murid'], 2)
        self.assertEqual(res_wali.context['label_murid'], "Murid Diampu")
        self.assertEqual(res_wali.context['label_kelas'], "Kelas Binaan")

        # 2. Login sebagai Guru Mapel (hanya mengampu kelas_lain)
        user_gm = User.objects.create_user(username='guru_ipa', password='password123')
        pendidik_gm = Pendidik.objects.create(
            user=user_gm, nama_lengkap='Guru IPA, S.Pd.', role='GURU_MAPEL'
        )
        mupel_ipa = MataPelajaran.objects.create(kode='IPA', nama='IPAS', urutan=5, kategori='UMUM')
        PembelajaranKelas.objects.create(
            kelas=kelas_lain, mata_pelajaran=mupel_ipa, guru_pengampu=pendidik_gm, semester=self.sem
        )

        self.client.login(username='guru_ipa', password='password123')
        res_gm = self.client.get(reverse('dashboard'))
        self.assertEqual(res_gm.status_code, 200)
        self.assertEqual(res_gm.context['total_kelas'], 1)  # Hanya kelas_lain
        self.assertEqual(res_gm.context['total_murid'], 1)  # Hanya m3
        self.assertEqual(res_gm.context['label_murid'], "Murid Diampu")
        self.assertEqual(res_gm.context['label_kelas'], "Kelas Diampu")

        # 3. Guru Mapel ditugaskan mengajar juga di self.kelas
        PembelajaranKelas.objects.create(
            kelas=self.kelas, mata_pelajaran=mupel_ipa, guru_pengampu=pendidik_gm, semester=self.sem
        )
        res_gm2 = self.client.get(reverse('dashboard'))
        self.assertEqual(res_gm2.context['total_kelas'], 2)  # self.kelas dan kelas_lain
        self.assertEqual(res_gm2.context['total_murid'], 3)  # m1, m2, m3

        # 4. Login sebagai Superadmin (melihat total seluruh sekolah)
        admin_user = User.objects.create_superuser(username='admin_boss', password='password123')
        Pendidik.objects.create(user=admin_user, nama_lengkap='Pak Admin', role='SUPERADMIN')
        self.client.login(username='admin_boss', password='password123')
        res_admin = self.client.get(reverse('dashboard'))
        self.assertEqual(res_admin.context['total_kelas'], 2)
        self.assertEqual(res_admin.context['total_murid'], 3)
        self.assertEqual(res_admin.context['label_murid'], "Total Murid")
        self.assertEqual(res_admin.context['label_kelas'], "Rombel / Kelas")


class FrontendMasterDataTest(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(username='super_admin', password='password123')
        self.admin_pendidik = Pendidik.objects.create(
            user=self.admin_user, nama_lengkap='Super Admin', role='SUPERADMIN'
        )
        self.guru_user = User.objects.create_user(username='wali_biasa', password='password123')
        self.guru_pendidik = Pendidik.objects.create(
            user=self.guru_user, nama_lengkap='Wali Kelas', role='WALI_KELAS'
        )
        self.ta = TahunAjaran.objects.create(
            nama='2026/2027',
            tanggal_mulai=datetime.date(2026, 7, 13),
            tanggal_selesai=datetime.date(2027, 6, 20),
            is_active=True
        )
        self.sem = Semester.objects.create(
            tahun_ajaran=self.ta, semester=1,
            titimangsa_tanggal=datetime.date(2026, 12, 18), is_active=True
        )
        self.fase = Fase.objects.create(kode='A', nama='Fase A')
        self.kelas = Kelas.objects.create(
            tahun_ajaran=self.ta, fase=self.fase, tingkat=1, nama='1A', wali_kelas=self.guru_pendidik
        )
        self.mupel = MataPelajaran.objects.create(kode='PAI', nama='Pendidikan Agama Islam', urutan=1, kategori='UMUM')

    def test_non_superadmin_blocked_from_admin_master_pages(self):
        self.client.login(username='wali_biasa', password='password123')
        for url_name in ['sekolah_profil', 'tahun_ajaran_list', 'user_list', 'guru_list', 'plotting_guru']:
            res = self.client.get(reverse(url_name))
            self.assertEqual(res.status_code, 302, f"{url_name} should redirect non-superadmin")

    def test_superadmin_can_manage_all_five_frontend_pages(self):
        self.client.login(username='super_admin', password='password123')

        # 1. Profil Sekolah
        res_profil = self.client.post(reverse('sekolah_profil'), {
            'nama': 'SDIT LHS Test',
            'npsn': '20401127',
            'alamat': 'Sleman',
            'desa_kelurahan': 'Sariharjo',
            'kecamatan': 'Ngaglik',
            'kabupaten_kota': 'Sleman',
            'provinsi': 'D.I. Yogyakarta',
            'kode_pos': '55581',
            'telepon': '(0274) 868123',
            'website': 'https://sditlhs.sch.id',
            'email': 'info@sditlhs.sch.id',
            'kepala_sekolah_nama': 'Ustadz Kepala',
            'kepala_sekolah_nip': '12345',
        })
        self.assertEqual(res_profil.status_code, 302)
        self.assertEqual(Sekolah.objects.first().nama, 'SDIT LHS Test')
        self.assertEqual(Sekolah.objects.first().telepon, '(0274) 868123')
        self.assertEqual(Sekolah.objects.first().website, 'https://sditlhs.sch.id')
        self.assertEqual(Sekolah.objects.first().email, 'info@sditlhs.sch.id')

        # 2. Tahun Ajaran
        res_ta = self.client.post(reverse('tahun_ajaran_list'), {
            'action': 'create_ta',
            'nama': '2027/2028',
            'tanggal_mulai': '2027-07-12',
            'tanggal_selesai': '2028-06-20',
            'titimangsa_tempat': 'Sleman',
        })
        self.assertEqual(res_ta.status_code, 302)
        self.assertTrue(TahunAjaran.objects.filter(nama='2027/2028').exists())

        # 3. Manajemen Pengguna
        res_user = self.client.post(reverse('user_create'), {
            'username': 'operator_baru',
            'first_name': 'Operator',
            'last_name': 'Sekolah',
            'email': 'op@example.com',
            'password': 'password123',
            'is_active': 'on',
        })
        self.assertEqual(res_user.status_code, 302)
        self.assertTrue(User.objects.filter(username='operator_baru').exists())

        # 4. Data Guru
        res_guru = self.client.post(reverse('guru_create'), {
            'nama_lengkap': 'Ustadz Baru, S.Pd.',
            'username': 'ustadz_baru',
            'password': 'password123',
            'role': 'GURU_MAPEL',
            'jenis_kelamin': 'L',
            'nip': '999',
            'niy': '888',
            'no_hp': '08123456789',
            'is_active': 'on',
        })
        self.assertEqual(res_guru.status_code, 302)
        guru_baru = Pendidik.objects.get(user__username='ustadz_baru')

        # 5. Plotting Guru
        res_plot = self.client.post(f"{reverse('plotting_guru')}?kelas={self.kelas.id}", {
            'kelas_id': self.kelas.id,
            f'guru_{self.mupel.id}': guru_baru.id,
        })
        self.assertEqual(res_plot.status_code, 302)
        self.assertTrue(PembelajaranKelas.objects.filter(
            kelas=self.kelas, mata_pelajaran=self.mupel, guru_pengampu=guru_baru, semester=self.sem
        ).exists())

        # 6. Statistik Resource API & Widget di Topbar
        dash_res = self.client.get(reverse('dashboard'))
        self.assertContains(dash_res, 'sysStatsWidget')
        api_res = self.client.get(reverse('system_stats_api'))
        self.assertEqual(api_res.status_code, 200)
        stats_json = api_res.json()
        self.assertIn('cpu_percent', stats_json)
        self.assertIn('ram_percent', stats_json)
        self.assertIn('ollama_ram_mb', stats_json)
        self.assertIn('temp_c', stats_json)

        # 7. Template & Upload Excel Data Guru & Pengguna (NIPY & No WA opsional)
        res_tpl = self.client.get(reverse('guru_excel_template'))
        self.assertEqual(res_tpl.status_code, 200)
        self.assertIn('spreadsheetml', res_tpl['Content-Type'])

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Nama/Profil', 'Username', 'Email', 'Password', 'Peran', 'NIPY', 'No WA', 'Jenis Kelamin'])
        ws.append(['Ustadz Excel, S.Pd.', 'ustadz.excel', 'excel@sekolah.sch.id', 'rahasia123', 'Wali Kelas', '19900101', '0811223344', 'L'])
        ws.append(['Ustadzah Quran, S.Pd.I.', 'ustadzah.quran', '', 'rahasia123', 'Guru Quran', '', '', 'Perempuan'])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        upload_file = SimpleUploadedFile(
            'guru_import.xlsx',
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        res_up = self.client.post(reverse('guru_excel_upload'), {'excel_file': upload_file})
        self.assertEqual(res_up.status_code, 302)

        g1 = Pendidik.objects.get(user__username='ustadz.excel')
        self.assertEqual(g1.role, 'WALI_KELAS')
        self.assertEqual(g1.email, 'excel@sekolah.sch.id')
        self.assertEqual(g1.user.email, 'excel@sekolah.sch.id')
        self.assertEqual(g1.niy, '19900101')
        self.assertEqual(g1.no_hp, '0811223344')
        self.assertEqual(g1.jenis_kelamin, 'L')

        g2 = Pendidik.objects.get(user__username='ustadzah.quran')
        self.assertEqual(g2.role, 'GURU_QURAN')
        self.assertEqual(g2.email, '')
        self.assertEqual(g2.niy, '')
        self.assertEqual(g2.no_hp, '')
        self.assertEqual(g2.jenis_kelamin, 'P')
