import random
import string


def no_error(data: str, seed: int | None = None) -> tuple[str, str]:
    """Veriyi hiç bozmadan iletir (Doğrulama testi için zorunlu mod)."""
    return data, "No Error: Veri bozulmadan olduğu gibi iletildi."


def bit_flip(data: str, seed: int | None = None) -> tuple[str, str]:
    """
    Verinin ikili (binary) gösteriminde rastgele tek bir biti tersine çevirir (0->1 veya 1->0).
    Not: UTF-8 karakter sınırını bozma ihtimaline karşı bayt dizisi üzerinde işlem yapar.
    """
    if not data:
        return data, "Bit Flip: Veri boş olduğu için işlem yapılmadı."

    rng = random.Random(seed)
    baytlar = bytearray(data.encode("utf-8"))
    
    bayt_indeksi = rng.randint(0, len(baytlar) - 1)
    # 0-6 arası bit seçmek ASCII karakterlerin geçerli UTF-8 sınırında kalmasını sağlar
    bit_indeksi = rng.randint(0, 6)
    
    eski_bayt = baytlar[bayt_indeksi]
    baytlar[bayt_indeksi] ^= (1 << bit_indeksi)
    yeni_bayt = baytlar[bayt_indeksi]
    
    bozuk_veri = baytlar.decode("utf-8", errors="replace")
    aciklama = (
        f"Bit Flip: {bayt_indeksi}. baytın {bit_indeksi}. biti çevrildi "
        f"({eski_bayt:08b} -> {yeni_bayt:08b} | '{chr(eski_bayt)}' -> '{chr(yeni_bayt)}')"
    )
    return bozuk_veri, aciklama


def character_deletion(data: str, seed: int | None = None) -> tuple[str, str]:
    """Veriden rastgele bir karakteri siler (verinin uzunluğu 1 azalır)."""
    if not data:
        return data, "Character Deletion: Veri boş olduğu için işlem yapılmadı."

    rng = random.Random(seed)
    indeks = rng.randint(0, len(data) - 1)
    silinen_karakter = data[indeks]
    
    bozuk_veri = data[:indeks] + data[indeks + 1:]
    aciklama = (
        f"Character Deletion: {indeks}. indeksteki '{silinen_karakter}' karakteri silindi "
        f"(Uzunluk: {len(data)} -> {len(bozuk_veri)})"
    )
    return bozuk_veri, aciklama


def character_insertion(data: str, seed: int | None = None) -> tuple[str, str]:
    """Verinin rastgele bir konumuna rastgele bir yazdırılabilir ASCII karakter ekler."""
    rng = random.Random(seed)
    indeks = rng.randint(0, len(data))
    
    # Paket ayırıcıları ('|' ve ';') bozmamak için harf/rakam havuzundan seçiyoruz
    karakter_havuzu = string.ascii_letters + string.digits + "#@*!"
    eklenen_karakter = rng.choice(karakter_havuzu)
    
    bozuk_veri = data[:indeks] + eklenen_karakter + data[indeks:]
    aciklama = (
        f"Character Insertion: {indeks}. indekse '{eklenen_karakter}' karakteri eklendi "
        f"(Uzunluk: {len(data)} -> {len(bozuk_veri)})"
    )
    return bozuk_veri, aciklama


# --- TEK BAŞINA TEST BLOĞU ---
if __name__ == "__main__":
    ornek_data = "TEMP=28.5;HUM=65;AIR=42"
    print(f"Orijinal Veri : {ornek_data}\n" + "-" * 60)

    for fonksiyon in [no_error, bit_flip, character_deletion, character_insertion]:
        bozuk, log = fonksiyon(ornek_data, seed=42)
        print(f"Sonuç Veri    : {bozuk}")
        print(f"Log Kaydı     : {log}\n")