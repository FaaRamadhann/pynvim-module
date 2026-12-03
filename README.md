[English](README_EN.md) | **Bahasa Indonesia**

# Faa PyVim

Modul Magisk / KernelSU / APatch untuk **PyVim**, editor teks modal yang
berjalan di terminal dan ditulis dengan Python.

Modul ini menyediakan tiga perintah:

```text
pyvim
pynvim
pyvi
```

Ketiganya menjalankan `pyvim.py` yang sama. Source PyVim tidak membedakan
perilaku berdasarkan `sys.argv[0]`, jadi `pynvim` dan `pyvi` hanya meneruskan
argumen ke `/system/bin/pyvim`.

`vi` dan `vim` sengaja **tidak** disediakan, sehingga binary bawaan ROM tetap
utuh.

## Runtime Python sudah dibundel

Python sudah disertakan di dalam modul ini. Kamu **tidak perlu** memasang
[`FaaRamadhann/Magisk-Python`](https://github.com/FaaRamadhann/Magisk-Python)
lebih dulu.

```text
Python 3.14.7 (CPython, arm64-v8a / AArch64)
  interpreter : /system/bin/pyvim-python3.14
  PYTHONHOME  : /system/lib64/faapyvim
                ├─ libpython3.14.so
                ├─ libssl_python.so, libcrypto_python.so, libsqlite3_python.so
                └─ lib/python3.14/  (stdlib + lib-dynload)
```

Runtime disimpan di direktori privat `faapyvim` dengan pola yang sama seperti
FaaDL (`/system/lib64/<app>` + `PYTHONHOME` privat). Konsekuensinya:

- Tidak dibuat symlink `/system/bin/python3`, jadi modul ini tidak bentrok
  dengan modul `faapython` bila keduanya terpasang.
- Tidak ada file di luar `/system/lib64/faapyvim` yang diubah.
- Runtime yang dibundel hanya untuk arm64. Perangkat x86_64 belum didukung
  oleh rilis ini.

Launcher mengatur `PYTHONHOME`, `LD_LIBRARY_PATH`, `PYTHONPATH`,
`PYTHONDONTWRITEBYTECODE=1`, dan `PYTHONNOUSERSITE=1` sebelum menjalankan
interpreter privat. Tidak ada `pip install` saat runtime.

Kalau interpreter atau stdlib yang dibundel hilang, launcher berhenti dengan
kode `127` dan mencetak:

```text
[PyVim] ERROR: interpreter bundled tidak ditemukan: /system/bin/pyvim-python3.14
[PyVim] Reinstall modul Faa PyVim.
```

## Instalasi

1. Pasang `faapyvim` dari file ZIP lewat aplikasi Magisk / KernelSU / APatch.
2. Reboot agar mount `/system/bin` dan `/system/lib64` aktif.
3. Jalankan `pyvim --version`.

Installer akan memeriksa runtime Python, source PyVim, dan dependency yang
dibundel, lalu menampilkan `OK: PyVim siap dipakai.` atau pesan error yang
jelas.

## Build

Dari root repository:

```sh
python zip.py
```

Output:

```text
build/faapyvim-v0.2.3.zip
```

ZIP berisi `module.prop` di root (bukan di dalam folder bersarang), dan
`system/bin/*` beserta interpreter disimpan dengan permission executable.

Varian lain:

```sh
python zip.py --no-version          # build/faapyvim.zip
python zip.py -o test.zip           # build/test.zip
```

`zip.py` memvalidasi sebelum menulis ZIP:

- semua file wajib dan direktori runtime tersedia;
- interpreter yang dibundel adalah ELF AArch64 (`e_machine=183`);
- versi dependency vendor cocok dengan `requirements-vendor.txt`;
- tidak ada `__pycache__` yang ikut;
- tidak ada interpreter `python*` telanjang di `/system/bin`;
- library hanya berada di bawah `system/lib64/faapyvim/`;
- shell script memakai LF, bukan CRLF;
- nama entry ZIP memakai `/`, bukan `\`;
- `module.prop` berada di root ZIP;
- launcher dan interpreter tetap memiliki executable bit.

## Dependency yang dibundel

| Paket | Versi | Kegunaan |
| --- | --- | --- |
| `prompt_toolkit` | 3.0.53 | Framework TUI yang dipakai PyVim |
| `pygments` | 2.21.0 | Syntax highlighting |
| `wcwidth` | 0.2.14 | Dependency `prompt_toolkit` (pure Python) |

Ketiganya pure Python. File license dan metadata tetap disertakan di
`system/etc/pyvim/vendor/*.dist-info/` agar atribusi tidak hilang. `wcwidth`
dipin ke 0.2.14 karena wheel 0.9.x berisi ekstensi binary; 0.2.14 adalah rilis
pure Python yang memenuhi kebutuhan `prompt_toolkit` (`wcwidth>=0.1.4`).

Atribusi dan license runtime ada di
`system/etc/pyvim/runtime/NOTICE.txt` dan
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`.

## Penggunaan

```sh
pyvim                 # buffer kosong
pyvim main.py         # buka file
pyvim a.py b.txt      # beberapa buffer
pynvim main.py        # alias
pyvi main.py          # alias
pyvim --help
pyvim --version
```

Di dalam PyVim:

- `i`, `a`, `o`, `O` masuk Insert mode
- `h/j/k/l` untuk bergerak
- `:w`, `:q`, `:wq`, `:q!` untuk simpan/keluar
- `:e FILE`, `:bn`, `:bp`, `:ls`, `:buffer N`
- `:set number`, `:set wrap`, `:%s/old/new/g`
- `/` untuk mencari, `n`/`N` untuk hasil berikutnya/sebelumnya

## Path

| Path | Fungsi |
| --- | --- |
| `/system/bin/pyvim` | launcher utama |
| `/system/bin/pynvim` | alias |
| `/system/bin/pyvi` | alias |
| `/system/bin/pyvim-python3.14` | interpreter CPython bundled (arm64) |
| `/system/lib64/faapyvim/` | `PYTHONHOME` bundled (stdlib + shared library) |
| `/system/etc/pyvim/launcher.py` | validasi runtime + bootstrap |
| `/system/etc/pyvim/pyvim.py` | source PyVim (versi disamakan dengan modul) |
| `/system/etc/pyvim/vendor/` | dependency pure-Python yang dibundel |

## Troubleshooting

| Gejala | Solusi |
| --- | --- |
| `[PyVim] ERROR: interpreter bundled tidak ditemukan` | Reinstall ZIP PyVim; jangan menyalin file modul secara manual. |
| `[PyVim] ERROR: runtime Python bundled tidak lengkap` | Reinstall ZIP; struktur runtime tidak utuh. |
| `[PyVim] ERROR: dependency bundled ... tidak ditemukan` | Reinstall ZIP; folder vendor tidak lengkap. |
| `pyvim: not found` | Reboot setelah memasang modul; cek `ls -l /system/bin/pyvim`. |
| Editor terbuka tapi tombol tidak berfungsi | Pakai terminal/TTY sungguhan (`adb shell`, terminal emulator, atau root shell). |
| Perangkat x86_64 | Belum didukung; runtime yang dibundel hanya arm64. |

## Line ending

Saat menyimpan, PyVim menormalkan `CRLF` dan `CR` menjadi `LF`, lalu menulis
byte UTF-8 mentah tanpa konversi newline dari OS. File yang dibuka dengan CRLF
akan tersimpan sebagai LF.

## Lisensi

Kode Faa PyVim dilisensikan di bawah **GNU General Public License v3.0 atau
lebih baru (GPL-3.0-or-later)**. Teks lengkapnya ada di [`LICENSE`](LICENSE).

Komponen pihak ketiga tetap memakai lisensinya masing-masing:

| Komponen | Lisensi |
| --- | --- |
| CPython 3.14.7 | PSF License |
| prompt_toolkit | BSD-3-Clause |
| Pygments | BSD-2-Clause |
| wcwidth | MIT |
| Faa Magisk Python (packaging/wrapper) | MIT |

Notice lengkap ada di `system/etc/pyvim/runtime/NOTICE.txt`,
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`, dan
`system/etc/pyvim/vendor/*.dist-info/`.

## Catatan

- Sudah divalidasi secara statis dan dengan Python host 3.15.2; eksekusi di
  perangkat belum bisa dilakukan karena tidak ada perangkat Android yang
  terhubung lewat adb.
- Runtime menambah sekitar 30,5 MB (uncompressed) ke modul; ZIP sekitar 11,2 MB.
- `/system` bersifat read-only, jadi launcher mengatur
  `PYTHONDONTWRITEBYTECODE=1`.
- `PYTHONNOUSERSITE=1` mencegah site-packages pengguna menimpa dependency
  yang dibundel.
- Modul ini tidak mengubah Faa Magisk Python, FaaDL, atau binary `vi`/`vim`
  bawaan ROM.
