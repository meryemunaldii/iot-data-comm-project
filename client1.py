import argparse
import socket
import time

from sensor import generate_sensor_data

from protocol import (
    HOST,
    PORT_C1_TO_SERVER,
    SENSOR_ID,
    as_bytes,
    to_text,
    compute_all,
    build_packet,
    send_packet
)

# Ayni sensor verisi bu kadar kez gonderilir.
# Server her paket icin ayri bir mod sorar: 0 No Error, 1 Bit Flip,
# 2 Character Deletion, 3 Character Insertion.
# Boylece tum testler AYNI sensor verisi uzerinde yapilir.
PAKET_SAYISI = 4


def main():

    ayristirici = argparse.ArgumentParser(description="Client 1 - IoT Sensor Node")
    ayristirici.add_argument("--veri", default=None,
                             help='Sabit veri (orn: "TEMP=28.5;HUM=65;AIR=42"). '
                                  'Verilmezse sensor.py rastgele uretir.')
    ayristirici.add_argument("--adet", type=int, default=PAKET_SAYISI,
                             help="Ayni paketin kac kez gonderilecegi (varsayilan 4)")
    args = ayristirici.parse_args()

    print("=" * 50)
    print("          CLIENT 1 - IOT SENSOR NODE")
    print("=" * 50)

    # 1. Sensör verisi üret (bir kez)
    sensor_data = args.veri if args.veri else generate_sensor_data()

    print("\n[1] SENSOR DATA")
    print(sensor_data)

    # 2. Ham bytes elde et
    data_bytes = as_bytes(sensor_data)

    print("\n[2] RAW DATA ({} bayt)".format(len(data_bytes)))
    print(data_bytes)
    print("HEX:", data_bytes.hex(" ").upper())

    # 3. Hata tespit değerlerini hesapla
    control_values = compute_all(data_bytes)

    print("\n[3] ERROR DETECTION RESULTS")
    birler = sum(bin(b).count("1") for b in data_bytes)
    print("  PARITY   : toplam 1 biti = {} -> even parity biti = {}".format(
        birler, control_values["PARITY"]))
    print("  CRC16    : CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF) -> {}".format(
        control_values["CRC16"]))
    print("  CHECKSUM : 16-bit one's complement toplamin tersi -> {}".format(
        control_values["CHECKSUM"]))

    for method, value in control_values.items():
        print(f"{method}: {value}")

    # 4. Ortak paket formatını oluştur
    packet = build_packet(SENSOR_ID, data_bytes)

    print("\n[4] GENERATED PACKET ({} bayt)".format(len(packet)))
    print(repr(packet))

    # 5. Server'a TCP bağlantısı kur ve AYNI paketi birkaç kez gönder
    print("\n[5] TCP CONNECTION")

    try:

        with socket.create_connection(
            (HOST, PORT_C1_TO_SERVER),
            timeout=5
        ) as client_socket:

            print("Connected to Server. Yerel adres: {}:{}".format(
                *client_socket.getsockname()))

            for i in range(1, args.adet + 1):
                send_packet(client_socket, packet)
                print(f"Packet #{i} sent successfully.")
                if i < args.adet:
                    # Paketlerin Wireshark'ta ayri segmentler olarak
                    # gorunmesi icin kisa bekleme
                    time.sleep(1)

    except ConnectionRefusedError:

        print("ERROR: Server is not running.")
        print("Start Server before running Client 1.")

    except socket.timeout:

        print("ERROR: Connection timed out.")

    except OSError as error:

        print("Network Error:", error)

    print("\nCLIENT 1 FINISHED.")
    print("=" * 50)


if __name__ == "__main__":
    main()
