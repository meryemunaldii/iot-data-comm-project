"""
sensor.py  --  IoT sensor verisi uretimi (Client 1 tarafi)

Iki mod vardir:
  * SABIT   : odev metnindeki ornek veri. Dort bozma senaryosunun AYNI veri
              uzerinde kosulabilmesi icin varsayilan mod budur.
  * RASTGELE: gercek bir sensor dugumunu taklit eder.

Neden sabit mod varsayilan?
Odev metni (Bolum 5) acikca sunu istiyor:
    "Different data corruption scenarios must be tested on the same sensor data."
Her calistirmada farkli veri uretilirse Bit Flip bir veriye, Character
Deletion baska bir veriye uygulanir ve yontemlerin performansi
karsilastirilamaz.
"""

import random

# Odev metnindeki ornek sensor verisi (Bolum 2.A)
SABIT_VERI = "TEMP=28.5;HUM=65;AIR=42"


def generate_sensor_data():
    """Rastgele sensor verisi uretir (sicaklik / nem / hava kalitesi)."""
    temperature = round(random.uniform(18.0, 40.0), 1)
    humidity = random.randint(30, 90)
    air_quality = random.randint(0, 100)

    return (
        f"TEMP={temperature};"
        f"HUM={humidity};"
        f"AIR={air_quality}"
    )


def sabit_sensor_verisi():
    """Testlerde kullanilan sabit veri. Her cagrida ayni degeri dondurur."""
    return SABIT_VERI


def sensor_verisi_al(mod: str = "sabit"):
    """mod='sabit' -> SABIT_VERI,  mod='rastgele' -> rastgele uretim."""
    if mod == "rastgele":
        return generate_sensor_data()
    return sabit_sensor_verisi()


if __name__ == "__main__":
    print("===== SENSOR TEST =====")
    print("Sabit mod    :", sensor_verisi_al("sabit"))
    print("Rastgele mod :", sensor_verisi_al("rastgele"))
