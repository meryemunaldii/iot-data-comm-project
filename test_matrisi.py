"""
test_matrisi.py  --  BLOK 3 / TEST MATRISI  (Client 2 sorumlulugu)

NE YAPAR
--------
Rapordaki 6. bolumun ham verisini uretir: 4 senaryo (No Error + 3 bozma)
x 3 hata tespit yontemi = 12 sonuc.

NEDEN AYRI BIR DOSYA
--------------------
Server bozma noktasini rastgele sectigi icin (seed=None) her canli kosuda
farkli bir karakter bozulur ve raporda "su bozma su sonucu verdi" demek
imkansiz hale gelir. Bu arac ayni bozmalari SABIT TOHUM ile tekrar
uretir; boylece rapordaki tablo her kosuda birebir ayni cikar.

ONEMLI: Kendi algoritmasini YENIDEN YAZMAZ. Gercek protocol.py ve gercek
error_injector.py fonksiyonlarini cagirir -- yani Client 1, Server ve
Client 2'nin kullandigi kodun aynisi. Paket de gercekten kurulup
(build_packet / build_packet_with_control) gercekten ayristirilir
(parse_packet), sadece TCP soketi devrede degildir.

Calistirma:
    python test_matrisi.py
    python test_matrisi.py --csv test_sonuclari.csv
"""

import argparse
import csv
import os
from datetime import datetime

from protocol import (
    METHODS, SENSOR_ID,
    compute_all, build_packet, build_packet_with_control,
    parse_packet, verify, format_result_table, to_text,
)
from error_injector import (
    no_error, bit_flip, character_deletion, character_insertion,
)

# Rapor boyunca kullanilan sabit sensor verisi (bkz. Bolum 4).
SABIT_VERI = "TEMP=28.5;HUM=65;AIR=42"

# Sabit tohumlar: rapordaki 6. bolum tablosundaki bozulmalari aynen uretir.
#   371  -> 9. baytin 6. biti  ';' 0x3B -> '{' 0x7B
#   29   -> 17. indeksteki 'A' (0x41) silindi
#   1570 -> 2. indekse 'h' (0x68) eklendi
SENARYOLAR = [
    ("No Error",            no_error,             None),
    ("Bit Flip",            bit_flip,              371),
    ("Character Deletion",  character_deletion,     29),
    ("Character Insertion", character_insertion,  1570),
]

CSV_BASLIK = [
    "Zaman", "Paket No", "Senaryo Etiketi", "Sensor ID", "Gelen Veri",
    "Veri Uzunlugu",
    "PARITY Gelen", "PARITY Hesaplanan", "PARITY Sonuc",
    "CRC16 Gelen", "CRC16 Hesaplanan", "CRC16 Sonuc",
    "CHECKSUM Gelen", "CHECKSUM Hesaplanan", "CHECKSUM Sonuc",
]


def main():
    ap = argparse.ArgumentParser(description="Blok 3 - Test Matrisi")
    ap.add_argument("--csv", default="test_sonuclari.csv")
    args = ap.parse_args()

    print("=" * 72)
    print("TEST MATRISI  --  4 senaryo x 3 hata tespit yontemi")
    print("=" * 72)

    # --- Client 1 tarafi: kontrol bilgisi bir kez hesaplanir ---------------
    orijinal = SABIT_VERI.encode("utf-8")
    kontrol = compute_all(orijinal)
    paket = build_packet(SENSOR_ID, orijinal)

    print("Sabit sensor verisi : {} ({} bayt)".format(SABIT_VERI, len(orijinal)))
    print("Client 1 kontrol    : " + ";".join(
        "{}:{}".format(m, kontrol[m]) for m in METHODS))
    print("Gonderilen paket    : {!r}".format(paket))

    # CRC-16 standart dogrulamasi (CCITT-FALSE: '123456789' -> 29B1)
    from protocol import crc16
    kontrol_degeri = crc16(b"123456789")
    print("CRC-16 self-test    : 123456789 -> {}  ({})".format(
        kontrol_degeri, "GECTI" if kontrol_degeri == "29B1" else "BASARISIZ"))

    # --- CSV'yi bastan yaz (matris her kosuda ayni olmali) ----------------
    with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.writer(f, delimiter=";")
        yazici.writerow(CSV_BASLIK)

        matris = []
        yakalama = {m: 0 for m in METHODS}
        bozuk_paket = 0

        for no, (etiket, bozma_fn, tohum) in enumerate(SENARYOLAR, start=1):
            # --- Server tarafi: DATA bozulur, kontrol bilgisi KORUNUR -----
            bozuk, detay = bozma_fn(orijinal, seed=tohum)
            giden = build_packet_with_control(SENSOR_ID, bozuk, kontrol)

            # --- Client 2 tarafi: ayristir, yeniden hesapla, karsilastir --
            sensor_id, gelen_data, gelen_kontrol = parse_packet(giden)
            sonuc = verify(gelen_data, gelen_kontrol)

            print("\n" + "-" * 72)
            print("[SENARYO {}] {}".format(no, etiket))
            print("  Server islemi : {}".format(detay))
            print("  Uzunluk       : {} -> {} bayt".format(
                len(orijinal), len(gelen_data)))
            print(format_result_table(sensor_id, gelen_data, sonuc))

            kacıran = [m for m in METHODS if sonuc[m]["ok"]]
            if etiket != "No Error":
                bozuk_paket += 1
                for m in METHODS:
                    if not sonuc[m]["ok"]:
                        yakalama[m] += 1
                if kacıran:
                    print("  >> KACIRAN yontem(ler): " + ", ".join(kacıran))
                else:
                    print("  >> Uc yontem de bozulmayi yakaladi.")
            else:
                print("  >> Beklenen: uc yontem de DATA OK "
                      + ("(dogrulandi)" if len(kacıran) == 3 else "(SORUN VAR!)"))

            satir = [
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                no, etiket, sensor_id, to_text(gelen_data), len(gelen_data),
            ]
            for m in METHODS:
                r = sonuc[m]
                satir += [r["received"], r["calculated"],
                          "DATA OK" if r["ok"] else "DATA CORRUPTED"]
            yazici.writerow(satir)
            matris.append((etiket, gelen_data, sonuc))

    # --- Rapordaki 6. bolum tablosu --------------------------------------
    print("\n" + "=" * 72)
    print("RAPOR TABLOSU (Bolum 6)")
    print("=" * 72)
    baslik = "{:<20} {:<26} {:<7} {:<16} {:<16} {:<16}".format(
        "Test", "Client 2'ye gelen DATA", "Uzunluk",
        "Parity (gelen {})".format(kontrol["PARITY"]),
        "CRC-16 (gelen {})".format(kontrol["CRC16"]),
        "Checksum (gelen {})".format(kontrol["CHECKSUM"]))
    print(baslik)
    print("-" * len(baslik))
    for etiket, data, sonuc in matris:
        huc = []
        for m in METHODS:
            r = sonuc[m]
            huc.append("{} -> {}".format(
                r["calculated"], "DATA OK" if r["ok"] else "CORRUPTED"))
        print("{:<20} {:<26} {:<7} {:<16} {:<16} {:<16}".format(
            etiket, to_text(data), "{} bayt".format(len(data)), *huc))

    print("\nYontem bazinda tespit orani (3 bozuk paket icinde):")
    print("+------------------+---------+--------+")
    print("| Yontem           | Tespit  | Oran   |")
    print("+------------------+---------+--------+")
    for m in METHODS:
        oran = 100.0 * yakalama[m] / bozuk_paket if bozuk_paket else 0.0
        print("| {:<16} | {:>3}/{:<3} | {:>5.1f}% |".format(
            m, yakalama[m], bozuk_paket, oran))
    print("+------------------+---------+--------+")
    print("\n[*] Ham sonuclar kaydedildi: {}".format(os.path.abspath(args.csv)))


if __name__ == "__main__":
    main()
