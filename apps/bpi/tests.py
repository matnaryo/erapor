import datetime
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from apps.core.models import Pendidik
from apps.master_akademik.models import TahunAjaran, Semester, Fase, Kelas, Murid, AnggotaKelas
from .models import SKLBPI, NilaiBPI


class BPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='guru_quran_test', password='password123')
        self.pendidik = Pendidik.objects.create(
            user=self.user, nama_lengkap='Ustadz Quran', role='GURU_QURAN'
        )
        self.ta = TahunAjaran.objects.create(
            nama='2026/2027',
            tanggal_mulai=datetime.date(2026, 7, 13),
            tanggal_selesai=datetime.date(2027, 6, 20),
            is_active=True,
        )
        self.sem = Semester.objects.create(
            tahun_ajaran=self.ta, semester=1,
            titimangsa_tanggal=datetime.date(2026, 12, 18), is_active=True,
        )
        self.fase = Fase.objects.create(kode='A', nama='Fase A')
        self.kelas = Kelas.objects.create(
            tahun_ajaran=self.ta, fase=self.fase, tingkat=1, nama='1A', wali_kelas=self.pendidik
        )
        self.murid = Murid.objects.create(
            nama_lengkap='Ahmad Fatih', nis='2601', nisn='0159990001',
            jenis_kelamin='L', tempat_lahir='Sleman', tanggal_lahir=datetime.date(2019, 5, 1),
        )
        self.anggota = AnggotaKelas.objects.create(kelas=self.kelas, murid=self.murid, nomor_absen=1)
        self.client.login(username='guru_quran_test', password='password123')

    def test_kognitif_and_praktik_skl_save_and_label(self):
        res_get = self.client.get(reverse('bpi_kognitif_list'))
        self.assertEqual(res_get.status_code, 200)
        self.assertContains(res_get, 'NO SKL')

        res_post = self.client.post(f"{reverse('bpi_kognitif_list')}?tingkat=1&sem=1", {
            'skl_1_no': 'SKL-K1',
            'skl_1_deskripsi': 'Menghafal doa sebelum dan sesudah belajar',
            'skl_2_no': 'SKL-K2',
            'skl_2_deskripsi': 'Mengenal rukun iman dan rukun Islam',
        })
        self.assertEqual(res_post.status_code, 302)
        self.assertEqual(SKLBPI.objects.filter(kategori='KOGNITIF', tingkat=1, semester=1).count(), 2)

        res_prak = self.client.post(f"{reverse('bpi_praktik_list')}?tingkat=1&sem=1", {
            'skl_1_no': 'SKL-P1',
            'skl_1_deskripsi': 'Mempraktikkan wudhu dengan tertib',
        })
        self.assertEqual(res_prak.status_code, 302)
        self.assertEqual(SKLBPI.objects.filter(kategori='PRAKTIK', tingkat=1, semester=1).count(), 1)

    def test_bpi_matrix_and_saran_ai_edit_approve(self):
        SKLBPI.objects.create(kategori='KOGNITIF', tingkat=1, semester=1, nomor=1, no_skl='SKL-K1', deskripsi='Hafal doa harian')
        SKLBPI.objects.create(kategori='PRAKTIK', tingkat=1, semester=1, nomor=1, no_skl='SKL-P1', deskripsi='Tertib berwudhu')

        matrix_url = reverse('bpi_matrix_kelas', kwargs={'kelas_id': self.kelas.id})
        res_m = self.client.post(matrix_url, {
            f'murid_{self.anggota.id}_KOG_1': '3.5',
            f'murid_{self.anggota.id}_PRA_1': '3.3',
        })
        self.assertEqual(res_m.status_code, 302)
        nbpi = NilaiBPI.objects.get(anggota_kelas=self.anggota, semester=self.sem)
        self.assertEqual(nbpi.predikat, 'A')
        self.assertAlmostEqual(float(nbpi.rata_rata), 3.4, places=2)

        # Pastikan nilai desimal di-render pakai titik (bukan koma id-id) pada input number
        res_m_get = self.client.get(matrix_url)
        self.assertContains(res_m_get, 'value="3.5"')
        self.assertContains(res_m_get, 'value="3.3"')
        self.assertContains(res_m_get, 'KOG.SKL-K1')
        self.assertContains(res_m_get, 'PRA.SKL-P1')
        self.assertContains(res_m_get, 'Kognitif')
        self.assertContains(res_m_get, 'Praktik')

        # Generate AI Saran (mock response Ollama agar test cepat & deterministik)
        saran_url = reverse('bpi_saran_input', kwargs={'kelas_id': self.kelas.id})
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'response': 'Alhamdulillaah, ananda Ahmad Fatih istiqomah dalam ibadah dan berakhlak mulia.'
        }
        with patch('apps.bpi.ai_service.requests.post', return_value=mock_resp):
            res_ai = self.client.post(saran_url, {'action': 'generate_all'})
        self.assertEqual(res_ai.status_code, 302)
        nbpi.refresh_from_db()
        self.assertTrue(nbpi.is_ai_generated)
        self.assertTrue(len(nbpi.saran) > 20)
        self.assertFalse(nbpi.is_approved)

        # Edit & Approve
        res_save = self.client.post(saran_url, {
            'action': 'save_all',
            f'saran_{self.anggota.id}': 'Alhamdulillaah, ananda istiqomah sholat dan beradab baik.',
            f'approve_{self.anggota.id}': 'on',
        })
        self.assertEqual(res_save.status_code, 302)
        nbpi.refresh_from_db()
        self.assertTrue(nbpi.is_approved)
        self.assertIn('istiqomah', nbpi.saran)
