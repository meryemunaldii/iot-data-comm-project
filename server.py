import argparse
import socket
import datetime
from protocol import (
    HOST,
    PORT_C1_TO_SERVER,
    PORT_SERVER_TO_C2,
    parse_packet,
    build_packet_with_control,
    recv_lines,
    send_packet,
    to_text,
)
from error_injector import no_error, bit_flip, character_deletion, character_insertion

MODLAR = {
    "0": ("No Error (Hatasız İletim)", no_error),
    "1": ("Bit Flip", bit_flip),
    "2": ("Character Deletion", character_deletion),
    "3": ("Character Insertion", character_insertion),
}

# Raporun 6. bölümündeki tabloyu birebir üreten sabit tohum (seed) değerleri.
# --tekrarlanabilir bayrağı verildiğinde bunlar kullanılır.
#
# Neden gerekli: bozma konumu varsayılan olarak rastgele seçilir (seed=None).
# Bu, gerçekçi olanıdır; ancak raporda "şu bozma şu sonucu verdi" diyebilmek
# için bozmanın tekrar üretilebilmesi gerekir. Aşağıdaki tohumlar, aynı
# error_injector fonksiyonlarıyla her zaman aynı bozulmayı üretir:
#   371  -> 9. baytın 6. biti  ';' 0x3B -> '{' 0x7B
#   29   -> 17. indeksteki 'A' (0x41) silinir
#   1570 -> 2. indekse 'h' (0x68) eklenir
RAPOR_TOHUMLARI = {
    "0": None,
    "1": 371,
    "2": 29,
    "3": 1570,
}


def log_yaz(mesaj: str) -> None:
    zaman = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    satir = f"[{zaman}] {mesaj}"
    print(satir)
    with open("server_logs.txt", "a", encoding="utf-8") as f:
        f.write(satir + "\n")


def mod_sec():
    print("\n--- Hata Enjeksiyon Modu Seçin ---")
    for anahtar, (isim, _) in MODLAR.items():
        print(f"  [{anahtar}] {isim}")

    while True:
        secim = input("Seçiminiz (0-3) [Varsayılan 0]: ").strip() or "0"
        if secim in MODLAR:
            isim, fonksiyon = MODLAR[secim]
            return secim, isim, fonksiyon
        print("Geçersiz seçim! Lütfen 0, 1, 2 veya 3 girin.")


def main():
    ap = argparse.ArgumentParser(description="IoT Gateway Server")
    ap.add_argument("--tekrarlanabilir", action="store_true",
                    help="Bozmaları sabit tohumla yapar; raporun 6. bölümündeki "
                         "tabloyu birebir üretir. Verilmezse bozma konumu rastgeledir.")
    args = ap.parse_args()

    srv_c1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_c1.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv_c1.bind((HOST, PORT_C1_TO_SERVER))
    srv_c1.listen(5)

    srv_c2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_c2.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv_c2.bind((HOST, PORT_SERVER_TO_C2))
    srv_c2.listen(1)

    conn_c1 = None
    conn_c2 = None
    paket_sayaci = 0

    print("=" * 62)
    print("IoT GATEWAY SERVER BAŞLATILDI (Sürekli Dinleme Modu)")
    print(f"Client 1 dinleniyor : {HOST}:{PORT_C1_TO_SERVER}")
    print(f"Client 2 dinleniyor : {HOST}:{PORT_SERVER_TO_C2}")
    print("Durdurmak için      : Ctrl + C")
    if args.tekrarlanabilir:
        print("Mod                 : TEKRARLANABILIR (sabit tohum)")
    print("=" * 62)

    try:
        print(f"\n[BEKLENİYOR] Client 2 ({PORT_SERVER_TO_C2}) bağlansın...")
        conn_c2, addr_c2 = srv_c2.accept()
        print(f"[BAĞLANDI] Client 2 bağlandı: {addr_c2}")

        while True:
            print(f"\n[BEKLENİYOR] Yeni Client 1 bağlantısı ({PORT_C1_TO_SERVER})...")
            conn_c1, addr_c1 = srv_c1.accept()
            print(f"[BAĞLANDI] Client 1 bağlandı: {addr_c1}")

            for line in recv_lines(conn_c1):
                paket_sayaci += 1
                print("\n" + "=" * 62)
                print(f"[PAKET #{paket_sayaci} GELDİ] : {line!r}")

                sensor_id, orijinal_data, control = parse_packet(line)

                mod_anahtari, mod_adi, bozma_fonksiyonu = mod_sec()
                tohum = RAPOR_TOHUMLARI[mod_anahtari] if args.tekrarlanabilir else None
                bozuk_data, islem_detayi = bozma_fonksiyonu(orijinal_data, seed=tohum)

                # Kontrol bilgisi OLDUGU GIBI korunur, pakete fazladan alan eklenmez
                giden_paket = build_packet_with_control(sensor_id, bozuk_data, control)

                tohum_notu = f" | Tohum: {tohum}" if args.tekrarlanabilir else ""
                log_yaz(f"[Paket #{paket_sayaci}] Sensör: {sensor_id} | Mod: {mod_adi}{tohum_notu}")
                log_yaz(f"  Orijinal DATA : {to_text(orijinal_data)}")
                log_yaz(f"  Bozulmuş DATA : {to_text(bozuk_data)}")
                log_yaz(f"  İşlem Detayı  : {islem_detayi}")

                send_packet(conn_c2, giden_paket)
                print(f"[İLETİLDİ -> Client 2] : {giden_paket!r}")

            conn_c1.close()
            conn_c1 = None
            print("[BİLGİ] Client 1 bağlantıyı kapattı. Yeni bağlantı bekleniyor...")

    except KeyboardInterrupt:
        print("\n[KAPATILIYOR] Sunucu kullanıcı tarafından durduruldu.")
    except (BrokenPipeError, ConnectionResetError):
        print("\n[HATA] Client 2 bağlantısı koptu! Sunucu kapatılıyor.")
    finally:
        if conn_c1 is not None:
            conn_c1.close()
        if conn_c2 is not None:
            conn_c2.close()
        srv_c1.close()
        srv_c2.close()
        print("[TEMİZLENDİ] Tüm soketler kapatıldı.")


if __name__ == "__main__":
    main()