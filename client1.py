"""
client1.py  --  CLIENT 1 : IoT Sensor Dugumu (IoT Sensor Node)

GOREVI
------
1. Sensor verisi uretir (varsayilan: sabit test verisi).
2. Uc hata tespit yonteminin kontrol bilgisini hesaplar.
3. Ortak paket formatinda paketi kurar.
4. Server'a TCP ile baglanir ve AYNI paketi N kez gonderir.

NEDEN AYNI PAKET BIRDEN FAZLA KEZ?
Odev metni (Bolum 5):
    "Different data corruption scenarios must be tested on the same sensor data."
Server her gelen paket icin farkli bir bozma modu uygular (0 No Error,
1 Bit Flip, 2 Character Deletion, 3 Character Insertion). Dort senaryonun
AYNI veri uzerinde kosmasi icin Client 1 ayni paketi 4 kez gonderir.

NEDEN TEK BAGLANTI?
Dort paket tek bir TCP baglantisi uzerinden gider. Boylece Wireshark'ta
tek bir akis (stream) icinde sira numaralarinin (sequence number) nasil
ilerledigi gorulebilir. Her paket icin yeni baglanti acilsaydi dort ayri
ucluel sikisma olur ve seq takibi anlamsizlasirdi.

Paketler arasindaki bekleme, segmentlerin Wireshark'ta ayri ayri
gorunmesini saglar.

Calistirma:
    python client1.py                      # sabit veri, 4 paket, 1 sn arayla
    python client1.py --mod rastgele       # rastgele sensor verisi
    python client1.py --adet 1             # tek paket
    python client1.py --aralik 2.0         # paketler arasi 2 saniye
"""

import argparse
import socket
import sys
import time

from sensor import sensor_verisi_al

from protocol import (
    HOST,
    PORT_C1_TO_SERVER,
    SENSOR_ID,
    as_bytes,
    to_text,
    compute_all,
    build_packet,
    send_packet,
)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main():
    ap = argparse.ArgumentParser(description="Client 1 - IoT Sensor Dugumu")
    ap.add_argument("--mod", choices=["sabit", "rastgele"], default="sabit",
                    help="Sensor verisi modu (varsayilan: sabit)")
    ap.add_argument("--adet", type=int, default=4,
                    help="Gonderilecek paket sayisi (varsayilan: 4)")
    ap.add_argument("--aralik", type=float, default=1.0,
                    help="Paketler arasi bekleme, saniye (varsayilan: 1.0)")
    ap.add_argument("--host", default=HOST)
    ap.add_argument("--port", type=int, default=PORT_C1_TO_SERVER)
    args = ap.parse_args()

    print("=" * 62)
    print("CLIENT 1 - IoT SENSOR DUGUMU (IoT Sensor Node)")
    print("=" * 62)

    # --- 1. Sensor verisi ------------------------------------------------
    sensor_data = sensor_verisi_al(args.mod)
    data_bytes = as_bytes(sensor_data)

    print("\n[1] SENSOR VERISI  (mod: {})".format(args.mod))
    print("    {}  ({} bayt)".format(sensor_data, len(data_bytes)))

    # --- 2. Ham baytlar --------------------------------------------------
    print("\n[2] HAM VERI (bytes)")
    print("    {!r}".format(data_bytes))
    print("    Hex: " + " ".join("{:02X}".format(b) for b in data_bytes))

    # --- 3. Uc yontemin kontrol bilgisi ----------------------------------
    control_values = compute_all(data_bytes)

    print("\n[3] HATA TESPIT HESAPLARI (gonderici tarafi)")
    for method, value in control_values.items():
        print("    {:<10}: {}".format(method, value))

    # --- 4. Paket --------------------------------------------------------
    packet = build_packet(SENSOR_ID, data_bytes)

    print("\n[4] OLUSTURULAN PAKET")
    print("    {!r}".format(packet))

    # --- 5. Tek baglanti uzerinden N paket -------------------------------
    print("\n[5] TCP BAGLANTISI  ->  {}:{}".format(args.host, args.port))

    try:
        with socket.create_connection((args.host, args.port), timeout=10) as sock:
            print("    Baglanti kuruldu. Yerel adres: {}:{}".format(*sock.getsockname()))
            print("    Ayni paket {} kez gonderilecek "
                  "(dort bozma senaryosu ayni veri uzerinde kosulsun diye).\n"
                  .format(args.adet))

            for i in range(1, args.adet + 1):
                send_packet(sock, packet)
                print("    [{}/{}] paket gonderildi  ({} bayt)"
                      .format(i, args.adet, len(packet)))
                if i < args.adet:
                    time.sleep(args.aralik)

            # Server'in son paketi islemesi icin kisa bir sure bekle
            time.sleep(args.aralik)

        print("\n    Baglanti kapatildi (FIN).")

    except ConnectionRefusedError:
        print("    HATA: Server calismiyor. Once server.py baslatilmali.")
        return
    except socket.timeout:
        print("    HATA: Baglanti zaman asimina ugradi.")
        return
    except OSError as error:
        print("    Ag hatasi:", error)
        return

    print("\n" + "=" * 62)
    print("CLIENT 1 TAMAMLANDI.")
    print("=" * 62)


if __name__ == "__main__":
    main()
