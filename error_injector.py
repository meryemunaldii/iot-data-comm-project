import random
from protocol import SAFE_INSERT_CHARS, is_frame_safe, to_text


def no_error(data: bytes, seed: int | None = None) -> tuple[bytes, str]:
    """Veriyi hiç bozmadan iletir (Zorunlu No Error modu)."""
    return data, "No Error: Veri bozulmadan olduğu gibi iletildi."


def bit_flip(data: bytes, seed: int | None = None) -> tuple[bytes, str]:
    """
    DATA baytları üzerinde rastgele tek bir biti tersine çevirir (0->1 veya 1->0).
    Sonuç framing'i bozarsa (\\n veya \\r üretirse) güvenli bir bit bulana kadar tekrar dener.
    """
    if not data:
        return data, "Bit Flip: Veri boş olduğu için işlem yapılmadı."

    rng = random.Random(seed)
    while True:
        baytlar = bytearray(data)
        bayt_indeksi = rng.randint(0, len(baytlar) - 1)
        bit_indeksi = rng.randint(0, 7)  # 0-7 tüm bitler dahil (MSB dahil)

        eski_bayt = baytlar[bayt_indeksi]
        baytlar[bayt_indeksi] ^= (1 << bit_indeksi)
        yeni_bayt = baytlar[bayt_indeksi]
        bozuk = bytes(baytlar)

        if is_frame_safe(bozuk):
            aciklama = (
                f"Bit Flip: {bayt_indeksi}. baytın {bit_indeksi}. biti çevrildi "
                f"({eski_bayt:08b} -> {yeni_bayt:08b} | 0x{eski_bayt:02X} -> 0x{yeni_bayt:02X})"
            )
            return bozuk, aciklama


def character_deletion(data: bytes, seed: int | None = None) -> tuple[bytes, str]:
    """DATA bayt dizisinden rastgele bir baytı/karakteri siler (uzunluk 1 azalır)."""
    if not data:
        return data, "Character Deletion: Veri boş olduğu için işlem yapılmadı."

    rng = random.Random(seed)
    indeks = rng.randint(0, len(data) - 1)
    silinen_bayt = data[indeks:indeks + 1]
    bozuk = data[:indeks] + data[indeks + 1:]

    aciklama = (
        f"Character Deletion: {indeks}. indeksteki '{to_text(silinen_bayt)}' (0x{silinen_bayt[0]:02X}) "
        f"silindi (Uzunluk: {len(data)} -> {len(bozuk)})"
    )
    return bozuk, aciklama


def character_insertion(data: bytes, seed: int | None = None) -> tuple[bytes, str]:
    """SAFE_INSERT_CHARS havuzundan rastgele bir karakteri DATA içine ekler."""
    rng = random.Random(seed)
    indeks = rng.randint(0, len(data))
    eklenen_char = rng.choice(SAFE_INSERT_CHARS)
    eklenen_bayt = eklenen_char.encode("ascii")

    bozuk = data[:indeks] + eklenen_bayt + data[indeks:]
    aciklama = (
        f"Character Insertion: {indeks}. indekse '{eklenen_char}' karakteri eklendi "
        f"(Uzunluk: {len(data)} -> {len(bozuk)})"
    )
    return bozuk, aciklama