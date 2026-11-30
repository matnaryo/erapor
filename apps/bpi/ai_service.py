import logging
import re
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def _build_bpi_fallback_saran(nama_murid, rata_rata, predikat, unggul_list, bimbingan_list):
    """
    Fallback saran BPI yang hangat, humanis, dan bernilai Islami
    berdasarkan capaian Matriks BPI murid.
    """
    unggul_text = ", ".join(unggul_list[:2]) if unggul_list else "pembiasaan ibadah dan adab harian"
    bimbingan_text = ", ".join(bimbingan_list[:2]) if bimbingan_list else ""

    if predikat in ['A', 'B'] or (rata_rata is not None and rata_rata >= 2.80):
        pembuka = (
            f"Alhamdulillaah, ananda {nama_murid} menunjukkan perkembangan Bina Pribadi Islami (BPI) yang { 'sangat baik' if predikat == 'A' else 'baik' } "
            f"dengan capaian menonjol pada {unggul_text}."
        )
        tindak_lanjut = (
            f" Terus jaga istiqomah dalam sholat tepat waktu, tilawah Al-Qur'an, dan berbakti kepada orang tua. "
        )
        if bimbingan_text:
            tindak_lanjut += f"Dengan pendampingan lembut di rumah dan sekolah, kemampuan pada {bimbingan_text} insyaAllah akan semakin matang."
        else:
            tindak_lanjut += "Semoga Allah SWT senantiasa memberkahi langkah ananda menjadi generasi shalih, berakhlakul karimah, dan membanggakan keluarga."
        return pembuka + tindak_lanjut
    else:
        pembuka = (
            f"Ananda {nama_murid} memiliki semangat belajar yang baik dalam pembinaan BPI, khususnya mulai terlihat pada {unggul_text}."
        )
        fokus = bimbingan_text or "pembiasaan ibadah harian dan adab Islami"
        return (
            f"{pembuka} Ananda perlu bimbingan dan teladan yang penuh kasih sayang secara konsisten pada aspek {fokus}. "
            f"Mari bersama-sama menguatkan pembiasaan sholat, murojaah, serta sikap santun di rumah agar tumbuh menjadi pribadi yang beriman dan berakhlak mulia."
        )


def generate_bpi_saran_ai(nama_murid, rata_rata, predikat, skl_details, timeout=120):
    """
    Menghasilkan saran BPI yang relevan, humanis, dan sarat nilai-nilai Islami
    berdasarkan data Matriks BPI murid menggunakan Ollama lokal (dengan fallback cerdas).
    """
    unggul_list = [d['label'] for d in skl_details if d.get('avg') is not None and d['avg'] >= 3.0]
    bimbingan_list = [d['label'] for d in skl_details if d.get('avg') is not None and d['avg'] < 2.8]

    base_url = getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434').rstrip('/')
    model_name = getattr(settings, 'OLLAMA_MODEL', 'qwen2.5:1.5b') or 'qwen2.5:1.5b'

    ringkasan_nilai = "\n".join(
        f"- {d['kategori']} ({d['no_skl']}): {d['deskripsi']} -> Predikat {d['predikat']}"
        for d in skl_details if d.get('avg') is not None
    ) or "Belum ada rincian capaian per SKL."

    prompt = (
        "Anda adalah guru pembina Bina Pribadi Islami (BPI) di SDIT Luqman Al Hakim Sleman.\n"
        "Tuliskan 1 paragraf Saran Perkembangan BPI (2-3 kalimat, maksimal 65 kata) dalam Bahasa Indonesia baku, hangat, humanis, "
        "dan memasukkan nilai-nilai Islami (seperti istiqomah ibadah, akhlakul karimah, adab, tilawah, atau birrul walidain) sesuai capaian murid.\n"
        "Dilarang menyebutkan nilai angka atau skor numerik dalam saran. Jangan gunakan bullet list atau markdown.\n\n"
        f"Nama Murid: {nama_murid}\n"
        f"Predikat BPI Umum: {predikat or '-'}\n"
        f"Rincian Capaian BPI:\n{ringkasan_nilai}\n\n"
        "Saran BPI (tanpa angka nilai):"
    )

    try:
        resp = requests.post(
            f"{base_url}/api/generate",
            json={
                "model": model_name,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.4, "num_predict": 180},
            },
            timeout=timeout,
        )
        if resp.status_code == 200:
            text = (resp.json().get("response") or "").strip()
            text = re.sub(r'\s*\(?\b(?:dengan\s+)?(?:rata-rata\s+)?(?:nilai\s+)?\d+(?:[.,]\d+)?(?:\s*%|\s*/\s*\d+)?\)?', '', text)
            text = re.sub(r'\s{2,}', ' ', text).strip()
            if len(text) >= 25:
                return text
    except Exception as e:
        logger.warning(f"Ollama BPI AI ({model_name}) failed: {e}. Menggunakan fallback Islami.")

    return _build_bpi_fallback_saran(nama_murid, rata_rata, predikat, unggul_list, bimbingan_list)
