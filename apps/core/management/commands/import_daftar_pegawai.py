import re
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import transaction
from django.utils.text import slugify
from apps.core.models import Pendidik

DAFTAR_PEGAWAI = [
    ("Arinil Janah, S.Pd.SD.", "P"),
    ("Cariyatun, S.Pd.I.", "P"),
    ("Naimah Laksmini, S.P., S.Pd.", "P"),
    ("Agus Prasetyo, S.Psi.", "L"),
    ("Hasbullah Syarif, M.Psi.", "L"),
    ("Retno Ati, S.Hum., S.Pd.", "P"),
    ("Luqy Cintya Deby, S.Pd.", "P"),
    ("Mun Faridatun Kasanah, S.Fil., S.Pd., Gr., M.Sc.", "P"),
    ("Nurul Hidayatul Wahidah, S.Pd.", "P"),
    ("Rohmat Saifudin, S.Pd.", "L"),
    ("Sri Lestari, S.Pd., M.Pd.I.", "P"),
    ("Ida Yuliana, S.E.I.", "P"),
    ("Risma Nur Amalina, S.Pd.I., M.A.", "P"),
    ("Muhammad Muslih, S.Pd.", "L"),
    ("Munifah Yeni Utami, M.Pd.", "P"),
    ("Novi Lestari, S.Pd., Gr.", "P"),
    ("Neni Ekawati, S.Ag.", "P"),
    ("Atika Nurmaningtyas, S.Pd., Gr.", "P"),
    ("Dhini Aulia, S.Pd.", "P"),
    ("Giagi Vijar Malik, S.Pd.", "L"),
    ("Akhmad Nurzaien, Lc.", "L"),
    ("Muhammad Fajar Kholilulloh, S.Pd.", "L"),
    ("Langen Pratiwi Shofianingrum, S.Pd.", "P"),
    ("Ahmad Faizal Bhakti Islami, S.Pd.", "L"),
    ("Khodijah Hurriyati, S.S., S.Pd.", "P"),
    ("Angga Tyanto, S.Pd., M.Pd.", "L"),
    ("Novi Afriadi, S.H.I., M.Pd.", "L"),
    ("Ahmad Subhan", "L"),
    ("Rufaida", "P"),
    ("Ahmad Zaky Mubarok, S.Pd.", "L"),
    ("Fahrita Yuniarti, S.Pd.", "P"),
    ("Muhammad Suyuti, S.Ag.", "L"),
    ("Anisa Fajrul Khasanah, S.Pd.", "P"),
    ("Nida Nur Auliya, S.Pd.", "P"),
    ("Assidiqi Noor Fahmi, S.Pd.", "L"),
    ("Kanthy Zukhrifah, S.Pd.", "P"),
    ("Nimas Irfanul Firdausy, S.Pd.", "P"),
    ("Rofidah Qonitah Taqiyyah, S.Psi.", "P"),
    ("Wasid Asdi, S.Ag.", "L"),
    ("Nasiroh, S.Pd.SD.", "P"),
    ("Inayah Meityastuti, S.Pd.", "P"),
    ("Lukman Fajri Kusumo, S.Pd.I.", "L"),
    ("Muhammad Nur Irsyad Maulana, S.Pd.", "L"),
    ("Dzi Yusman, S.Pd.", "L"),
    ("Heryanto, S.Psi.", "L"),
    ("Fakhruddin Natsir, S.Pd.", "L"),
    ("Nita Agustyaningsih, S.P., S.Pd.", "P"),
    ("Syafira Nur Alif, S.Pd.", "P"),
    ("Nur Alfiana, S.Pd.", "P"),
    ("Hana Adilah Zulfa", "P"),
    ("Ria Khusnul Fadlilah, S.Pd.", "P"),
    ("Ruqoyah Arifatul Hasanah", "P"),
    ("Lina Budiarti, S.Pd.", "P"),
    ("Nurul Faizah, S.Pd.", "P"),
    ("Hanifah Dzakiyah, S.Ars.", "P"),
    ("Ilma Lulu Il Maknun, S.Pd.", "P"),
    ("Ahmad Atsif Munqidz", "L"),
    ("Aida Farah Mufidah, S.Pd.", "P"),
    ("Zulkarnaen Abdul Fatah S.Pd.", "L"),
    ("Rifah Bilqisth Az Zahra", "P"),
]


def clean_base_name(name):
    """Mengambil nama utama tanpa gelar akademik."""
    n = name.split(',')[0].strip()
    n = re.sub(r'\s+S\.Pd\.?.*$', '', n, flags=re.IGNORECASE)
    n = re.sub(r'\s+M\.Pd\.?.*$', '', n, flags=re.IGNORECASE)
    return n.strip()


class Command(BaseCommand):
    help = "Memasukkan daftar pegawai/pendidik ke database dengan aturan skip jika sudah ada"

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Simulasikan proses tanpa menyimpan ke database',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        if dry_run:
            self.stdout.write(self.style.WARNING("=== MODE SIMULASI (DRY-RUN) ==="))

        existing_pendidik = list(Pendidik.objects.select_related('user').all())
        inserted_count = 0
        skipped_count = 0

        with transaction.atomic():
            for full_name, gender in DAFTAR_PEGAWAI:
                base_name = clean_base_name(full_name)
                base_lower = base_name.lower()

                # Cek apakah sudah ada di database (berdasarkan nama lengkap atau nama dasar)
                match = None
                for p in existing_pendidik:
                    if (p.nama_lengkap.lower().strip() == full_name.lower().strip() or
                            clean_base_name(p.nama_lengkap).lower() == base_lower):
                        match = p
                        break

                if match:
                    skipped_count += 1
                    # Perbarui gelar jika sebelumnya hanya M.Pd. dan sekarang S.Pd., M.Pd.I.
                    if match.nama_lengkap != full_name and not dry_run:
                        old_nama = match.nama_lengkap
                        match.nama_lengkap = full_name
                        match.save(update_fields=['nama_lengkap'])
                        self.stdout.write(
                            self.style.NOTICE(f"[UPDATE GELAR] {old_nama} -> {full_name} (ID: {match.id})")
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(f"[SKIP] '{full_name}' sudah terdaftar (ID: {match.id}, User: {match.user.username})")
                        )
                    continue

                # Buat username unik
                base_username = slugify(base_name).replace('-', '_')
                username = base_username
                counter = 1
                while User.objects.filter(username=username).exists():
                    counter += 1
                    username = f"{base_username}_{counter}"

                if not dry_run:
                    user_obj = User.objects.create_user(
                        username=username,
                        password='bismillah123',
                        first_name=base_name[:30],
                        email=f"{username}@sdit-lhs.sch.id",
                        is_staff=False,
                        is_superuser=False
                    )

                    pendidik_obj = Pendidik.objects.create(
                        user=user_obj,
                        nama_lengkap=full_name,
                        role='GURU_MAPEL',
                        jenis_kelamin=gender,
                        is_active=True
                    )
                    # Tambahkan ke cache lokal agar tidak duplikat di iterasi berikutnya
                    existing_pendidik.append(pendidik_obj)

                inserted_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f"[TAMBAH] '{full_name}' (JK: {gender}, User: {username})")
                )

            if dry_run:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING("Simulasi selesai. Seluruh perubahan di-rollback (tidak ada data yang tersimpan)."))

        self.stdout.write(self.style.SUCCESS(
            f"\nRingkasan: Total {inserted_count} pegawai baru, {skipped_count} pegawai sudah ada (dilewati)."
        ))
