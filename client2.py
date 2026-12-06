"""
client2.py  --  CLIENT 2 : IoT Izleme Merkezi (Monitoring Center)

GOREVI
------
1. Server'a TCP ile baglanir (127.0.0.1:6000).
2. Gelen paketi ayristirir: SENSOR_ID | DATA | kontrol bilgisi.
3. Gelen DATA uzerinden uc algoritmayi YENIDEN hesaplar.
4. Hesapladigi degerleri Client 1'in gonderdigi degerlerle karsilastirir.
5. Her yontemin sonucunu AYRI AYRI tablo halinde ekrana basar.
6. Tum testleri CSV'ye yazar (rapordaki karsilastirma tablosu icin).

Calistirma:
    python client2.py
    python client2.py --etiket "BIT FLIP"      # CSV'ye senaryo adi yazilir
    python client2.py --port 6000 --host 127.0.0.1

Not: Client 2 Server'dan ONCE veya SONRA acilabilir; baglanti kurulana kadar
     otomatik olarak yeniden dener.
"""

import argparse
import csv
import os
import socket
import sys
import time
from datetime import datetime

from protocol import (
    HOST, PORT_SERVER_TO_C2, METHODS,
    ProtocolError, parse_packet, verify, format_result_table,
    to_text, recv_lines,
)

# Windows konsolunda Turkce karakter sorunu yasanmamasi icin
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CSV_DOSYASI = "test_sonuclari.csv"


# ---------------------------------------------------------------------------
# Baglanti
# ---------------------------------------------------------------------------

def server_a_baglan(host: str, port: int, deneme_araligi: float = 1.0) -> socket.socket:
    """Server acilana kadar bekler. Sunum sirasinda programlarin acilis
    sirasi onemli olmasin diye yeniden deneme yapar."""
    print("[*] Server'a baglaniliyor: {}:{}".format(host, port))
    deneme = 0
    while True:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((host, port))
            print("[+] Baglanti kuruldu. Yerel adres: {}:{}".format(*sock.getsockname()))
            print("[*] Paket bekleniyor... (cikis icin Ctrl+C)\n")
            return sock
        except ConnectionRefusedError:
            sock.close()
            deneme += 1
            if deneme == 1:
                print("[!] Server henuz acik degil, bekleniyor...")
            time.sleep(deneme_araligi)
        except KeyboardInterrupt:
            print("\n[*] Iptal edildi.")
            sys.exit(0)


# ---------------------------------------------------------------------------
# CSV kaydi  (rapordaki karsilastirma tablosunun ham verisi)
# ---------------------------------------------------------------------------

def csv_baslat(dosya: str):
    yeni = not os.path.exists(dosya)
    f = open(dosya, "a", newline="", encoding="utf-8-sig")
    yazici = csv.writer(f, delimiter=";")
    if yeni:
        yazici.writerow([
            "Zaman", "Paket No", "Senaryo Etiketi", "Sensor ID", "Gelen Veri",
            "Veri Uzunlugu",
            "PARITY Gelen", "PARITY Hesaplanan", "PARITY Sonuc",
            "CRC16 Gelen", "CRC16 Hesaplanan", "CRC16 Sonuc",
            "CHECKSUM Gelen", "CHECKSUM Hesaplanan", "CHECKSUM Sonuc",
        ])
    return f, yazici


def csv_satir_yaz(yazici, paket_no, etiket, sensor_id, data, sonuc):
    satir = [
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        paket_no, etiket, sensor_id, to_text(data), len(data),
    ]
    for ad in METHODS:
        r = sonuc[ad]
        satir += [r["received"], r["calculated"],
                  "DATA OK" if r["ok"] else "DATA CORRUPTED"]
    yazici.writerow(satir)


# ---------------------------------------------------------------------------
# Istatistik  (sunumda "algoritmalarin performansi" sorusunun cevabi)
# ---------------------------------------------------------------------------

class Istatistik:
    def __init__(self):
        self.toplam = 0
        self.bozuk_paket = 0            # en az bir yontemin yakaladigi paket
        self.temiz_paket = 0            # ucunun de DATA OK dedigi paket
        self.yakalama = {ad: 0 for ad in METHODS}   # yontem bazinda tespit sayisi
        self.hatali_paket = 0           # ayristirilamayan paket

    def ekle(self, sonuc: dict):
        self.toplam += 1
        bozulma_var = False
        for ad in METHODS:
            if not sonuc[ad]["ok"]:
                self.yakalama[ad] += 1
                bozulma_var = True
        if bozulma_var:
            self.bozuk_paket += 1
        else:
            self.temiz_paket += 1

    def ozet_yazdir(self):
        print("\n" + "=" * 64)
        print("OTURUM OZETI")
        print("=" * 64)
        print("Toplam alinan paket            : {}".format(self.toplam))
        print("Butun yontemlerin DATA OK dedigi: {}".format(self.temiz_paket))
        print("En az bir yontemin yakaladigi   : {}".format(self.bozuk_paket))
        if self.hatali_paket:
            print("Ayristirilamayan paket          : {}".format(self.hatali_paket))

        if self.bozuk_paket:
            print("\nYontem bazinda tespit orani (bozuk paketler icinde):")
            print("+------------------+---------+--------+")
            print("| Yontem           | Tespit  | Oran   |")
            print("+------------------+---------+--------+")
            for ad in METHODS:
                oran = 100.0 * self.yakalama[ad] / self.bozuk_paket
                print("| {:<16} | {:>3}/{:<3} | {:>5.1f}% |".format(
                    ad, self.yakalama[ad], self.bozuk_paket, oran))
            print("+------------------+---------+--------+")
        print("=" * 64)


# ---------------------------------------------------------------------------
# Ana dongu
# ---------------------------------------------------------------------------

def main():
    ayristirici = argparse.ArgumentParser(
        description="Client 2 - IoT Izleme Merkezi")
    ayristirici.add_argument("--host", default=HOST)
    ayristirici.add_argument("--port", type=int, default=PORT_SERVER_TO_C2)
    ayristirici.add_argument("--etiket", default="",
                             help="CSV'ye yazilacak senaryo adi (orn: BIT FLIP)")
    ayristirici.add_argument("--csv", default=CSV_DOSYASI)
    args = ayristirici.parse_args()

    print("=" * 64)
    print("CLIENT 2 - IoT IZLEME MERKEZI (Monitoring Center)")
    print("Hata tespit yontemleri: " + ", ".join(METHODS))
    print("=" * 64)

    sock = server_a_baglan(args.host, args.port)
    csv_dosya, csv_yazici = csv_baslat(args.csv)
    istatistik = Istatistik()
    paket_no = 0

    try:
        for satir in recv_lines(sock):
            paket_no += 1

            # --- 1. Paketi ayristir -------------------------------------
            try:
                sensor_id, data, kontrol = parse_packet(satir)
            except ProtocolError as hata:
                istatistik.hatali_paket += 1
                print("-" * 64)
                print("[PAKET #{}] AYRISTIRILAMADI -> {}".format(paket_no, hata))
                print("  Ham satir: {}".format(repr(satir[:120])))
                print("  (Framing bozulmasi: veri icine \\n girmis olabilir)")
                continue

            # --- 2. Uc yontemi yeniden hesapla ve karsilastir ------------
            sonuc = verify(data, kontrol)

            # --- 3. Ekrana bas ------------------------------------------
            print("-" * 64)
            print("[PAKET #{}]  ({} bayt)".format(paket_no, len(data)))
            print(format_result_table(sensor_id, data, sonuc))

            tespit_eden = [ad for ad in METHODS if not sonuc[ad]["ok"]]
            if tespit_eden:
                print(">> SONUC: VERI BOZULMUS. Tespit eden yontem(ler): "
                      + ", ".join(tespit_eden))
                kaciran = [ad for ad in METHODS if sonuc[ad]["ok"]]
                if kaciran:
                    print(">> Bozulmayi KACIRAN yontem(ler): " + ", ".join(kaciran))
            else:
                print(">> SONUC: VERI SAGLAM (uc yontem de DATA OK)")

            # --- 4. Kaydet ----------------------------------------------
            istatistik.ekle(sonuc)
            csv_satir_yaz(csv_yazici, paket_no, args.etiket, sensor_id, data, sonuc)
            csv_dosya.flush()

    except KeyboardInterrupt:
        print("\n[*] Kullanici tarafindan durduruldu.")
    except ConnectionResetError:
        print("\n[!] Server baglantiyi beklenmedik sekilde kapatti.")
    finally:
        sock.close()
        csv_dosya.close()
        istatistik.ozet_yazdir()
        print("[*] Sonuclar kaydedildi: {}".format(os.path.abspath(args.csv)))


if __name__ == "__main__":
    main()
