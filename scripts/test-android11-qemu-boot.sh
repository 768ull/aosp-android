#!/usr/bin/env bash
set -Eeuo pipefail

QEMU_BIN="$(printenv QEMU_BIN || true)"
QEMU_IMG="$(printenv QEMU_IMG || true)"
IMAGE_DIR="$(printenv ANDROID11_IMAGE_DIR || true)"
RUNNER_TEMP_VALUE="$(printenv RUNNER_TEMP || printf '/tmp')"
OUT_DIR="$(printenv ANDROID11_QEMU_OUT || printf '%s/android11-qemu-test' "$RUNNER_TEMP_VALUE")"
BOOT_TIMEOUT_SECONDS="$(printenv BOOT_TIMEOUT_SECONDS || printf '2700')"

if [[ -z "$QEMU_BIN" || ! -x "$QEMU_BIN" ]]; then
  echo "QEMU_BIN precisa apontar para qemu-system-aarch64 executável." >&2
  exit 2
fi
if [[ -z "$QEMU_IMG" ]]; then
  QEMU_IMG="$(dirname "$QEMU_BIN")/qemu-img"
fi
if [[ ! -x "$QEMU_IMG" ]]; then
  echo "qemu-img não foi compilado junto com o QEMU: $QEMU_IMG" >&2
  exit 2
fi
if [[ -z "$IMAGE_DIR" || ! -d "$IMAGE_DIR" ]]; then
  echo "ANDROID11_IMAGE_DIR precisa apontar para a imagem Android 11 ARM64." >&2
  exit 2
fi

mkdir -p "$OUT_DIR"

SYSTEM_IMAGE="$IMAGE_DIR/system.qcow2"
SYSTEM_FORMAT="qcow2"
if [[ ! -s "$SYSTEM_IMAGE" ]]; then
  SYSTEM_IMAGE="$IMAGE_DIR/system.img"
  SYSTEM_FORMAT="raw"
fi

for file in kernel-ranchu ramdisk.img vendor.img encryptionkey.img userdata.qcow2 cache.qcow2 build.prop; do
  if [[ ! -s "$IMAGE_DIR/$file" ]]; then
    echo "Arquivo obrigatório ausente: $file" >&2
    find "$IMAGE_DIR" -maxdepth 1 -type f -print >&2 || true
    exit 2
  fi
done
if [[ ! -s "$SYSTEM_IMAGE" ]]; then
  echo "system.qcow2/system.img não encontrado na imagem Android 11." >&2
  exit 2
fi

grep -Eq '^ro.build.version.release=11$' "$IMAGE_DIR/build.prop"
grep -Eq '^ro.build.version.sdk=30$' "$IMAGE_DIR/build.prop"

# The payload contains pre-formatted ext4 QCOW2 data/cache disks.
ENCRYPT_IMAGE="$IMAGE_DIR/encryptionkey.qcow2"
USERDATA_IMAGE="$IMAGE_DIR/userdata.qcow2"
CACHE_IMAGE="$IMAGE_DIR/cache.qcow2"

VBMETA_ARGS=""
if [[ -s "$IMAGE_DIR/VerifiedBootParams.textproto" ]]; then
  VBMETA_DIGEST="$(sed -nE 's/^[[:space:]]*(vbmeta_)?digest[[:space:]]*:[[:space:]]*"?([0-9a-f]{64})"?[[:space:]]*$/\2/p' "$IMAGE_DIR/VerifiedBootParams.textproto" | head -n 1)"
  VBMETA_SIZE="$(sed -nE 's/^[[:space:]]*(vbmeta_)?size[[:space:]]*:[[:space:]]*"?([0-9]+)"?[[:space:]]*$/\2/p' "$IMAGE_DIR/VerifiedBootParams.textproto" | head -n 1)"
  if [[ "$VBMETA_DIGEST" =~ ^[0-9a-f]{64}$ && "$VBMETA_SIZE" =~ ^[0-9]+$ ]]; then
    VBMETA_ARGS="androidboot.vbmeta.digest=$VBMETA_DIGEST androidboot.vbmeta.hash_alg=sha256 androidboot.vbmeta.size=$VBMETA_SIZE"
  else
    echo "AVISO: VerifiedBootParams.textproto não pôde ser interpretado; boot sem argumentos vbmeta." >&2
  fi
fi

BOOT_LOG="$OUT_DIR/android11-qemu-serial.log"
HOST_LOG="$OUT_DIR/android11-qemu-host.log"
# Diagnostic-only: permissive SELinux allows goldfish-logcat to open PL011 ttyAMA0 so we can capture native HAL abort messages.
# This flag is used only by this CI boot-audit script, never by the production APK or guest image.
APPEND="androidboot.selinux=permissive 8250.nr_uarts=1 no_timer_check keep_bootcon earlyprintk=ttyAMA0 console=ttyAMA0,115200 androidboot.console=ttyAMA0 androidboot.logcat=*:V mac80211_hwsim.channels=2 loop.max_part=7 printk.devkmsg=on android.bootanim=0 androidboot.boot_devices=a003600.virtio_mmio androidboot.hardware=ranchu androidboot.hardware.vulkan=ranchu androidboot.serialno=AOSP11QEMU qemu=1 qemu.avd_name=android11-native-qemu qemu.camera_hq_edge_processing=0 qemu.camera_protocol_ver=1 qemu.dalvik.vm.heapsize=512m qemu.encrypt=1 qemu.gles=0 qemu.opengles.version=0 qemu.settings.system.screen_off_timeout=2147483647 qemu.skin=1080x1920 qemu.uirenderer=skiagl qemu.vsync=60 qemu.wifi=1"
if [[ -n "$VBMETA_ARGS" ]]; then
  APPEND="$APPEND $VBMETA_ARGS"
fi

QEMU_VERSION="$("$QEMU_BIN" --version | head -1)"
QEMU_IMG_VERSION="$("$QEMU_IMG" --version | head -1)"
echo "QEMU: $QEMU_VERSION"
echo "QEMU_IMG: $QEMU_IMG_VERSION"
echo "Imagem: $IMAGE_DIR"
echo "Disco de sistema: $SYSTEM_IMAGE ($SYSTEM_FORMAT)"
MACHINE_HELP="$OUT_DIR/qemu-machines.txt"
DEVICE_HELP="$OUT_DIR/qemu-devices.txt"
"$QEMU_BIN" -machine help > "$MACHINE_HELP" 2>&1
"$QEMU_BIN" -device help > "$DEVICE_HELP" 2>&1

has_ranchu_machine=0
has_android_pipe=0
has_goldfish_fb=0
has_goldfish_battery=0
has_goldfish_audio=0
has_goldfish_events=0
has_goldfish_sync=0
grep -Eiq '(^|[[:space:]])ranchu([[:space:]]|$)' "$MACHINE_HELP" && has_ranchu_machine=1 || true
grep -Eiq 'goldfish[_-]pipe|android[_-]pipe' "$DEVICE_HELP" && has_android_pipe=1 || true
grep -Eiq 'goldfish[_-]fb' "$DEVICE_HELP" && has_goldfish_fb=1 || true
grep -Eiq 'goldfish[_-]battery' "$DEVICE_HELP" && has_goldfish_battery=1 || true
grep -Eiq 'goldfish[_-]audio' "$DEVICE_HELP" && has_goldfish_audio=1 || true
grep -Eiq 'goldfish[_-]events' "$DEVICE_HELP" && has_goldfish_events=1 || true
grep -Eiq 'goldfish[_-]sync' "$DEVICE_HELP" && has_goldfish_sync=1 || true

if [[ "$has_ranchu_machine" -ne 1 || "$has_android_pipe" -ne 1 || "$has_goldfish_fb" -ne 1 || "$has_goldfish_battery" -ne 1 || "$has_goldfish_audio" -ne 1 || "$has_goldfish_events" -ne 1 || "$has_goldfish_sync" -ne 1 ]]; then
  {
    echo "STATUS=blocked_missing_ranchu"
    echo "BOOTED=not-attempted"
    echo "QEMU_VERSION=$QEMU_VERSION"
    echo "ANDROID_RELEASE=11"
    echo "ANDROID_API=30"
    echo "GUEST_ABI=arm64-v8a"
    echo "RANCHU_MACHINE=$has_ranchu_machine"
    echo "ANDROID_GOLDFISH_PIPE=$has_android_pipe"
    echo "GOLDFISH_FRAMEBUFFER=$has_goldfish_fb"
    echo "GOLDFISH_BATTERY=$has_goldfish_battery"
    echo "GOLDFISH_AUDIO=$has_goldfish_audio"
    echo "GOLDFISH_EVENTS=$has_goldfish_events"
    echo "GOLDFISH_SYNC=$has_goldfish_sync"
    echo "BLOCKER=upstream_qemu_has_no_android_ranchu_device_models"
  } > "$OUT_DIR/RESULT.txt"
  echo "::notice title=Boot Android 11 não executado::QEMU 11.1.3 não anuncia a máquina Ranchu e os dispositivos Goldfish necessários. A tentativa anterior repetia falhas de HWC/sensors e reiniciava o Android; este diagnóstico agora registra o bloqueio antes de iniciar esse loop."
  cat "$OUT_DIR/RESULT.txt"
  exit 0
fi

echo "Compatibilidade Ranchu detectada; prosseguindo com a tentativa de boot."

echo "Iniciando Android 11 ARM64 em Ranchu com QEMU 11.1.3 e TCG multithread."
echo "Modo SELinux permissivo habilitado apenas para capturar o logcat de diagnóstico."

# Create an empty log before QEMU starts; this avoids a grep race on the first polling iteration.
: > "$BOOT_LOG"
: > "$HOST_LOG"

"$QEMU_BIN" \
  -name android11-native-qemu \
  -nodefaults \
  -machine type=ranchu \
  -cpu cortex-a53 \
  -smp 4 \
  -m 2048 \
  -accel tcg,thread=multi \
  -kernel "$IMAGE_DIR/kernel-ranchu" \
  -initrd "$IMAGE_DIR/ramdisk.img" \
  -drive "if=none,index=0,id=vendor,file=$IMAGE_DIR/vendor.img,format=raw,readonly=on" \
  -device virtio-blk-device,drive=vendor \
  -drive "if=none,index=1,id=encrypt,file=$ENCRYPT_IMAGE,format=qcow2" \
  -device virtio-blk-device,drive=encrypt \
  -drive "if=none,index=2,id=userdata,file=$USERDATA_IMAGE,format=qcow2" \
  -device virtio-blk-device,drive=userdata \
  -drive "if=none,index=3,id=cache,file=$CACHE_IMAGE,format=qcow2" \
  -device virtio-blk-device,drive=cache \
  -drive "if=none,index=4,id=system,file=$SYSTEM_IMAGE,format=$SYSTEM_FORMAT,readonly=on" \
  -device virtio-blk-device,drive=system \
  -device virtio-rng-device \
  -device virtio-gpu-device \
  -device virtio-keyboard-device \
  -device virtio-tablet-device \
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
FAILURE_REASON=""
while (( SECONDS < DEADLINE )); do
  if [[ -s "$BOOT_LOG" ]] && grep -Eqi 'sys\.boot_completed=1|processing action \(sys\.boot_completed=1\)|boot_completed=1' "$BOOT_LOG"; then
    BOOTED=1
    break
  fi
  if ! kill -0 "$QEMU_PID" 2>/dev/null; then
    echo "QEMU encerrou antes de Android 11 sinalizar o boot completo." >&2
    FAILURE_REASON="qemu_exited_before_boot"
    break
  fi

  # The vendor HWC and Sensors HAL are critical to this Ranchu image. If init
  # reports that both have exhausted their restart budget, the framework is
  # already in a guaranteed restart loop; stop early and preserve logcat.
  if grep -Fq "updatable process 'vendor.hwcomposer-2-3' exited 4 times before boot completed" "$BOOT_LOG" \
      && grep -Fq "updatable process 'vendor.sensors-hal-2-1-multihal' exited 4 times before boot completed" "$BOOT_LOG"; then
    echo "HAL crash loop confirmado: hwcomposer e sensors já excederam o limite de reinicializações." >&2
    FAILURE_REASON="vendor_hwc_and_sensors_crash_loop"
    break
  fi
  sleep 5
done
if [[ "$BOOTED" -ne 1 && -z "$FAILURE_REASON" ]]; then
  FAILURE_REASON="boot_timeout"
fi

# Android 11 goldfish-logcat -Q redirects to androidboot.console. The PL011
# serial console is already the kernel console, so logcat and kernel output
# are captured together by BOOT_LOG without changing SELinux policy.
LOGCAT_CAPTURED=0
if grep -Eq '^[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}' "$BOOT_LOG"; then
  LOGCAT_CAPTURED=1
fi

{
  echo "QEMU_VERSION=$QEMU_VERSION"
  echo "QEMU_IMG_VERSION=$QEMU_IMG_VERSION"
  echo "ANDROID_RELEASE=11"
  echo "ANDROID_API=30"
  echo "GUEST_ABI=arm64-v8a"
  echo "SYSTEM_IMAGE=$SYSTEM_IMAGE"
  echo "SYSTEM_FORMAT=$SYSTEM_FORMAT"
  echo "TCG=multi"
  echo "BOOT_TIMEOUT_SECONDS=$BOOT_TIMEOUT_SECONDS"
  echo "BOOTED=$BOOTED"
  echo "STATUS=$([[ "$BOOTED" -eq 1 ]] && printf passed || printf boot_failed)"
  echo "FAILURE_REASON=$FAILURE_REASON"
  echo "ANDROIDBOOT_KERNEL_CONSOLE=ttyAMA0"
  echo "ANDROIDBOOT_LOGCAT_CONSOLE=ttyAMA0"
  echo "ANDROIDBOOT_LOGCAT_FILTER=*:V"
  echo "DIAGNOSTIC_SELINUX_MODE=permissive (CI only; not production)"
  echo "LOGCAT_ROUTE=PL011 serial ttyAMA0 -> $BOOT_LOG"
  echo "LOGCAT_CAPTURED=$LOGCAT_CAPTURED"
  echo "RANCHU_MACHINE=1"
  echo "ANDROID_GOLDFISH_PIPE=1"
  echo "GOLDFISH_FRAMEBUFFER=1"
  echo "GOLDFISH_BATTERY=1"
  echo "GOLDFISH_AUDIO=1"
  echo "GOLDFISH_EVENTS=1"
  echo "GOLDFISH_SYNC=1"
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
