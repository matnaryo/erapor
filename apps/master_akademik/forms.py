from django import forms
from django.db.models import Max
from apps.core.models import Pendidik
from .models import Murid, Kelas, AnggotaKelas, TahunAjaran, Fase

class MuridForm(forms.ModelForm):
    kelas_tujuan = forms.ModelChoiceField(
        queryset=Kelas.objects.none(),
        required=False,
        label="Tempatkan ke Rombel / Kelas (T.A. Aktif)",
        empty_label="-- Pilih Kelas (Opsional) --"
    )
    nomor_absen = forms.IntegerField(
        required=False,
        min_value=1,
        label="Nomor Presensi / Urut"
    )

    class Meta:
        model = Murid
        fields = [
            'nama_lengkap', 'nis', 'nisn', 'jenis_kelamin', 
            'tempat_lahir', 'tanggal_lahir', 'agama', 'pendidikan_sebelumnya',
            'alamat_lengkap', 'desa_kelurahan', 'kecamatan', 'kabupaten_kota', 'provinsi', 'kode_pos',
            'nama_ayah', 'pekerjaan_ayah', 'nama_ibu', 'pekerjaan_ibu',
            'nama_wali', 'pekerjaan_wali', 'alamat_wali', 'foto', 'is_active'
        ]
        widgets = {
            'tanggal_lahir': forms.DateInput(attrs={'type': 'date'}),
            'alamat_lengkap': forms.Textarea(attrs={'rows': 2}),
            'alamat_wali': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, user=None, target_kelas=None, **kwargs):
        super().__init__(*args, **kwargs)
        base_classes = "w-full px-3 py-2 text-xs bg-slate-50 border border-slate-300 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 focus:bg-white transition outline-none"
        for field_name, field in self.fields.items():
            if field_name not in ['is_active']:
                field.widget.attrs['class'] = base_classes
            if field_name == 'is_active':
                field.widget.attrs['class'] = 'rounded text-emerald-600 focus:ring-emerald-500 h-4 w-4'

        ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
        if user and hasattr(user, 'profil_pendidik') and user.profil_pendidik.role == 'WALI_KELAS':
            kelas_wali = user.profil_pendidik.kelas_asuhan.filter(tahun_ajaran=ta_aktif) if ta_aktif else user.profil_pendidik.kelas_asuhan.all()
            self.fields['kelas_tujuan'].queryset = kelas_wali.order_by('tingkat', 'nama')


class KelasForm(forms.ModelForm):
    class Meta:
        model = Kelas
        fields = ['tahun_ajaran', 'fase', 'tingkat', 'nama', 'wali_kelas']
        widgets = {
            'tingkat': forms.Select(choices=[(i, f'Kelas {i}') for i in range(1, 7)]),
            'nama': forms.TextInput(attrs={'placeholder': 'Contoh: 1A, 2B, 3C'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        base_classes = "w-full px-3 py-2 text-xs bg-white border border-slate-300 rounded-lg focus:ring-2 focus:ring-emerald-500 focus:outline-none"
        for field in self.fields.values():
            field.widget.attrs['class'] = base_classes
        self.fields['fase'].label_from_instance = lambda obj: f"Fase {obj.kode}"
        self.fields['wali_kelas'].queryset = Pendidik.objects.filter(is_active=True).order_by('nama_lengkap')
        self.fields['wali_kelas'].required = False
        self.fields['wali_kelas'].empty_label = "-- Belum Ditentukan --"
        if not (self.instance and self.instance.pk):
            ta_aktif = TahunAjaran.objects.filter(is_active=True).first()
            if ta_aktif:
                self.fields['tahun_ajaran'].initial = ta_aktif
            if kelas_wali.exists():
                first_k = kelas_wali.first()
                self.fields['kelas_tujuan'].initial = first_k
                max_absen = AnggotaKelas.objects.filter(kelas=first_k).aggregate(Max('nomor_absen'))['nomor_absen__max']
                self.fields['nomor_absen'].initial = (max_absen or 0) + 1
        elif ta_aktif:
            self.fields['kelas_tujuan'].queryset = Kelas.objects.filter(tahun_ajaran=ta_aktif).order_by('tingkat', 'nama')
        else:
            self.fields['kelas_tujuan'].queryset = Kelas.objects.all().order_by('tingkat', 'nama')

        if target_kelas:
            self.fields['kelas_tujuan'].initial = target_kelas
            max_absen = AnggotaKelas.objects.filter(kelas=target_kelas).aggregate(Max('nomor_absen'))['nomor_absen__max']
            self.fields['nomor_absen'].initial = (max_absen or 0) + 1
