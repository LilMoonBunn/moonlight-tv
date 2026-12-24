# Hardware

This is exactly what Moonlight TV was built and tested on. Nothing here is required to be identical; the table at the end says what actually matters.

## The mini PC

An Intel mini PC that the author got for free (the exact model is not recorded here); the CRT TV cost $25. Old or discarded hardware is perfect for this. These are the specifications the machine reports:

| Part | What the machine reports |
|---|---|
| CPU | 12th-gen Intel Core i5-1235U (12 threads, boosts to 4.4 GHz) |
| Memory | 32 GB (30 GiB usable) |
| Storage | 1 TB NVMe SSD (Crucial P3, 915 GiB usable) |
| Graphics | Intel Iris Xe (Alder Lake-UP3 GT2), video decoding done in hardware |
| Network | Wired Ethernet (used) and an Intel Wi-Fi 6 AX200 card |
| OS | Ubuntu 26.04 LTS, XFCE desktop |
| Python | 3.14 |

Why it is more than enough: the player is mpv, which decodes 720p H.264 easily; the guide is drawn with Pillow into a Tk window at 800x600. Typical load while playing is well under 1 on 12 threads, and memory use is a few GB (most of the 30 GiB is the file cache for the video library). A Raspberry-Pi-class machine could do a lot of this, but the cam channels, the guide and the schedule building are comfortable on a PC of this size.

## The display chain

```
mini PC --HDMI--> HDMI-to-component converter/scaler --> Toshiba CRT TV (4:3)
```

- The desktop is forced to **800x600 at 75 Hz** by `moonlight/bin/crt-screen.sh`.
- CRTs overscan, so the script shrinks the picture so the whole desktop sits inside the visible area. The margins (left, right, top, bottom, in pixels) are stored in `~/.config/crt-margins` and set with `crt-screen.sh LEFT RIGHT TOP BOTTOM`.
- Audio goes out over HDMI. `moonlight/bin/hdmi-audio.sh` keeps the default PipeWire sink on whichever HDMI port has a display attached (the port number can change between boots). **The sound card id inside it (`alsa_card.pci-0000_00_1f.3`) is specific to this machine**; find yours with `pactl list short cards` and edit the script.
- The PC cannot tell whether the TV is on (a converter has no CEC), so there is no automatic power handling.

## The remote

A **RUPA G60S PRO** rechargeable mini Bluetooth keyboard / voice remote with a touchpad and a 2.4 GHz USB dongle: <https://www.amazon.com/dp/B0CRR58TJX>. It also works over Bluetooth. It sends ordinary key events (and a right mouse click for Back), so no special driver is needed. See [remote.md](remote.md) for the codes and what each button does.

## What actually matters if you build your own

| Need | Why |
|---|---|
| A PC with Linux, working hardware video decode, and an output your TV can accept | mpv plays everything |
| A way to a 4:3 CRT (or any TV: change the 800x600 settings in `crt-screen.sh` and the `W, H` constants in `guide_crt.py`) | the guide is drawn for 800x600 |
| An input device that produces key events (any remote or keyboard) | `fs42-remote.py` reads `/dev/input` |
| Roughly 8 GB RAM, any recent multi-core CPU, SSD storage sized for your library | comfortable headroom |
