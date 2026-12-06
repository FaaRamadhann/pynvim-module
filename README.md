[English](README_EN.md) | **Bahasa Indonesia**

# Faa PyVim

Modul Magisk / KernelSU / APatch untuk **PyVim v0.2.8**, editor teks modal
yang berjalan di terminal dan ditulis dengan Python.

Python 3.14.7 (arm64) dan seluruh dependency sudah dibundel. Tidak perlu
memasang modul Python terpisah dan tidak ada `pip install` saat runtime.

Modul menyediakan tiga perintah:

```text
pyvim
pynvim
pyvi
```

Ketiganya menjalankan `pyvim.py` yang sama. `pynvim` dan `pyvi` hanya
meneruskan argumen ke `/system/bin/pyvim`.

`vi` dan `vim` sengaja **tidak** disediakan, sehingga binary bawaan ROM tetap
utuh.

## Fitur

- **Mode lengkap**: `NORMAL`, `INSERT`, `REPLACE`, `VISUAL`, dan
  `VISUAL LINE`.
- **Navigasi modal**: `h/j/k/l`, `w/b/e`, `0/^/$`, `G`, dan tombol panah.
- **Editing**: `i`, `a`, `I`, `A`, `o`, `O`, `x`, `D`, `C`, dan `R`.
- **Visual selection**: `v` (per karakter) dan `V` (per baris), lalu `y`
  untuk copy, `d`/`x` untuk cut, atau `c` untuk cut + masuk Insert.
- **Register + clipboard**: `p`/`P` menempel isi register. Saat copy, PyVim
  juga mencoba mengirim teks ke clipboard sistem lewat `pyperclip`; kalau
  tidak tersedia, register internal tetap bekerja.
- **Bracketed paste**: paste multiline tidak menyalin indentasi baris
  sebelumnya, dan `CRLF`/`CR` dinormalkan menjadi `LF`.
- **Replace mode**: `R` menimpa karakter di bawah kursor; `Backspace`
  mengembalikan karakter asli, dan `Delete`/`Tab`/paste bekerja.
- **Undo/redo**: `u`, `Ctrl+Z`, `Ctrl+Y`.
- **Multi-buffer**: `:bn`, `:bp`, `:ls`, `:buffer N`, `Ctrl+N`, `Ctrl+P`.
- **Search**: `/` maju, `?` mundur, lalu `n`/`N`.
- **Substitute**: `:s/old/new/` dan `:%s/old/new/g`.
- **Opsi tampilan**: `:set number`, `:set nonumber`, `:set wrap`,
  `:set nowrap`.
- **Lompat baris**: `:{nomor}`.
- **Simpan selalu LF**: `CRLF`/`CR` dinormalkan saat menulis file.
- **CLI**: `--clean`, `--cmd`, serta opsi kompatibilitas `--noplugin`,
  `--config PATH`, dan `-u FILE` (pemuatan konfigurasi belum diimplementasikan).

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
- File runtime hanya ada di `/system/bin/pyvim-python3.14` dan
  `/system/lib64/faapyvim`; tidak ada interpreter `python*` telanjang di
  `/system/bin`.
- Runtime yang dibundel hanya untuk arm64. Perangkat x86_64 belum didukung
  oleh rilis ini.

Launcher mengatur `PYTHONHOME`, `LD_LIBRARY_PATH`, `PYTHONPATH`,
`PYTHONDONTWRITEBYTECODE=1`, dan `PYTHONNOUSERSITE=1` sebelum menjalankan
interpreter privat.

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
build/faapyvim-v0.2.8.zip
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

| Paket | Versi | Lisensi | Kegunaan |
| --- | --- | --- | --- |
| `prompt_toolkit` | 3.0.53 | BSD-3-Clause | Framework TUI, visual mode, bracketed paste |
| `pygments` | 2.21.0 | BSD-2-Clause | Syntax highlighting |
| `wcwidth` | 0.2.14 | MIT | Dependency `prompt_toolkit` |
| `pyperclip` | 1.11.0 | BSD-3-Clause | Sinkronisasi clipboard sistem (opsional) |

Semua dependency pure Python. File license dan metadata disertakan di
`system/etc/pyvim/vendor/*.dist-info/`.

`wcwidth` dipin ke 0.2.14 karena wheel 0.9.x berisi ekstensi binary; 0.2.14
adalah rilis pure Python yang memenuhi kebutuhan `prompt_toolkit`
(`wcwidth>=0.1.4`).

Atribusi dan license runtime ada di
`system/etc/pyvim/runtime/NOTICE.txt` dan
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`.

## Penggunaan

```sh
pyvim                 # buffer kosong
pyvim main.py         # buka file
pyvim a.py b.txt      # beberapa buffer
pyvim --cmd 'set number' main.py  # command sebelum UI
pynvim main.py        # alias
pyvi main.py          # alias
pyvim --help
pyvim --version
```

### Mode Normal

| Tombol | Fungsi |
| --- | --- |
| `h/j/k/l`, panah | Gerak kursor |
| `w/b/e` | Navigasi per kata |
| `0/^/$` | Awal baris / karakter non-spasi pertama / akhir baris |
| `G` | Baris terakhir |
| `i/a/I/A/o/O` | Masuk Insert mode |
| `x` | Hapus karakter |
| `D` | Hapus sampai akhir baris |
| `C` | Hapus sampai akhir baris lalu Insert |
| `R` | Masuk Replace mode (Backspace mengembalikan karakter asli) |
| `u`, `Ctrl+Z` | Undo |
| `Ctrl+Y` | Redo |
| `p/P` | Paste register setelah/sebelum kursor |
| `v/V` | Visual per karakter/baris |
| `:` | Command line |
| `/` | Search maju |
| `?` | Search mundur |
| `n/N` | Hasil berikutnya/sebelumnya |

### Visual mode

| Tombol | Fungsi |
| --- | --- |
| `y`, `Ctrl+C` | Copy selection ke register + clipboard sistem |
| `d/x` | Cut selection |
| `c` | Cut selection lalu masuk Insert |
| `v` | Ganti Visual karakter ↔ Visual baris |
| `h/j/k/l`, `w/b/e`, `0/$`, `G` | Perluas selection |

### Ex commands

| Command | Fungsi |
| --- | --- |
| `:w`, `:w file` | Simpan |
| `:q`, `:q!` | Keluar / keluar paksa |
| `:wq` | Simpan lalu keluar |
| `:x` | Simpan bila ada perubahan, lalu keluar |
| `:e file` | Buka file |
| `:bn`, `:bp` | Buffer berikutnya/sebelumnya |
| `:ls`, `:buffer N` | Daftar/pilih buffer |
| `:set number`, `:set nonumber` | Tampilkan/sembunyikan nomor baris |
| `:set wrap`, `:set nowrap` | Aktifkan/nonaktifkan wrap |
| `:s/old/new/`, `:%s/old/new/g` | Substitute |
| `:{nomor}` | Lompat ke baris |
| `:help` | Bantuan singkat |

## Line ending

Saat menyimpan, PyVim menormalkan `CRLF` dan `CR` menjadi `LF`, lalu menulis
byte UTF-8 mentah tanpa konversi newline dari OS. File yang dibuka dengan CRLF
akan tersimpan sebagai LF.

## Perubahan 0.2.8

Rilis ini berfokus pada perbaikan bug:

- Replace mode: `Backspace` mengembalikan karakter yang ditimpa; `Delete`,
  `Tab`, tombol panah, dan paste multiline bekerja; `Esc` menyimpan sesi
  replace ke undo.
- Reverse search: `?` mencari mundur, dan `n`/`N` mengikuti arah pencarian.
- `$` menempatkan kursor di karakter terakhir baris, jadi `x` tidak lagi
  menggabungkan baris.
- Paste baris (linewise) menempatkan kursor di awal blok yang ditempel.
- Pindah buffer menyimpan perubahan yang belum di-snapshot ke undo.
- `:x` hanya menulis file bila ada perubahan; `:wq` tetap selalu menulis.
- `Ctrl+C` di visual mode menyalin selection, bukan keluar dari editor.
- `:s` dan `:%s` sekarang tercatat di undo.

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
| pyperclip | BSD-3-Clause |
| Faa Magisk Python (packaging/wrapper) | MIT |

Notice lengkap ada di `system/etc/pyvim/runtime/NOTICE.txt`,
`system/etc/pyvim/runtime/LICENSE-Magisk-Python.txt`, dan
`system/etc/pyvim/vendor/*.dist-info/`.

## Catatan

- Sudah divalidasi secara statis dan dengan Python host 3.15.2; eksekusi di
  perangkat belum bisa dilakukan karena tidak ada perangkat Android yang
  terhubung lewat adb.
- Runtime menambah sekitar 30,5 MB (uncompressed) ke modul; ZIP sekitar 11,2 MB.
- Clipboard sistem bergantung pada tool clipboard yang tersedia di Android.
  Kalau `pyperclip` gagal, copy tetap masuk ke register internal dan paste
  `p`/`P` tetap bekerja.
- `/system` bersifat read-only, jadi launcher mengatur
  `PYTHONDONTWRITEBYTECODE=1`.
- `PYTHONNOUSERSITE=1` mencegah site-packages pengguna menimpa dependency
  yang dibundel.
- Modul ini tidak mengubah Faa Magisk Python, FaaDL, atau binary `vi`/`vim`
  bawaan ROM.

## Troubleshooting

| Gejala | Solusi |
| --- | --- |
| `[PyVim] ERROR: interpreter bundled tidak ditemukan` | Reinstall ZIP PyVim; jangan menyalin file modul secara manual. |
| `[PyVim] ERROR: runtime Python bundled tidak lengkap` | Reinstall ZIP; struktur runtime tidak utuh. |
| `[PyVim] ERROR: dependency bundled ... tidak ditemukan` | Reinstall ZIP; folder vendor tidak lengkap. |
| `pyvim: not found` | Reboot setelah memasang modul; cek `ls -l /system/bin/pyvim`. |
| Copy berhasil tapi clipboard sistem kosong | Normal di sebagian perangkat; gunakan `p`/`P` dari register internal. |
| Editor terbuka tapi tombol tidak berfungsi | Pakai terminal/TTY sungguhan (`adb shell`, terminal emulator, atau root shell). |
| Perangkat x86_64 | Belum didukung; runtime yang dibundel hanya arm64. |
