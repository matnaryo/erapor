from django import forms
from django.contrib.auth.models import User
from .models import Sekolah, Pendidik

INPUT_CLASS = 'w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500'
FILE_CLASS = 'w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-emerald-50 file:text-emerald-700 hover:file:bg-emerald-100'


class SekolahForm(forms.ModelForm):
    class Meta:
        model = Sekolah
        fields = [
            'nama', 'npsn', 'nss', 'alamat',
            'desa_kelurahan', 'kecamatan', 'kabupaten_kota', 'provinsi', 'kode_pos',
            'telepon', 'website', 'email',
            'kepala_sekolah_nama', 'kepala_sekolah_nip',
            'logo_sekolah', 'kop_sekolah',
        ]
        widgets = {
            'nama': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'npsn': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'nss': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'alamat': forms.Textarea(attrs={'class': INPUT_CLASS, 'rows': 2}),
            'desa_kelurahan': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'kecamatan': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'kabupaten_kota': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'provinsi': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'kode_pos': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'telepon': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Contoh: (0274) 868xxx'}),
            'website': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Contoh: https://sditlhs.sch.id'}),
            'email': forms.EmailInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Contoh: info@sditlhs.sch.id'}),
            'kepala_sekolah_nama': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'kepala_sekolah_nip': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'logo_sekolah': forms.ClearableFileInput(attrs={'class': FILE_CLASS}),
            'kop_sekolah': forms.ClearableFileInput(attrs={'class': FILE_CLASS}),
        }


class PendidikForm(forms.ModelForm):
    username = forms.CharField(
        max_length=150,
        required=False,
        label="Username Login",
        widget=forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Contoh: ustadz.ahmad'}),
    )
    password = forms.CharField(
        required=False,
        label="Kata Sandi",
        widget=forms.PasswordInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Kosongkan jika tidak diubah'}),
    )

    class Meta:
        model = Pendidik
        fields = [
            'nama_lengkap', 'email', 'nip', 'niy', 'role',
            'jenis_kelamin', 'no_hp', 'tanda_tangan_digital', 'is_active',
        ]
        widgets = {
            'nama_lengkap': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'email': forms.EmailInput(attrs={'class': INPUT_CLASS, 'placeholder': 'nama@sekolah.sch.id'}),
            'nip': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'niy': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'role': forms.Select(attrs={'class': INPUT_CLASS}),
            'jenis_kelamin': forms.Select(attrs={'class': INPUT_CLASS}),
            'no_hp': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'tanda_tangan_digital': forms.ClearableFileInput(attrs={'class': FILE_CLASS}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-emerald-600 rounded border-slate-300 focus:ring-emerald-500'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.user_id:
            self.fields['username'].initial = self.instance.user.username
            self.fields['username'].disabled = True
        else:
            self.fields['username'].required = True
            self.fields['password'].required = True
            self.fields['password'].widget.attrs['placeholder'] = 'Minimal 6 karakter'

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()
        if not (self.instance and self.instance.pk):
            if User.objects.filter(username=username).exists():
                raise forms.ValidationError(f"Username '{username}' sudah digunakan.")
        return username


class UserManageForm(forms.ModelForm):
    password = forms.CharField(
        required=False,
        label="Kata Sandi Baru",
        widget=forms.PasswordInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Kosongkan jika tidak ingin mengubah sandi'}),
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_active', 'is_staff']
        widgets = {
            'username': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'first_name': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'last_name': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'email': forms.EmailInput(attrs={'class': INPUT_CLASS}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-emerald-600 rounded border-slate-300 focus:ring-emerald-500'}),
            'is_staff': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-emerald-600 rounded border-slate-300 focus:ring-emerald-500'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not (self.instance and self.instance.pk):
            self.fields['password'].required = True
            self.fields['password'].widget.attrs['placeholder'] = 'Minimal 6 karakter'
