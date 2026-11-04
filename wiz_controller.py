"""WiZ ampul kontrolü, yerel UDP (port 38899). Anahtar ya da bulut girişi yok.

WiZ uygulamasında Ayarlar > Güvenlik > yerel iletişime izin verilmiş olmalı; kapalıyken
okuma çalışır ama her setPilot "Invalid params" döner.
"""
import json
import os
import socket
import time

PORT = 38899
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(HERE, 'config.json')
STATE_FILE = os.path.join(HERE, '.state.json')

# Eski ampul betiğiyle aynı ölçek: temp 0 = sıcak, 100 = soğuk. WiZ beyaz aralığı Kelvin.
KELVIN_MIN = 2200
KELVIN_MAX = 6500
# Parlaklık verilmeyen beyaz açılış (on, toggle) bununla yanar; beyaz %100'de ısınıyor.
DEFAULT_DIM = 50
# Renkte ısınma sorun değil (Eser), Tuya betiği de rengi tam parlaklıkta veriyordu.
DEFAULT_RGB_DIM = 100

CYCLE_COLORS = [
    {"value": (255, 0, 0), "name": "Kırmızı"},
    {"value": (0, 255, 0), "name": "Yeşil"},
    {"value": (0, 0, 255), "name": "Mavi"},
    {"value": (255, 255, 0), "name": "Sarı"},
    {"value": (0, 255, 255), "name": "Turkuaz"},
    {"value": (255, 0, 255), "name": "Mor"},
    {"value": (255, 128, 0), "name": "Turuncu"},
]


def _load_json(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _save_json(path, data):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def discover(timeout=2.0, mac=None):
    """Yayınla ağdaki WiZ ampulleri bulur. [(ip, mac), ...] döner."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(0.3)
    msg = json.dumps({"method": "getPilot", "params": {}}).encode()
    try:
        s.sendto(msg, ('255.255.255.255', PORT))
    except OSError:
        pass
    found = {}
    end = time.time() + timeout
    while time.time() < end:
        try:
            data, addr = s.recvfrom(4096)
        except socket.timeout:
            continue
        except OSError:
            break
        try:
            res = json.loads(data.decode()).get('result', {})
        except Exception:
            continue
        m = res.get('mac')
        if m:
            found[addr[0]] = m
            if mac and m.lower() == mac.lower():
                break
    s.close()
    return list(found.items())


class WizBulbController:
    def __init__(self, ip=None):
        cfg = _load_json(CONFIG_FILE)
        self.mac = os.environ.get('WIZ_MAC') or cfg.get('mac')
        self.ip = ip or os.environ.get('WIZ_IP') or cfg.get('ip')
        if not self.ip:
            self._rediscover()

    def _rediscover(self):
        bulbs = discover(mac=self.mac)
        if self.mac:
            bulbs = [b for b in bulbs if b[1].lower() == self.mac.lower()]
        if not bulbs:
            raise ConnectionError("Ağda WiZ ampul bulunamadı (UDP 38899 yanıt yok).")
        if len(bulbs) > 1 and not self.mac:
            ips = ', '.join(ip for ip, _ in bulbs)
            raise ConnectionError(f"Birden fazla WiZ ampul var ({ips}); config.json'a mac yaz.")
        self.ip, self.mac = bulbs[0]
        cfg = _load_json(CONFIG_FILE)
        cfg.update({'ip': self.ip, 'mac': self.mac})
        _save_json(CONFIG_FILE, cfg)

    def _send_once(self, method, params):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1.0)
        msg = json.dumps({"method": method, "params": params}).encode()
        try:
            for _ in range(3):
                s.sendto(msg, (self.ip, PORT))
                try:
                    data, _ = s.recvfrom(4096)
                    return json.loads(data.decode())
                except socket.timeout:
                    continue
            return None
        finally:
            s.close()

    def _call(self, method, params=None):
        params = params or {}
        res = self._send_once(method, params)
        if res is None:
            # IP değişmiş olabilir (DHCP): MAC ile yeniden bul, bir kez daha dene.
            self._rediscover()
            res = self._send_once(method, params)
        if res is None:
            raise ConnectionError(f"Ampul yanıt vermiyor (IP: {self.ip}).")
        if 'error' in res:
            err = res['error'].get('message', res['error'])
            if method == 'setPilot':
                err = f"{err} (WiZ uygulamasında yerel iletişim izni açık mı?)"
            raise ConnectionError(f"Ampul komutu reddetti: {err}")
        return res.get('result', {})

    def _pilot(self, **params):
        return self._call('setPilot', params)

    @staticmethod
    def _kelvin(percent):
        percent = max(0, min(100, int(percent)))
        return int(KELVIN_MIN + (KELVIN_MAX - KELVIN_MIN) * percent / 100)

    @staticmethod
    def _dim(percent):
        # WiZ 10'un altını kabul etmiyor.
        return max(10, min(100, int(percent)))

    def get_status(self):
        return self._call('getPilot')

    def is_on(self):
        return bool(self.get_status().get('state'))

    def turn_on(self):
        # Son mod renkse onu korur; beyazsa %50'ye çeker.
        st = self.get_status()
        if 'r' in st:
            return self._pilot(state=True)
        return self._pilot(state=True, dimming=DEFAULT_DIM)

    def turn_off(self):
        return self._pilot(state=False)

    def toggle(self, brightness=50, color_temp=35):
        """Açıksa kapatır, kapalıysa beyaz ışıkla açar. Yeni durumu döner."""
        if self.is_on():
            self.turn_off()
            return False
        self.set_white(brightness=brightness, color_temp=color_temp)
        return True

    def set_brightness(self, percent):
        return self._pilot(state=True, dimming=self._dim(percent))

    def set_color_temp(self, percent):
        return self._pilot(state=True, temp=self._kelvin(percent))

    def set_white(self, brightness=100, color_temp=50):
        return self._pilot(state=True, temp=self._kelvin(color_temp), dimming=self._dim(brightness))

    def set_rgb(self, r, g, b, brightness=None):
        dim = DEFAULT_RGB_DIM if brightness is None else self._dim(brightness)
        return self._pilot(state=True, r=int(r), g=int(g), b=int(b), dimming=dim)

    def cycle_color(self):
        idx = _load_json(STATE_FILE).get('color_index', -1)
        idx = (idx + 1) % len(CYCLE_COLORS)
        _save_json(STATE_FILE, {'color_index': idx})
        item = CYCLE_COLORS[idx]
        self.set_rgb(*item['value'])
        return item


if __name__ == '__main__':
    for ip, mac in discover():
        print(f"{ip}  {mac}")
