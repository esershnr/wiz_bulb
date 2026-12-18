#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WiZ ampul CLI. Eski ampul betiğiyle aynı komutlar, YASB ve kısayollar değişmeden geçer."""
import json
import os
import sys
import time

# pythonw.exe altında stdout/stderr None olur, print() çökmesin.
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
elif hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w', encoding='utf-8')

from wiz_controller import WizBulbController

try:
    from windows_toasts import WindowsToaster, Toast
    HAS_WINDOWS_TOASTS = True
except ImportError:
    HAS_WINDOWS_TOASTS = False


def send_notification(message, title='Akıllı Ev'):
    if not HAS_WINDOWS_TOASTS:
        return
    try:
        toaster = WindowsToaster(title)
        toast = Toast()
        toast.text_fields = [message]
        toaster.show_toast(toast)
        time.sleep(1)  # toast asenkron, betik hemen kapanmasın
    except Exception:
        pass


HELP = """
Kullanım: python main.py <komut> [parametreler]...

Birden fazla komut peş peşe verilebilir (Örn: python main.py toggle bright 50 temp 35)

Komutlar:
  on                : Ampulü açar
  off               : Ampulü kapatır
  toggle            : Açıksa kapatır, kapalıysa açar (varsayılan)
  cycle-rgb         : RGB renkleri sırayla değiştirir
  status            : Ampulün mevcut durumunu gösterir
  discover          : Ağdaki WiZ ampulleri listeler
  bright <1-100>    : Parlaklık (WiZ en az 10 kabul eder)
  temp <0-100>      : Beyaz sıcaklığı (0 = sıcak 2200K, 100 = soğuk 6500K)
  rgb <r> <g> <b>   : RGB renk (Örn: python main.py rgb 255 0 0)
"""


def parse_int(args, i, name, lo, hi):
    if i + 1 >= len(args):
        raise ValueError(f"'{name}' için {lo}-{hi} arasında bir değer gerekli.")
    try:
        val = int(args[i + 1])
    except ValueError:
        raise ValueError(f"'{name}' sayı olmalı (girilen: {args[i + 1]}).")
    if not (lo <= val <= hi):
        raise ValueError(f"'{name}' {lo} ile {hi} arasında olmalı (girilen: {val}).")
    return val


def main():
    args = sys.argv[1:] or ['toggle']
    if any(a.lower() in ('-h', '--help', 'help') for a in args):
        print(HELP)
        return

    actions, bright, temp, rgb = [], None, None, None
    try:
        i = 0
        while i < len(args):
            cmd = args[i].lower()
            if cmd in ('on', 'off', 'toggle', 'cycle-rgb', 'cycle', 'status', 'discover'):
                actions.append('cycle-rgb' if cmd == 'cycle' else cmd)
                i += 1
            elif cmd == 'bright':
                bright = parse_int(args, i, 'bright', 1, 100)
                i += 2
            elif cmd == 'temp':
                temp = parse_int(args, i, 'temp', 0, 100)
                i += 2
            elif cmd == 'rgb':
                if i + 3 >= len(args):
                    raise ValueError("'rgb' için 3 değer gerekli (r g b).")
                rgb = tuple(parse_int(args, i + k, 'rgb', 0, 255) for k in range(3))
                i += 4
            else:
                print(f"Bilinmeyen komut: {cmd}")
                print(HELP)
                return
    except ValueError as e:
        print(f"Hata: {e}")
        return

    if rgb is not None and temp is not None:
        print("Hata: 'rgb' ve 'temp' birlikte kullanılamaz, sıcaklık yalnız beyaz modda geçerli.")
        return

    if 'discover' in actions:
        from wiz_controller import discover
        for ip, mac in discover():
            print(f"{ip}  {mac}")
        return

    notes = []
    try:
        bulb = WizBulbController()
        for act in actions:
            if act == 'on':
                bulb.turn_on()
                notes.append("💡 Ampul Açıldı")
            elif act == 'off':
                bulb.turn_off()
                print("Ampul KAPATILDI")
                send_notification("🌑 Ampul Kapatıldı")
                return
            elif act == 'toggle':
                if bulb.is_on():
                    bulb.turn_off()
                    print("Ampul KAPATILDI")
                    send_notification("🌑 Ampul Kapatıldı")
                    return
                if rgb is None and bright is None and temp is None:
                    bulb.set_white(brightness=50, color_temp=35)
                else:
                    bulb.turn_on()
                notes.append("💡 Ampul Açıldı")
            elif act == 'cycle-rgb':
                item = bulb.cycle_color()
                notes.append(f"🎨 Renk: {item['name']}")
            elif act == 'status':
                print(json.dumps(bulb.get_status(), indent=2, ensure_ascii=False))

        if rgb is not None:
            bulb.set_rgb(*rgb, brightness=bright)
            notes.append(f"🎨 RGB{rgb}")
        elif bright is not None and temp is not None:
            bulb.set_white(brightness=bright, color_temp=temp)
            notes.append(f"☀️ Parlaklık %{bright} | 🌡️ Sıcaklık %{temp}")
        elif bright is not None:
            bulb.set_brightness(bright)
            notes.append(f"☀️ Parlaklık %{bright}")
        elif temp is not None:
            bulb.set_color_temp(temp)
            notes.append(f"🌡️ Sıcaklık %{temp}")

        for n in notes:
            print(n)
        if notes:
            send_notification(" | ".join(notes))
    except Exception as e:
        print(f"Hata: {e}")
        # YASB'nin arka plan durum sorgusu bildirim üretmesin, widget "No answer" gösteriyor
        if actions != ['status']:
            send_notification(f"⚠️ Hata: {e}")


if __name__ == '__main__':
    main()
