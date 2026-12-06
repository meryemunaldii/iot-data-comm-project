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
    """Paket formati bozuk / ayrıstirilamiyor."""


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
    """str geldiyse UTF-8'e cevirir, bytes geldiyse aynen birakir."""
    return value.encode(ENCODING) if isinstance(value, str) else bytes(value)


def to_text(data: bytes) -> str:
    """SADECE ekrana yazdirmak icin. Bozuk baytlari gosterir ama coktirmez.
       Hesaplamada ASLA kullanilmaz."""
    return data.decode(ENCODING, errors="replace")


def build_packet(sensor_id: str, data) -> bytes:
    """SENSOR_ID|DATA|PARITY:x;CRC16:xxxx;CHECKSUM:xxxx\\n
       Client 1 bu fonksiyonu cagirir."""
    data = as_bytes(data)
    control = compute_all(data)
    return build_packet_with_control(sensor_id, data, control)


def build_packet_with_control(sensor_id: str, data, control: dict) -> bytes:
    """Kontrol bilgisi DISARIDAN verilerek paket kurar.
       Server bunu kullanir: DATA bozulur ama Client 1'in hesapladigi
       kontrol bilgisi OLDUGU GIBI korunur."""
    data = as_bytes(data)
    parts = [
        "{}:{}".format(name, control[name]).encode("ascii")
        for name in METHODS
    ]
    control_field = METH_SEP.join(parts)
    return (sensor_id.encode("ascii") + FIELD_SEP
            + data + FIELD_SEP
            + control_field + TERMINATOR)


def parse_packet(line: bytes):
    """-> (sensor_id: str, data: bytes, control: dict)

    Soldan ilk '|' ve sagdan son '|' kullanilir.
    Boylece Character Insertion DATA icine '|' eklese bile paket
    dogru bolunur (naive split('|') burada cokerdi)."""
    line = line.rstrip(b"\r\n")
    if not line:
        raise ProtocolError("Bos satir")

    sensor_id, sep1, rest = line.partition(FIELD_SEP)      # soldan ilk |
    if not sep1:
        raise ProtocolError("Ayrac bulunamadi: " + repr(line[:60]))

    data, sep2, control_field = rest.rpartition(FIELD_SEP)  # sagdan son |
    if not sep2:
        raise ProtocolError("Ikinci ayrac bulunamadi: " + repr(line[:60]))

    return sensor_id.decode("ascii", errors="replace"), data, parse_control(control_field)


def parse_control(control_field: bytes) -> dict:
    """'PARITY:0;CRC16:29B1;CHECKSUM:8A2F' -> dict
       Bu alan hicbir zaman bozulmadigi icin duz decode edilebilir."""
    control = {}
    for item in control_field.split(METH_SEP):
        if not item:
            continue
        name, sep, value = item.partition(KV_SEP)
        if not sep:
            raise ProtocolError("Kontrol alani bozuk: " + repr(item))
        control[name.decode("ascii").strip().upper()] = value.decode("ascii").strip().upper()

    missing = [m for m in METHODS if m not in control]
    if missing:
        raise ProtocolError("Eksik kontrol bilgisi: " + ", ".join(missing))
    return control


# ---------------------------------------------------------------------------
# 4. DOGRULAMA  (Client 2'nin isi)
# ---------------------------------------------------------------------------

def verify(data: bytes, received_control: dict) -> dict:
    """Gelen DATA uzerinden uc degeri yeniden hesaplar ve karsilastirir.
       -> {'CRC16': {'received': '29B1', 'calculated': '4F2A', 'ok': False}, ...}"""
    calculated = compute_all(data)
    result = {}
    for name in METHODS:
        got = received_control.get(name, "")
        exp = calculated[name]
        result[name] = {"received": got, "calculated": exp, "ok": got == exp}
    return result


def format_result_table(sensor_id: str, data: bytes, result: dict) -> str:
    """Client 2'nin ekrana basacagi karsilastirma tablosu."""
    lines = []
    lines.append("Sensor ID     : {}".format(sensor_id))
    lines.append("Received Data : {}".format(to_text(data)))
    lines.append("")
    lines.append("+------------------+------------+------------+------------------+")
    lines.append("| Yontem           | Gelen      | Hesaplanan | Sonuc            |")
    lines.append("+------------------+------------+------------+------------------+")
    for name in METHODS:
        r = result[name]
        status = "DATA OK" if r["ok"] else "DATA CORRUPTED"
        lines.append("| {:<16} | {:<10} | {:<10} | {:<16} |".format(
            name, r["received"], r["calculated"], status))
    lines.append("+------------------+------------+------------+------------------+")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 5. TCP FRAMING  (arkadasimizin anlattigi birikim mantigi, tek yerde)
# ---------------------------------------------------------------------------

def recv_lines(sock, bufsize: int = 4096):
    """TCP bir akistir: bir mesaj parcalara bolunebilir ya da birden fazla
    mesaj tek okumada gelebilir. Bu generator '\\n' gorene kadar biriktirir
    ve her seferinde TAM bir satir dondurur.

        for line in recv_lines(conn):
            sensor_id, data, control = parse_packet(line)
    """
    buffer = b""
    while True:
        chunk = sock.recv(bufsize)
        if not chunk:                      # karsi taraf baglantiyi kapatti
            if buffer.strip():
                yield buffer
            return
        buffer += chunk
        while TERMINATOR in buffer:
            line, buffer = buffer.split(TERMINATOR, 1)
            if line.strip():
                yield line


def send_packet(sock, packet: bytes) -> None:
    """sendall kullanilir; send() verinin tamamini gondermeyebilir."""
    sock.sendall(packet)


# ---------------------------------------------------------------------------
# 6. FRAMING GUVENLIGI  (Server'daki hata enjeksiyonu bu kurali kullanir)
# ---------------------------------------------------------------------------

def is_frame_safe(data: bytes) -> bool:
    """Bozulmus DATA framing'i kiriyor mu? Bit Flip sonucu \\n veya \\r
       olusursa paket ikiye bolunur. Server, bozma sonucu False donerse
       baska bir bit/pozisyon secip tekrar denemelidir."""
    return not any(b in FORBIDDEN_BYTES for b in data)


# ---------------------------------------------------------------------------
# 7. OZ-TEST   ->   python protocol.py
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 62)
    print("ORTAK MODUL OZ-TESTI")
    print("=" * 62)

    # 7.1 CRC-16/CCITT-FALSE standart dogrulama degeri
    check = crc16(b"123456789")
    print("\n[1] CRC-16/CCITT-FALSE check value ('123456789')")
    print("    Beklenen: 29B1   Bulunan: {}   {}".format(
        check, "OK" if check == "29B1" else "HATA!"))

    # 7.2 Paket kurma / ayristirma
    data = "TEMP=28.5;HUM=65;AIR=42"
    packet = build_packet(SENSOR_ID, data)
    print("\n[2] Uretilen paket")
    print("    " + repr(packet))

    sid, d, ctrl = parse_packet(packet)
    print("    Ayristirildi -> {} | {} | {}".format(sid, to_text(d), ctrl))

    # 7.3 Bozulma yok -> ucu de DATA OK olmali
    print("\n[3] NO ERROR testi")
    print(format_result_table(sid, d, verify(d, ctrl)))

    # 7.4 Uc senaryo: Bit Flip / Deletion / Insertion
    clean = as_bytes(data)
    control = compute_all(clean)

    senaryolar = {
        "BIT FLIP (3. baytin 2. biti)":
            clean[:3] + bytes([clean[3] ^ 0b00000100]) + clean[4:],
        "CHARACTER DELETION (10. karakter silindi)":
            clean[:10] + clean[11:],
        "CHARACTER INSERTION ('X' 10. konuma eklendi)":
            clean[:10] + b"X" + clean[10:],
    }

    for baslik, bozuk in senaryolar.items():
        print("\n[4] " + baslik)
        print("    Orijinal : " + to_text(clean))
        print("    Bozuk    : " + to_text(bozuk))
        print("    Frame safe: " + str(is_frame_safe(bozuk)))
        res = verify(bozuk, control)
        for name in METHODS:
            r = res[name]
            print("      {:<9} gelen={:<5} hesap={:<5} -> {}".format(
                name, r["received"], r["calculated"],
                "DATA OK (YAKALAYAMADI)" if r["ok"] else "DATA CORRUPTED (yakaladi)"))

    print("\n" + "=" * 62)
