# Daily comics for the Daily sleep screen (UPL-74)

`xkcd_daily.py` builds 366 sleep images (`daily/MM-DD.bmp`, 528x792 24-bit BMP for the X3) from xkcd (CC BY-NC 2.5; each image carries a credit line).

```
python3 -m venv .venv && .venv/bin/pip install pillow
.venv/bin/python -I xkcd_daily.py <cache_dir> <out_dir> [--seed 74]
```

Copy `<out_dir>/daily/` to the SD card root as `/daily/`, then set Sleep Screen to Daily. Same seed gives the same calendar. Far Side scans (your own) can replace individual days later with the same file names.
