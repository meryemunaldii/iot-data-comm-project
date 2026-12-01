def checksum(data: str) -> str:
    """
    Internet Checksum (RFC 1071) algoritması:
    Veriyi UTF-8 baytlarına çevirir, 16-bit (2 bayt) bloklara böler,
    1'e tümleyen (one's complement) toplamını alır ve 4 haneli HEX string döndürür.
    """
    veri_baytlari = data.encode("utf-8")
    
    # Tek sayıda bayt varsa 16-bit blok tamamlamak için sonuna 0x00 ekle (padding)
    if len(veri_baytlari) % 2 == 1:
        veri_baytlari += b"\x00"

    toplam = 0
    for i in range(0, len(veri_baytlari), 2):
        # İki baytı birleştirip 16-bitlik tamsayı yap (Big-Endian)
        kelime = (veri_baytlari[i] << 8) + veri_baytlari[i + 1]
        toplam += kelime
        # 16 biti aşan taşmayı (carry) alt bitlere geri ekle (wrap-around)
        toplam = (toplam & 0xFFFF) + (toplam >> 16)

    # Son kalan taşma varsa tekrar ekle ve 1'e tümleyenini (NOT) al
    sonuc = ~toplam & 0xFFFF
    return f"{sonuc:04X}"


def verify_checksum(data: str, kontrol: str) -> bool:
    """Gelen verinin checksum değerini yeniden hesaplayıp pakettekiyle karşılaştırır."""
    return checksum(data) == kontrol.upper()


# --- DİĞER GRUP ÜYELERİNİN DOLDURACAĞI STUB İMZALAR ---
def parity(data: str) -> str:
    # Blok 1'deki arkadaşın dolduracak
    return "0"

def verify_parity(data: str, kontrol: str) -> bool:
    return parity(data) == kontrol

def crc16(data: str) -> str:
    # Blok 3'teki arkadaşın dolduracak
    return "0000"

def verify_crc16(data: str, kontrol: str) -> bool:
    return crc16(data) == kontrol.upper()


# --- TEK BAŞINA TEST BLOĞU ---
if __name__ == "__main__":
    ornek_veri = "TEMP=28.5;HUM=65;AIR=42"
    hesaplanan = checksum(ornek_veri)
    print(f"Orijinal Veri       : {ornek_veri}")
    print(f"Internet Checksum   : {hesaplanan}")
    print(f"Doğrulama (Temiz)   : {verify_checksum(ornek_veri, hesaplanan)}")
    
    bozuk_veri = "TEMP=28.5;HUM=85;AIR=42"
    print(f"Doğrulama (Bozuk)   : {verify_checksum(bozuk_veri, hesaplanan)}")