import socket

# Her soket için yarım kalan verileri tutacağımız tampon sözlüğü
_socket_buffers = {}


def paket_olustur(sensor_id: str, data: str, kontroller: dict) -> str:
    """
    Sensör ID, veri ve kontrol bilgilerini ortak paket formatına dönüştürür.
    Örnek Çıktı:
    SENSOR01|TEMP=28.5;HUM=65;AIR=42|PARITY:1;CRC16:87AF;CHECKSUM:1A2B
    """
    kontrol_parcalari = [f"{yontem}:{deger}" for yontem, deger in kontroller.items()]
    kontrol_str = ";".join(kontrol_parcalari)
    return f"{sensor_id}|{data}|{kontrol_str}"


def paket_coz(satir: str) -> tuple[str, str, dict]:
    """
    Gelen paket satırını parçalarına ayırır.
    Dönüş: (sensor_id, data, kontroller_dict)
    """
    satir = satir.strip()
    parcalar = satir.split("|")
    
    if len(parcalar) != 3:
        raise ValueError(f"Geçersiz paket formatı (3 bölüm bekleniyordu): {satir}")
    
    sensor_id, data, kontrol_str = parcalar
    kontroller = {}
    
    if kontrol_str:
        for item in kontrol_str.split(";"):
            if ":" not in item:
                raise ValueError(f"Geçersiz kontrol bilgisi formatı: {item}")
            yontem, deger = item.split(":", 1)
            kontroller[yontem] = deger
            
    return sensor_id, data, kontroller


def satir_gonder(sock: socket.socket, satir: str) -> None:
    """
    Metnin sonuna framing karakteri (\\n) ekleyerek TCP soketi üzerinden gönderir.
    """
    if not satir.endswith("\n"):
        satir += "\n"
    sock.sendall(satir.encode("utf-8"))


def satir_al(sock: socket.socket) -> str | None:
    """
    TCP soketinden '\\n' karakterini görene kadar bayt okur.
    Birleşik gelen paketlerin kalan kısmını bir sonraki çağrı için tamponda saklar.
    Bağlantı kapandıysa None döndürür.
    """
    sock_id = sock.fileno()
    if sock_id not in _socket_buffers:
        _socket_buffers[sock_id] = ""

    while "\n" not in _socket_buffers[sock_id]:
        try:
            veri = sock.recv(1024)
        except ConnectionResetError:
            veri = b""
            
        if not veri:
            # Bağlantı koptu; tamponda kalan son bir parça varsa onu döndür, yoksa temizle
            kalan = _socket_buffers.pop(sock_id, "")
            return kalan if kalan else None
            
        _socket_buffers[sock_id] += veri.decode("utf-8", errors="replace")

    satir, kalan = _socket_buffers[sock_id].split("\n", 1)
    _socket_buffers[sock_id] = kalan
    return satir


def tampon_temizle(sock: socket.socket) -> None:
    """Soket kapatılırken bellekte tampon kalmaması için temizlik yapar."""
    _socket_buffers.pop(sock.fileno(), None)


# --- TEK BAŞINA TEST BLOĞU ---
if __name__ == "__main__":
    print("=== protocol.py Test Başlıyor ===")
    
    # 1. Paket Oluşturma ve Çözme Testi
    ornek_kontroller = {"PARITY": "1", "CRC16": "87AF", "CHECKSUM": "1A2B"}
    paket = paket_olustur("SENSOR01", "TEMP=28.5;HUM=65;AIR=42", ornek_kontroller)
    print(f"Oluşturulan Paket : {paket}")
    
    s_id, veri, cozulmus_kontroller = paket_coz(paket)
    assert s_id == "SENSOR01"
    assert veri == "TEMP=28.5;HUM=65;AIR=42"
    assert cozulmus_kontroller == ornek_kontroller
    print("Paket Çözme Testi : BAŞARILI")
    
    # 2. Gerçek TCP Soket Üzerinde Birleşik (Sticky) Paket Testi
    s1, s2 = socket.socketpair()
    satir_gonder(s1, "SENSOR01|TEMP=20.0|PARITY:0")
    satir_gonder(s1, "SENSOR01|TEMP=25.0|PARITY:1")
    
    gelen1 = satir_al(s2)
    gelen2 = satir_al(s2)
    assert gelen1 == "SENSOR01|TEMP=20.0|PARITY:0"
    assert gelen2 == "SENSOR01|TEMP=25.0|PARITY:1"
    print("TCP Framing Testi : BAŞARILI")
    
    tampon_temizle(s1)
    tampon_temizle(s2)
    s1.close()
    s2.close()
    print("=== Tüm Testler Geçti! ===")