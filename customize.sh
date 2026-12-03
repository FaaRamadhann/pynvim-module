#!/system/bin/sh
# customize.sh - Faa PyVim (Magisk / KernelSU / APatch)
#
# PyVim TIDAK membundel Python. Runtime diambil dari modul Faa Magisk Python
# (id: faapython), yang menyediakan /system/bin/python3 + python3.14.

SKIPUNZIP=0

if [ -z "$MODPATH" ]; then
  MODPATH="/data/adb/modules/faapyvim"
fi

if ! command -v ui_print >/dev/null 2>&1; then
  ui_print() { echo "$1"; }
fi

MODVER="0.1.0"
if [ -f "$MODPATH/module.prop" ]; then
  MODVER=$(grep "^version=" "$MODPATH/module.prop" 2>/dev/null | cut -d= -f2)
  [ -z "$MODVER" ] && MODVER="0.1.0"
fi

ui_print " "
ui_print "   =========================================="
ui_print "      Faa PyVim v$MODVER"
ui_print "      editor teks modal terminal"
ui_print "      by Faa Ramadhan"
ui_print "   =========================================="
ui_print " "

# Izin dasar. system/bin harus executable; source/vendor cukup 0644.
if command -v set_perm_recursive >/dev/null 2>&1; then
  set_perm_recursive "$MODPATH" 0 0 0755 0644
  set_perm_recursive "$MODPATH/system/bin" 0 0 0755 0755
  set_perm_recursive "$MODPATH/system/etc/pyvim" 0 0 0755 0644
fi

for b in pyvim pynvim vi vim; do
  [ -f "$MODPATH/system/bin/$b" ] && chmod 0755 "$MODPATH/system/bin/$b" 2>/dev/null
done
[ -f "$MODPATH/customize.sh" ] && chmod 0755 "$MODPATH/customize.sh" 2>/dev/null
[ -f "$MODPATH/META-INF/com/google/android/update-binary" ] && \
  chmod 0755 "$MODPATH/META-INF/com/google/android/update-binary" 2>/dev/null

# Launcher harus bisa dieksekusi dari shell non-root. File data PyVim hanya
# dibaca oleh Python, jadi label system_file sudah cukup.
chcon -R u:object_r:shell_exec:s0 "$MODPATH/system/bin" 2>/dev/null || true
chcon -R u:object_r:system_file:s0 "$MODPATH/system/etc/pyvim" 2>/dev/null || true

ui_print "- Memeriksa Faa Magisk Python..."
PYTHON="/system/bin/python3"
PYVIM_HOME="$MODPATH/system/etc/pyvim"

if [ ! -x "$PYTHON" ]; then
  ui_print "! ERROR: Faa Magisk Python is required."
  ui_print "! /system/bin/python3 tidak ditemukan."
  ui_print "! Install FaaRamadhann/Magisk-Python first, lalu reboot."
  ui_print "! PyVim belum bisa dijalankan sebelum dependency tersedia."
  exit 0
fi

PYVER=$("$PYTHON" --version 2>&1)
ui_print "- Runtime: $PYVER"

PYTHONPATH="$PYVIM_HOME/vendor:$PYVIM_HOME" \
PYTHONDONTWRITEBYTECODE=1 \
PYTHONNOUSERSITE=1 \
  "$PYTHON" "$PYVIM_HOME/launcher.py" --version
PYTEST=$?

if [ "$PYTEST" -eq 0 ]; then
  ui_print "- OK: runtime, pyvim.py, dan dependency bundled berfungsi."
else
  ui_print "! ERROR: tes runtime PyVim gagal."
  ui_print "! Pastikan Faa Magisk Python (faapython) terinstall dan sudah reboot."
  ui_print "! Jika modul Python baru dipasang, reboot lalu install ulang PyVim."
fi

ui_print " "
ui_print "- Selesai. Reboot, lalu jalankan: pyvim, pynvim, vi, atau vim."
ui_print " "
