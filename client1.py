import socket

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


def main():

    print("=" * 50)
    print("          CLIENT 1 - IOT SENSOR NODE")
    print("=" * 50)

    # 1. Sensör verisi üret
    sensor_data = generate_sensor_data()

    print("\n[1] SENSOR DATA")
    print(sensor_data)

    # 2. Ham bytes elde et
    data_bytes = as_bytes(sensor_data)

    print("\n[2] RAW DATA")
    print(data_bytes)

    # 3. Hata tespit değerlerini hesapla
    control_values = compute_all(data_bytes)

    print("\n[3] ERROR DETECTION RESULTS")

    for method, value in control_values.items():
        print(f"{method}: {value}")

    # 4. Ortak paket formatını oluştur
    packet = build_packet(SENSOR_ID, data_bytes)

    print("\n[4] GENERATED PACKET")
    print(repr(packet))

    # 5. Server'a TCP bağlantısı kur ve paketi gönder
    print("\n[5] TCP CONNECTION")

    try:

        with socket.create_connection(
            (HOST, PORT_C1_TO_SERVER),
            timeout=5
        ) as client_socket:

            print("Connected to Server.")

            send_packet(client_socket, packet)

            print("Packet sent successfully.")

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