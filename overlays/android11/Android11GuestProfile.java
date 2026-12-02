package com.max2idea.android.qube.machine;

import android.content.Context;

import com.max2idea.android.qube.main.Config;
import com.max2idea.android.qube.main.QubeApplication;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.io.BufferedReader;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Creates the fixed Android 11 ARM64 guest profile in QubeVM.
 * All disk images are stored in app-private files; user data is persisted there.
 */
public final class Android11GuestProfile {
    public static final String MACHINE_NAME = "Android 11";

    private Android11GuestProfile() { }

    public static Machine configure(Context context, File guestDirectory) throws Exception {
        requireFile(guestDirectory, "kernel-ranchu");
        requireFile(guestDirectory, "ramdisk.img");
        requireFile(guestDirectory, "vendor.img");
        requireFile(guestDirectory, "encryptionkey.qcow2");
        requireFile(guestDirectory, "userdata.qcow2");
        requireFile(guestDirectory, "cache.qcow2");
        requireFile(guestDirectory, "system.qcow2");
        requireFile(guestDirectory, "VerifiedBootParams.textproto");

        QubeApplication.arch = Config.Arch.aarch64;
        QubeApplication.applyArchQuirks();

        MachineController controller = MachineController.getInstance();
        if (controller.getStoredMachines().contains(MACHINE_NAME)) {
            controller.setStoredMachine(MACHINE_NAME);
        } else {
            if (!controller.createVM(MACHINE_NAME)) {
                controller.setStoredMachine(MACHINE_NAME);
            }
        }
        Machine machine = controller.getMachine();
        if (machine == null) {
            throw new IllegalStateException("Não foi possível criar o perfil da máquina Android 11.");
        }

        File machineDirectory = new File(QubeApplication.getMachineDir(), MACHINE_NAME);
        if (!machineDirectory.exists() && !machineDirectory.mkdirs()) {
            throw new IllegalStateException("Não foi possível criar a pasta da máquina Android 11.");
        }

        String vendor = path(guestDirectory, "vendor.img");
        String encryption = path(guestDirectory, "encryptionkey.qcow2");
        String userdata = path(guestDirectory, "userdata.qcow2");
        String cache = path(guestDirectory, "cache.qcow2");
        String system = path(guestDirectory, "system.qcow2");

        machine.resetBoardDefaultsForArchChange();
        machine.setArch(Config.Arch.aarch64);
        machine.setMachineType("virt");
        machine.setCpu("cortex-a53");
        machine.setCpuNum(4);
        machine.setMemory(2048);
        machine.setKernel(path(guestDirectory, "kernel-ranchu"));
        machine.setInitRd(path(guestDirectory, "ramdisk.img"));
        machine.setBiosType("Default");
        machine.setEnableKVM(0);
        machine.setEnableMTTCG(1);
        machine.setVga("virtio-gpu-gl-device");
        machine.setRenderer(0);
        machine.setMouse("usb-mouse");
        machine.setNetwork("User");
        machine.setNetworkCard("virtio-net-device");
        machine.setTcgBuffer(256);

        machine.setHdaImagePath(vendor);
        machine.setHdaInterface("virtio-blk-device-ro");
        machine.setHdbImagePath(encryption);
        machine.setHdbInterface("virtio-blk-device");
        machine.setHdcImagePath(userdata);
        machine.setHdcInterface("virtio-blk-device");
        machine.setHddImagePath(cache);
        machine.setHddInterface("virtio-blk-device");
        machine.setAppend(buildKernelAppend(guestDirectory));

        // The SDK guest layout uses a fifth read-only system disk after vendor,
        // encryption key, userdata and cache. The other four disks use QubeVM's
        // normal persisted slots; this fifth one is added as an extra QEMU arg.
        machine.setExtraParams(
                "-drive if=none,index=4,id=system,file=" + qemuPath(system)
                + ",format=qcow2,readonly=on "
                + "-device virtio-blk-device,drive=system "
                + "-device virtio-rng-device");
        return machine;
    }

    private static String buildKernelAppend(File guestDirectory) throws Exception {
        String metadata = readText(new File(guestDirectory, "VerifiedBootParams.textproto"));
        Matcher digest = Pattern.compile(
                "(?im)^\\s*(?:vbmeta_)?digest\\s*:\\s*[\"']?([0-9a-f]{64})").matcher(metadata);
        Matcher size = Pattern.compile(
                "(?im)^\\s*(?:vbmeta_)?size\\s*:\\s*[\"']?([0-9]+)").matcher(metadata);
        if (!digest.find() || !size.find()) {
            throw new IllegalStateException("Os parâmetros de Verified Boot da imagem Android 11 são inválidos.");
        }
        return "8250.nr_uarts=1 no_timer_check keep_bootcon earlyprintk=ttyAMA0 "
                + "console=ttyAMA0,115200 mac80211_hwsim.channels=2 loop.max_part=7 "
                + "printk.devkmsg=on android.bootanim=0 android.qemud=1 "
                + "androidboot.boot_devices=a003600.virtio_mmio "
                + "androidboot.hardware=ranchu androidboot.hardware.vulkan=ranchu "
                + "androidboot.serialno=AOSP11QEMU "
                + "androidboot.vbmeta.digest=" + digest.group(1) + " "
                + "androidboot.vbmeta.hash_alg=sha256 androidboot.vbmeta.size=" + size.group(1) + " "
                + "qemu=1 qemu.avd_name=android11-native-qemu qemu.encrypt=1 "
                + "qemu.camera_hq_edge_processing=0 qemu.camera_protocol_ver=1 "
                + "qemu.dalvik.vm.heapsize=512m qemu.gles=1 qemu.gltransport=pipe "
                + "qemu.gltransport.drawFlushInterval=800 qemu.opengles.version=196609 "
                + "qemu.settings.system.screen_off_timeout=2147483647 qemu.skin=1080x1920 "
                + "qemu.uirenderer=skiagl qemu.vsync=60 qemu.wifi=1";
    }

    private static void requireFile(File dir, String name) {
        File file = new File(dir, name);
        if (!file.isFile() || file.length() == 0) {
            throw new IllegalStateException("Arquivo necessário para iniciar o Android 11 ausente: " + name);
        }
    }

    private static String path(File dir, String name) {
        return new File(dir, name).getAbsolutePath();
    }

    private static String qemuPath(String path) {
        return path.replace(",", ",,");
    }

    private static String readText(File file) throws Exception {
        StringBuilder value = new StringBuilder();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                new FileInputStream(file), "UTF-8"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                value.append(line).append('\n');
            }
        }
        return value.toString();
    }
}
