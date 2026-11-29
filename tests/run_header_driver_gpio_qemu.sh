#!/bin/bash
# Build a test-only initramfs layer; no host GPIO, SPI, I2C or network devices.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo "Usage: $0 GPIO_SIM_ARM64_IMAGE PYTHON_BUSYBOX_INITRAMFS.gz GPIO_SIM.dts WIRINGPI_ARM64.deb" >&2
    exit 2
fi
kernel=$(realpath "$1"); base=$(realpath "$2"); gpio_dt=$(realpath "$3"); package=$(realpath "$4")
[[ $(dpkg-deb -f "$package" Package) == wiringpi-orange-gpio && $(dpkg-deb -f "$package" Architecture) == arm64 ]]
repo=$(dirname "$(dirname "$(realpath "$0")")")
qemu=${QEMU_SYSTEM_AARCH64:-qemu-system-aarch64}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
guest="$work/root"
dpkg-deb -x "$package" "$guest"
test -s "$guest/usr/lib/python3/dist-packages/wiringpi_zero2w.py"
test -s "$guest/usr/lib/wiringpi-orange/libwiringPi.so"
app="$guest/driver-test"
mkdir -p "$app/core" "$app/modules" "$app/yaml"
cp "$repo"/core/{base_module,resources,spi_clock}.py "$app/core/"
for name in nfc subghz nrf24; do
    mkdir "$app/modules/$name"
    cp "$repo/modules/$name/"{__init__.py,*_driver.py,"${name}_module.py"} "$app/modules/$name/"
done
# The menu packages import PyYAML. Only its architecture-independent code is needed.
yaml_dir=$(python3 -c 'from pathlib import Path; import yaml; print(Path(yaml.__file__).parent)')
cp "$yaml_dir"/*.py "$app/yaml/"
cp "$repo/tests/test_header_driver_gpio.py" "$app/"
cat > "$app/init" <<'GUEST'
#!/bin/busybox sh
export PATH=/bin:/usr/bin NO_COLOR=1
/bin/busybox --install -s /bin
mount -t devtmpfs dev /dev && mount -t proc proc /proc && mount -t sysfs sys /sys
if python3 -IB -c '
import sys, unittest
sys.path.insert(0, "/driver-test")
import test_header_driver_gpio as suite
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(suite))
sys.exit(not result.testsRun or bool(result.skipped) or not result.wasSuccessful())
'; then echo PASS-HEADER-DRIVER-GPIO; fi
poweroff -f
GUEST
chmod +x "$app/init"
(cd "$guest" && find . -print0 | cpio --null --quiet -o -H newc | gzip -1) > "$work/driver.cpio.gz"
cat "$base" "$work/driver.cpio.gz" > "$work/initramfs.gz"
args=(-accel tcg -cpu cortex-a53 -smp 1 -m 256M -nodefaults -display none -monitor none -nic none)
"$qemu" -machine "virt,dumpdtb=$work/base.dtb" "${args[@]}"
dtc -q -@ -I dts -O dtb -o "$work/gpio.dtbo" "$gpio_dt"
fdtoverlay -i "$work/base.dtb" -o "$work/guest.dtb" "$work/gpio.dtbo"
timeout -k 5 90 "$qemu" -machine virt "${args[@]}" -no-reboot -serial stdio -kernel "$kernel" \
    -dtb "$work/guest.dtb" -initrd "$work/initramfs.gz" -append 'console=ttyAMA0 rdinit=/driver-test/init panic=1' > "$work/console" 2>&1 || { tail -60 "$work/console"; exit 1; }
tail -45 "$work/console"
grep -aq '^PASS-HEADER-DRIVER-GPIO' "$work/console"
