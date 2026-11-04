# wiz_bulb

WiZ ("Connected by WiZ", Philips Smart LED dahil) ampulü yerel ağdan kontrol eden küçük CLI.
UDP 38899 üstünden konuşur. Anahtar, token ya da bulut girişi gerekmez, yalnız Python standart
kütüphanesi kullanılır (`windows_toasts` bildirim için isteğe bağlı).

## Kurulum

```powershell
cd scripts\wiz_bulb
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py discover
```

- WiZ uygulamasında **Ayarlar > Güvenlik > yerel iletişime izin ver** açık olmalı. Kapalıyken
  durum okunur ama her komut `Invalid params` döner.
- `config.json` gerekmez: ilk çalıştırmada ampul yayınla bulunur, IP ve MAC `config.json`'a
  yazılır. IP değişirse (DHCP) MAC ile yeniden bulunur. Birden fazla ampul varsa
  `config.example.json`'u kopyalayıp `mac` yaz. `WIZ_IP` / `WIZ_MAC` ortam değişkenleri önceliklidir.

## Komutlar

```
python main.py toggle temp 45 bright 50   # kapalıysa bu ayarla açar, açıksa kapatır
python main.py rgb 255 0 255
python main.py cycle-rgb
python main.py on | off | status | discover
python main.py bright <1-100>             # WiZ en az 10 kabul eder
python main.py temp <0-100>               # 0 = 2200K sıcak, 100 = 6500K soğuk
```

YASB widget'ı ve kısayollar `.venv\Scripts\pythonw.exe main.py ...` çağırır (konsol penceresi açılmaz).
