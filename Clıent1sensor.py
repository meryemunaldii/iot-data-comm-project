import random


def generate_sensor_data():
    """
    IoT sensöründen sıcaklık, nem ve hava kalitesi üretir.
    """

    temperature = round(random.uniform(18.0, 40.0), 1)
    humidity = random.randint(30, 90)
    air_quality = random.randint(0, 100)

    # Ortak DATA formatı
    sensor_data = (
        f"TEMP={temperature};"
        f"HUM={humidity};"
        f"AIR={air_quality}"
    )

    return sensor_data


# Dosya doğrudan çalıştırılırsa test et
if __name__ == "__main__":

    data = generate_sensor_data()

    print("===== SENSOR TEST =====")
    print("Generated Data:", data)
