from django.db import models
from apps.master_akademik.models import AnggotaKelas, Semester


class SKLBPI(models.Model):
    """
    Standar Kompetensi Lulusan (SKL) Bina Pribadi Islami (BPI),
    terbagi menjadi kategori Kognitif dan Praktik (maksimal 20 baris per kategori/tingkat/semester).
    """
    KATEGORI_CHOICES = [
        ('KOGNITIF', 'Kognitif'),
        ('PRAKTIK', 'Praktik'),
    ]

    kategori = models.CharField(max_length=10, choices=KATEGORI_CHOICES)
    tingkat = models.IntegerField(verbose_name="Tingkat Kelas (1-6)")
    semester = models.IntegerField(choices=[(1, 'Semester 1'), (2, 'Semester 2')], default=1)
    nomor = models.IntegerField(verbose_name="Nomor Urut (1-20)")
    no_skl = models.CharField(max_length=50, verbose_name="NO SKL")
    deskripsi = models.TextField(blank=True, verbose_name="Deskripsi Capaian BPI")

    class Meta:
        verbose_name = "SKL BPI"
        verbose_name_plural = "SKL BPI"
        unique_together = ['kategori', 'tingkat', 'semester', 'nomor']
        ordering = ['kategori', 'tingkat', 'semester', 'nomor']

    def __str__(self):
        return f"[{self.get_kategori_display()}] Kelas {self.tingkat} Sem {self.semester} - {self.no_skl}"


class NilaiBPI(models.Model):
    """
    Nilai Matriks BPI (Skala 1-4 seperti Kokurikuler) dan Saran BPI per murid per semester.
    """
    anggota_kelas = models.ForeignKey(AnggotaKelas, on_delete=models.CASCADE, related_name='bpi_nilai_list')
    semester = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name='bpi_nilai_list')
    nilai_json = models.JSONField(default=dict, blank=True, verbose_name="Rincian Nilai SKL BPI (JSON)")
    rata_rata = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    predikat = models.CharField(max_length=2, blank=True)
    saran = models.TextField(blank=True, verbose_name="Saran BPI")
    is_ai_generated = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False, verbose_name="Disetujui Guru")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Nilai & Saran BPI"
        verbose_name_plural = "Nilai & Saran BPI"
        unique_together = ['anggota_kelas', 'semester']
        ordering = ['anggota_kelas__nomor_absen']

    def __str__(self):
        return f"BPI {self.anggota_kelas.murid.nama_lengkap} ({self.predikat or '-'})"
