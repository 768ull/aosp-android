#!/usr/bin/env bash
set -Eeuo pipefail

QEMU_BIN="${QEMU_BIN:-}"
IMAGE_DIR="${ANDROID11_IMAGE_DIR:-}"
OUT_DIR="${ANDROID11_QEMU_OUT:-$RUNNER_TEMP/android11-qemu-test}"
BOOT_TIMEOUT_SECONDS="${BOOT_TIMEOUT_SECONDS:-2700}"

if [[ -z "$QEMU_BIN" || ! -x "$QEMU_BIN" ]]; then
  echo "QEMU_BIN precisa apontar para qemu-system-aarch64 executável." >&2
  exit 2
fi
if [[ -z "$IMAGE_DIR" || ! -d "$IMAGE_DIR" ]]; then
  echo "ANDROID11_IMAGE_DIR precisa apontar para a imagem SDK Android 11 ARM64." >&2
  exit 2
fi
mkdir -p "$OUT_DIR"

for file in kernel-ranchu ramdisk.img system.img vendor.img build.prop; do
  if [[ ! -s "$IMAGE_DIR/$file" ]]; then
    echo "Arquivo obrigatório ausente na imagem ARM64: $file" >&2
    find "$IMAGE_DIR" -maxdepth 1 -type f -print >&2 || true
    exit 2
  fi
done
grep -Eq '^ro.build.version.release=11$' "$IMAGE_DIR/build.prop"
grep -Eq '^ro.build.version.sdk=30$' "$IMAGE_DIR/build.prop"

# Use writable copies of the SDK templates. The source image remains immutable.
prepare_disk() {
  local name="$1" fallback_size="$2" source="$IMAGE_DIR/$1.img" target="$OUT_DIR/$1.img"
  if [[ -s "$source" ]]; then
    cp "$source" "$target"
  else
    truncate -s "$fallback_size" "$target"
    if [[ "$name" == "userdata" || "$name" == "cache" ]]; then
      MKFS="$(command -v mke2fs || true)"
      if [[ -z "$MKFS" && -x "$(brew --prefix e2fsprogs)/sbin/mke2fs" ]]; then
        MKFS="$(brew --prefix e2fsprogs)/sbin/mke2fs"
      fi
      if [[ -z "$MKFS" ]]; then
        echo "mke2fs não encontrado para preparar $name.img." >&2
        exit 2
      fi
      "$MKFS" -F -t ext4 -L "$name" "$target" >/dev/null
    fi
  fi
}
prepare_disk encryptionkey 16M
prepare_disk userdata 2G
prepare_disk cache 64M

BOOT_LOG="$OUT_DIR/android11-qemu-serial.log"
HOST_LOG="$OUT_DIR/android11-qemu-host.log"
APPEND="8250.nr_uarts=1 no_timer_check keep_bootcon earlyprintk=ttyAMA0 console=ttyAMA0,115200 mac80211_hwsim.channels=2 loop.max_part=7 printk.devkmsg=on android.bootanim=0 android.qemud=1 androidboot.boot_devices=a003600.virtio_mmio androidboot.hardware=ranchu androidboot.hardware.vulkan=ranchu androidboot.serialno=AOSP11QEMU qemu=1 qemu.avd_name=android11-native-qemu qemu.dalvik.vm.heapsize=512m qemu.encrypt=1"

echo "QEMU: $("$QEMU_BIN" --version | head -1)"
echo "Imagem: $IMAGE_DIR"
echo "Iniciando Android 11 ARM64 com QEMU 11.1.3 em TCG multithread."

"$QEMU_BIN" \
  -name android11-native-qemu \
  -nodefaults \
  -machine type=virt \
  -cpu cortex-a53 \
  -smp 4 \
  -m 2048 \
  -accel tcg,thread=multi \
  -kernel "$IMAGE_DIR/kernel-ranchu" \
  -initrd "$IMAGE_DIR/ramdisk.img" \
  -drive "if=none,index=0,id=vendor,file=$IMAGE_DIR/vendor.img,format=raw,readonly=on" \
  -device virtio-blk-device,drive=vendor \
  -drive "if=none,index=1,id=encrypt,file=$OUT_DIR/encryptionkey.img,format=raw" \
  -device virtio-blk-device,drive=encrypt \
  -drive "if=none,index=2,id=userdata,file=$OUT_DIR/userdata.img,format=raw" \
  -device virtio-blk-device,drive=userdata \
  -drive "if=none,index=3,id=cache,file=$OUT_DIR/cache.img,format=raw" \
  -device virtio-blk-device,drive=cache \
  -drive "if=none,index=4,id=system,file=$IMAGE_DIR/system.img,format=raw,readonly=on" \
  -device virtio-blk-device,drive=system \
  -device virtio-rng-device \
  -device virtio-gpu-device \
  -netdev user,id=mynet \
  -device virtio-net-device,netdev=mynet \
  -display none \
  -serial "file:$BOOT_LOG" \
  -monitor none \
  -no-reboot \
  -rtc base=utc \
  -append "$APPEND" >"$HOST_LOG" 2>&1 &

QEMU_PID=$!
cleanup() {
  kill "$QEMU_PID" 2>/dev/null || true
  wait "$QEMU_PID" 2>/dev/null || true
}
trap cleanup EXIT

DEADLINE=$((SECONDS + BOOT_TIMEOUT_SECONDS))
BOOTED=0
while (( SECONDS < DEADLINE )); do
  if [[ -s "$BOOT_LOG" ]] && grep -Eqi 'sys\.boot_completed=1|processing action \(sys\.boot_completed=1\)|boot_completed=1' "$BOOT_LOG"; then
    BOOTED=1
    break
  fi
  if ! kill -0 "$QEMU_PID" 2>/dev/null; then
    echo "QEMU encerrou antes de Android 11 sinalizar o boot completo." >&2
    break
  fi
  sleep 5
done

{
  echo "QEMU_VERSION=$("$QEMU_BIN" --version | head -1)"
  echo "ANDROID_RELEASE=11"
  echo "ANDROID_API=30"
  echo "GUEST_ABI=arm64-v8a"
  echo "TCG=multi"
  echo "BOOT_TIMEOUT_SECONDS=$BOOT_TIMEOUT_SECONDS"
  echo "BOOTED=$BOOTED"
  echo "SERIAL_LOG=$BOOT_LOG"
} > "$OUT_DIR/RESULT.txt"

if [[ "$BOOTED" -ne 1 ]]; then
  echo "O guest não confirmou sys.boot_completed=1 dentro do prazo." >&2
  tail -n 250 "$BOOT_LOG" >&2 2>/dev/null || true
  tail -n 150 "$HOST_LOG" >&2 2>/dev/null || true
  exit 1
fi

echo "ANDROID11_QEMU_TCG_BOOT=passed"
tail -n 80 "$BOOT_LOG" || true
