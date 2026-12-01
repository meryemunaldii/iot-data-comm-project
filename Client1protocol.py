"""
protocol.py  --  ORTAK MODUL (Grup senaryosu: Bit Flip / Char Deletion / Char Insertion
                              + Parity Bit / CRC-16 / Internet Checksum)

Bu dosya UC PROGRAMIN DE import ettigi tek ortak dosyadir.
client1.py, server.py ve client2.py bu dosyadaki fonksiyonlari kullanir;
paket formatini veya algoritmalari kendi icinde TEKRAR YAZMAZ.

    from protocol import *

TEMEL KURAL
-----------
DATA alani uctan uca `bytes` olarak islenir. Uc algoritma da ham baytlar
uzerinden hesaplanir. Decode SADECE ekrana yazdirmak icin, to_text() ile
yapilir. Sebep: Bit Flip gecersiz UTF-8 bayti uretebilir ve .decode() coker.
"""

# ---------------------------------------------------------------------------
# 1. ORTAK SABITLER
# ---------------------------------------------------------------------------

HOST = "127.0.0.1"
PORT_C1_TO_SERVER = 5000      # Client 1 -> Server
PORT_SERVER_TO_C2 = 6000      # Server   -> Client 2

ENCODING   = "utf-8"
FIELD_SEP  = b"|"             # alan ayraci
METH_SEP   = b";"             # kontrol bilgileri arasi ayrac
KV_SEP     = b":"             # METOT:DEGER ayraci
TERMINATOR = b"\n"            # framing (mesaj sonlandirici)

SENSOR_ID = "SENSOR01"

# Kontrol bilgisi bu sirayla ve bu isimlerle yazilir. Sira degismez.
METHODS = ("PARITY", "CRC16", "CHECKSUM")

# Hata enjeksiyonunda kullanilmasi serbest karakterler.
# \n ve \r framing'i bozdugu icin havuzdan cikarilmistir.
SAFE_INSERT_CHARS = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    " !#$%&'()*+,-./:<=>?@[]^_{}~"
)

# Framing'i bozdugu icin DATA icinde asla bulunmamasi gereken baytlar.
FORBIDDEN_BYTES = (0x0A, 0x0D)   # \n , \r


class ProtocolError(Exception):
    """Paket formati bozuk / ayristirilamiyor."""


# ---------------------------------------------------------------------------
# 2. HATA TESPIT ALGORITMALARI   (hepsi bytes alir, 'str' dondurur)
# ---------------------------------------------------------------------------

def parity_value(data: bytes) -> int:
    """Even parity. DATA'nin tum baytlarindaki 1 bitlerini sayar.
    Donen bit eklendiginde toplam 1 sayisi CIFT olur."""
    return sum(bin(b).count("1") for b in data) % 2


def parity_bit(data: bytes) -> str:
    """Tek karakter: '0' veya '1'."""
    return str(parity_value(data))


def crc16_value(data: bytes) -> int:
    """CRC-16/CCITT-FALSE
       Polynomial = 0x1021, Init = 0xFFFF, RefIn = False,
       RefOut = False, XorOut = 0x0000
       Dogrulama: crc16_value(b'123456789') == 0x29B1"""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def crc16(data: bytes) -> str:
    """4 hane, buyuk harf, sifir dolgulu hex. Orn: '29B1', '002F'."""
    return "{:04X}".format(crc16_value(data))


def checksum_value(data: bytes) -> int:
    """16-bit Internet Checksum (one's complement).
       Veri uzunlugu TEK sayida bayt ise sona 0x00 dolgusu eklenir.
       (Character Deletion / Insertion uzunlugu degistirdigi icin
        bu kural grubumuz acisindan kritiktir.)"""
    if len(data) % 2:
        data = data + b"\x00"
    total = 0
    for i in range(0, len(data), 2):
        word = (data[i] << 8) | data[i + 1]
        total += word
        total = (total & 0xFFFF) + (total >> 16)   # carry fold
    return (~total) & 0xFFFF


def internet_checksum(data: bytes) -> str:
    """4 hane, buyuk harf, sifir dolgulu hex."""
    return "{:04X}".format(checksum_value(data))


# Metot adi -> fonksiyon. Client 1 ve Client 2 ayni tabloyu kullanir.
CALCULATORS = {
    "PARITY":   parity_bit,
    "CRC16":    crc16,
    "CHECKSUM": internet_checksum,
}


def compute_all(data: bytes) -> dict:
    """Uc yontemin kontrol bilgisini birden hesaplar.
       -> {'PARITY': '0', 'CRC16': '29B1', 'CHECKSUM': '8A2F'}"""
    return {name: CALCULATORS[name](data) for name in METHODS}


# ---------------------------------------------------------------------------
# 3. PAKET OLUSTURMA / AYRISTIRMA
# ---------------------------------------------------------------------------

def as_bytes(value) -> bytes:
    """str veya bytes degeri ham bytes tipine cevirir."""
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode(ENCODING)
    raise TypeError(f"Desteklenmeyen veri tipi: {type(value)}")


def to_text(data: bytes) -> str:
    """Ham bytes veriyi ekrana yazdirmak icin guvenli sekilde str'ye cevirir."""
    return data.decode(ENCODING, errors="replace")


def build_packet(sensor_id: str, data: bytes, controls: dict = None) -> bytes:
    """Ortak paket formatini olusturur:
       SENSOR_ID|DATA|PARITY:x;CRC16:xxxx;CHECKSUM:xxxx\n
    """
    sid_bytes = as_bytes(sensor_id)
    data_bytes = as_bytes(data)

    if any(b in data_bytes for b in FORBIDDEN_BYTES):
        raise ProtocolError("DATA yasakli bayt (\\n veya \\r) iceriyor.")
    if FIELD_SEP in data_bytes:
        raise ProtocolError("DATA alan ayraci (|) iceriyor.")

    if controls is None:
        controls = compute_all(data_bytes)

    ctrl_parts = [
        as_bytes(name) + KV_SEP + as_bytes(controls[name])
        for name in METHODS
    ]
    ctrl_bytes = METH_SEP.join(ctrl_parts)

    return sid_bytes + FIELD_SEP + data_bytes + FIELD_SEP + ctrl_bytes + TERMINATOR


def parse_packet(raw_packet: bytes) -> tuple:
    """Gelen ham paketi (sensor_id: str, data: bytes, controls: dict) olarak ayristirir."""
    if not raw_packet:
        raise ProtocolError("Bos paket.")

    line = raw_packet.rstrip(b"\r\n")
    parts = line.split(FIELD_SEP)
    if len(parts) != 3:
        raise ProtocolError(f"Gecersiz alan sayisi: {len(parts)} (3 bekleniyor)")

    sid_bytes, data_bytes, ctrl_bytes = parts
    sensor_id = sid_bytes.decode(ENCODING, errors="replace")

    controls = {}
    for item in ctrl_bytes.split(METH_SEP):
        if KV_SEP not in item:
            raise ProtocolError(f"Hatali kontrol alani: {item!r}")
        k, v = item.split(KV_SEP, 1)
        controls[k.decode(ENCODING, errors="replace")] = v.decode(ENCODING, errors="replace")

    for method in METHODS:
        if method not in controls:
            raise ProtocolError(f"Eksik kontrol metodu: {method}")

    return sensor_id, data_bytes, controls


# ---------------------------------------------------------------------------
# 4. SOKET OKUMA / YAZMA YARDIMCILARI
# ---------------------------------------------------------------------------

def send_packet(sock, packet: bytes) -> None:
    """Paketi soket uzerinden eksiksiz gonderir."""
    sock.sendall(packet)


def recv_packet(sock, max_bytes: int = 65536) -> bytes:
    """Soketten TERMINATOR (\\n) gelene kadar byte-byte paket okur."""
    buffer = bytearray()
    while len(buffer) < max_bytes:
        chunk = sock.recv(1)
        if not chunk:
            break
        buffer.extend(chunk)
        if chunk == TERMINATOR:
            break
    return bytes(buffer)
