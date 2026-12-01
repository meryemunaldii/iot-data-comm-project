import socket
import datetime
from protocol import paket_olustur, paket_coz, satir_al, satir_gonder, tampon_temizle
from error_injector import no_error, bit_flip, character_deletion, character_insertion

HOST = "127.0.0.1"
PORT_CLIENT1 = 5000  # Client 1 -> Server bağlantısı
PORT_CLIENT2 = 5001  # Server -> Client 2 bağlantısı

MODLAR = {
    "0": ("No Error (Hatasız İletim)", no_error),
    "1": ("Bit Flip", bit_flip),
    "2": ("Character Deletion", character_deletion),
    "3": ("Character Insertion", character_insertion),
}


def log_yaz(mesaj: str) -> None:
    """Hem terminale basar hem de rapor için server_logs.txt dosyasına kaydeder."""
    zaman = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    satir = f"[{zaman}] {mesaj}"
    print(satir)
    with open("server_logs.txt", "a", encoding="utf-8") as f:
        f.write(satir + "\n")


def mod_sec() -> tuple[str, callable]:
    """Kullanıcıdan veya sunum sırasında hangi hata enjeksiyonunun uygulanacağını seçer."""
    print("\n--- Hata Enjeksiyon Modu Seçin ---")
    for anahtar, (isim, _) in MODLAR.items():
        print(f"  [{anahtar}] {isim}")
    
    while True:
        secim = input("Seçiminiz (0-3) [Varsayılan 0]: ").strip() or "0"
        if secim in MODLAR:
            return MODLAR[secim]
        print("Geçersiz seçim! Lütfen 0, 1, 2 veya 3 girin.")


def main():
    # İki ayrı dinleyici soket açıyoruz (Wireshark'ta iki ayrı Three-Way Handshake görünecek)
    srv_c1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_c1.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv_c1.bind((HOST, PORT_CLIENT1))
    srv_c1.listen(1)

    srv_c2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_c2.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv_c2.bind((HOST, PORT_CLIENT2))
    srv_c2.listen(1)

    print("=" * 60)
    print("IoT GATEWAY SERVER BAŞLATILDI")
    print(f"Client 1 dinleniyor : {HOST}:{PORT_CLIENT1}")
    print(f"Client 2 dinleniyor : {HOST}:{PORT_CLIENT2}")
    print("=" * 60)

    # Önce izleme merkezinin (Client 2) bağlanmasını bekliyoruz ki gelen veri anında iletilebilsin
    print(f"\n[BEKLENİYOR] Client 2 (İzleme Merkezi) {PORT_CLIENT2} portuna bağlansın...")
    conn_c2, addr_c2 = srv_c2.accept()
    print(f"[BAĞLANDI] Client 2 bağlandı: {addr_c2}")

    print(f"[BEKLENİYOR] Client 1 (Sensör Düğümü) {PORT_CLIENT1} portuna bağlansın...")
    conn_c1, addr_c1 = srv_c1.accept()
    print(f"[BAĞLANDI] Client 1 bağlandı: {addr_c1}")

    try:
        while True:
            gelen_satir = satir_al(conn_c1)
            if gelen_satir is None:
                print("\n[BİLGİ] Client 1 bağlantıyı kapattı.")
                break

            print("\n" + "=" * 60)
            print(f"[GELEN PAKET] : {gelen_satir}")

            # 1. Paketi parçalarına ayır
            sensor_id, orijinal_data, kontroller = paket_coz(gelen_satir)

            # 2. Hata enjeksiyon modunu seç ve SADECE DATA alanına uygula
            mod_adi, bozma_fonksiyonu = mod_sec()
            
            # Rapor için tekrarlanabilir rastgelelik istersen seed=42 verebilirsin, canlı testte None bırakabilirsin
            bozuk_data, islem_detayi = bozma_fonksiyonu(orijinal_data, seed=None)

            # 3. KRİTİK KURAL: Client 1'in hesapladığı 'kontroller' sözlüğüne HİÇ DOKUNMA!
            giden_paket = paket_olustur(sensor_id, bozuk_data, kontroller)

            # 4. Ekrana ve log dosyasına kaydet
            log_yaz(f"Sensör: {sensor_id} | Mod: {mod_adi}")
            log_yaz(f"  Orijinal DATA : {orijinal_data}")
            log_yaz(f"  Bozulmuş DATA : {bozuk_data}")
            log_yaz(f"  İşlem Detayı  : {islem_detayi}")

            # 5. Client 2'ye ilet
            satir_gonder(conn_c2, giden_paket)
            print(f"[İLETİLDİ -> Client 2] : {giden_paket}")

    except KeyboardInterrupt:
        print("\n[KAPATILIYOR] Sunucu kullanıcı tarafından durduruldu.")
    finally:
        tampon_temizle(conn_c1)
        tampon_temizle(conn_c2)
        conn_c1.close()
        conn_c2.close()
        srv_c1.close()
        srv_c2.close()
        print("[TEMİZLENDİ] Tüm soketler kapatıldı.")


if __name__ == "__main__":
    main()