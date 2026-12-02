#!/usr/bin/env python3
"""Apply the first Ranchu board/device integration layer to upstream QEMU 11.1.3.

This adds an ARM 'ranchu' machine derived from QEMU's virt machine and registers
the Android Goldfish MMIO device names expected by Android 11 emulator images.
The current Goldfish devices are compatibility stubs: the host-side qemu_pipe,
gfxstream, audio and sensor service implementations are a separate integration
phase and are deliberately not represented as complete here.
"""
from __future__ import annotations

import sys
from pathlib import Path


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(
            f"Ranchu patch: expected one {label} marker, found {count}."
        )
    return text.replace(old, new, 1)


def write_new(path: Path, data: str) -> None:
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if existing != data:
            raise SystemExit(f"Ranchu patch: refusing to overwrite modified file: {path}")
        return
    path.write_text(data, encoding="utf-8")


HEADER = r'''/*
 * Android Ranchu machine compatibility layer for upstream QEMU.
 *
 * The machine reuses QEMU's ARM virt implementation and adds the device-tree
 * contract and MMIO endpoints required by Android Emulator ARM64 system images.
 * See the Android Emulator source tree's hw/arm/ranchu.c for the board layout.
 */
#ifndef HW_ARM_RANCHU_H
#define HW_ARM_RANCHU_H

#include "hw/arm/virt.h"

#define TYPE_RANCHU_MACHINE MACHINE_TYPE_NAME("ranchu")

bool ranchu_machine_enabled(const MachineState *machine);
void ranchu_fdt_setup(void *fdt);
void ranchu_create_devices(VirtMachineState *vms);

#endif
'''

GOLDFISH_SOURCE = r'''/*
 * First-stage Goldfish MMIO compatibility devices for Android Ranchu.
 *
 * These devices intentionally provide register discovery and safe defaults.
 * They do NOT yet implement goldfish_pipe host services, gfxstream, sensor
 * forwarding, audio streaming or framebuffer presentation. Those services
 * must be implemented before this machine can be considered boot-complete.
 *
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#include "qemu/osdep.h"
#include "qemu/module.h"
#include "hw/core/sysbus.h"
#include "hw/arm/ranchu.h"
#include "system/device_tree.h"

#define TYPE_RANCHU_GOLDFISH_STUB "ranchu-goldfish-stub"
OBJECT_DECLARE_SIMPLE_TYPE(RanchuGoldfishStubState, RANCHU_GOLDFISH_STUB)

struct RanchuGoldfishStubState {
    SysBusDevice parent_obj;
    MemoryRegion iomem;
    qemu_irq irq;
    uint32_t regs[0x2000 / sizeof(uint32_t)];
};

typedef struct RanchuGoldfishNode {
    const char *qdev_type;
    const char *node_name;
    const char *compatible;
    size_t compatible_size;
    hwaddr base;
    hwaddr size;
    unsigned int irq;
} RanchuGoldfishNode;

static const char goldfish_fb_compatible[] =
    "google,goldfish-fb\0generic,goldfish-fb";
static const char goldfish_battery_compatible[] =
    "google,goldfish-battery\0generic,goldfish-battery";
static const char goldfish_audio_compatible[] =
    "google,goldfish-audio\0generic,goldfish-audio";
static const char goldfish_events_compatible[] =
    "google,goldfish-events-keypad\0generic,goldfish-events-keypad";
static const char goldfish_pipe_compatible[] =
    "google,android-pipe\0generic,android-pipe";
static const char goldfish_sync_compatible[] =
    "google,goldfish-sync\0generic,goldfish-sync";

static const RanchuGoldfishNode goldfish_nodes[] = {
    {
        "goldfish_fb", "goldfish_fb", goldfish_fb_compatible,
        sizeof(goldfish_fb_compatible), 0x09010000, 0x100, 2
    },
    {
        "goldfish_battery", "goldfish_battery", goldfish_battery_compatible,
        sizeof(goldfish_battery_compatible), 0x09020000, 0x1000, 3
    },
    {
        "goldfish_audio", "goldfish_audio", goldfish_audio_compatible,
        sizeof(goldfish_audio_compatible), 0x09030000, 0x100, 4
    },
    {
        "goldfish-events", "goldfish-events", goldfish_events_compatible,
        sizeof(goldfish_events_compatible), 0x09040000, 0x1000, 5
    },
    {
        "goldfish_pipe", "goldfish_pipe", goldfish_pipe_compatible,
        sizeof(goldfish_pipe_compatible), 0x0a010000, 0x2000, 6
    },
    {
        "goldfish_sync", "goldfish_sync", goldfish_sync_compatible,
        sizeof(goldfish_sync_compatible), 0x0a020000, 0x2000, 7
    },
};

static uint64_t ranchu_goldfish_read(void *opaque, hwaddr offset,
                                     unsigned size)
{
    RanchuGoldfishStubState *s = opaque;
    (void)size;
    const char *name = object_get_typename(OBJECT(s));

    if (g_str_equal(name, "goldfish_fb")) {
        switch (offset) {
        case 0x00: return 1080; /* FB_GET_WIDTH */
        case 0x04: return 1920; /* FB_GET_HEIGHT */
        case 0x08: return 0;    /* FB_INT_STATUS */
        case 0x1c: return 68;   /* FB_GET_PHYS_WIDTH (mm) */
        case 0x20: return 121;  /* FB_GET_PHYS_HEIGHT (mm) */
        case 0x24: return 1;    /* HAL_PIXEL_FORMAT_RGBA_8888 */
        default: break;
        }
    } else if (g_str_equal(name, "goldfish_battery")) {
        switch (offset) {
        case 0x00: return 0;   /* no pending battery IRQ */
        case 0x08: return 1;   /* AC online */
        case 0x0c: return 2;   /* discharging */
        case 0x10: return 1;   /* healthy */
        case 0x14: return 1;   /* battery present */
        case 0x18: return 100; /* charge percentage */
        default: break;
        }
    } else if (g_str_equal(name, "goldfish_audio")) {
        if (offset == 0x18) {
            return 0; /* input capture is not implemented */
        }
        return 0;
    } else if (g_str_equal(name, "goldfish-events")) {
        if (offset == 0x04) {
            return 0; /* no queued input-event page */
        }
        return 0;
    } else if (g_str_equal(name, "goldfish_pipe")) {
        /* Pipe command execution and host service routing are not implemented. */
        return 0;
    } else if (g_str_equal(name, "goldfish_sync")) {
        /* Fence/timeline service is not implemented in this first stage. */
        return 0;
    }

    if ((offset / sizeof(uint32_t)) < ARRAY_SIZE(s->regs)) {
        return s->regs[offset / sizeof(uint32_t)];
    }
    return 0;
}

static void ranchu_goldfish_write(void *opaque, hwaddr offset,
                                  uint64_t value, unsigned size)
{
    RanchuGoldfishStubState *s = opaque;
    (void)size;

    if ((offset / sizeof(uint32_t)) < ARRAY_SIZE(s->regs)) {
        s->regs[offset / sizeof(uint32_t)] = value;
    }
}

static const MemoryRegionOps ranchu_goldfish_ops = {
    .read = ranchu_goldfish_read,
    .write = ranchu_goldfish_write,
    .endianness = DEVICE_NATIVE_ENDIAN,
    .valid = {
        .min_access_size = 4,
        .max_access_size = 4,
    },
    .impl = {
        .min_access_size = 4,
        .max_access_size = 4,
    },
};

static void ranchu_goldfish_realize(DeviceState *dev, Error **errp)
{
    RanchuGoldfishStubState *s = RANCHU_GOLDFISH_STUB(dev);
    const char *name = object_get_typename(OBJECT(dev));
    hwaddr size = 0x100;

    if (g_str_equal(name, "goldfish_battery")
        || g_str_equal(name, "goldfish-events")) {
        size = 0x1000;
    } else if (g_str_equal(name, "goldfish_pipe")
               || g_str_equal(name, "goldfish_sync")) {
        size = 0x2000;
    }

    memory_region_init_io(&s->iomem, OBJECT(dev), &ranchu_goldfish_ops, s,
                          name, size);
    sysbus_init_mmio(SYS_BUS_DEVICE(dev), &s->iomem);
    sysbus_init_irq(SYS_BUS_DEVICE(dev), &s->irq);
}

static void ranchu_goldfish_class_init(ObjectClass *klass, const void *data)
{
    DeviceClass *dc = DEVICE_CLASS(klass);

    dc->realize = ranchu_goldfish_realize;
    dc->desc = "Android Ranchu Goldfish MMIO compatibility stub";
    dc->user_creatable = true;
}

static const TypeInfo ranchu_goldfish_stub_info = {
    .name = TYPE_RANCHU_GOLDFISH_STUB,
    .parent = TYPE_SYS_BUS_DEVICE,
    .instance_size = sizeof(RanchuGoldfishStubState),
    .class_init = ranchu_goldfish_class_init,
};

#define GOLDFISH_ALIAS_INFO(type_name) \
    { .name = type_name, .parent = TYPE_RANCHU_GOLDFISH_STUB }

static const TypeInfo ranchu_goldfish_types[] = {
    GOLDFISH_ALIAS_INFO("goldfish_fb"),
    GOLDFISH_ALIAS_INFO("goldfish_battery"),
    GOLDFISH_ALIAS_INFO("goldfish_audio"),
    GOLDFISH_ALIAS_INFO("goldfish-events"),
    GOLDFISH_ALIAS_INFO("goldfish_pipe"),
    GOLDFISH_ALIAS_INFO("goldfish_sync"),
};

static void ranchu_goldfish_register_types(void)
{
    size_t i;

    type_register_static(&ranchu_goldfish_stub_info);
    for (i = 0; i < ARRAY_SIZE(ranchu_goldfish_types); i++) {
        type_register_static(&ranchu_goldfish_types[i]);
    }
}
type_init(ranchu_goldfish_register_types);

bool ranchu_machine_enabled(const MachineState *machine)
{
    return object_dynamic_cast((Object *)machine, TYPE_RANCHU_MACHINE) != NULL;
}

void ranchu_fdt_setup(void *fdt)
{
    size_t i;

    qemu_fdt_setprop_string(fdt, "/", "compatible", "ranchu");
    qemu_fdt_setprop_string(fdt, "/", "model", "Android Ranchu virtual board");

    qemu_fdt_add_subnode(fdt, "/firmware");
    qemu_fdt_add_subnode(fdt, "/firmware/android");
    qemu_fdt_setprop_string(fdt, "/firmware/android", "compatible",
                             "android,firmware");
    qemu_fdt_setprop_string(fdt, "/firmware/android", "hardware", "ranchu");

    for (i = 0; i < ARRAY_SIZE(goldfish_nodes); i++) {
        const RanchuGoldfishNode *node = &goldfish_nodes[i];
        g_autofree char *path = g_strdup_printf("/%s@%" PRIx64,
                                                node->node_name, node->base);

        qemu_fdt_add_subnode(fdt, path);
        qemu_fdt_setprop(fdt, path, "compatible", node->compatible,
                         node->compatible_size);
        qemu_fdt_setprop_sized_cells(fdt, path, "reg",
                                     2, node->base, 2, node->size);
        qemu_fdt_setprop_cells(fdt, path, "interrupts",
                               0, node->irq, 4); /* SPI, level-high */
        qemu_fdt_setprop_string(fdt, path, "status", "okay");
    }
}

void ranchu_create_devices(VirtMachineState *vms)
{
    size_t i;

    for (i = 0; i < ARRAY_SIZE(goldfish_nodes); i++) {
        const RanchuGoldfishNode *node = &goldfish_nodes[i];
        qemu_irq irq = vms->gic
            ? qdev_get_gpio_in(vms->gic, node->irq) : NULL;
        g_autofree char *path = g_strdup_printf("/%s@%" PRIx64,
                                                node->node_name, node->base);
        void *fdt = MACHINE(vms)->fdt;

        sysbus_create_simple(node->qdev_type, node->base, irq);
        qemu_fdt_add_subnode(fdt, path);
        qemu_fdt_setprop(fdt, path, "compatible", node->compatible,
                         node->compatible_size);
        qemu_fdt_setprop_sized_cells(fdt, path, "reg",
                                     2, node->base, 2, node->size);
        qemu_fdt_setprop_cells(fdt, path, "interrupts",
                               0, node->irq, 4); /* SPI, level-high */
    }
}
'''

def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: patch-qemu-ranchu.py <QEMU-11.1.3-source-dir>")

    root = Path(sys.argv[1]).resolve()
    version_file = root / "VERSION"
    if not version_file.is_file():
        version_file = root / "QEMU_VERSION"
    if not version_file.is_file() or "11.1.3" not in version_file.read_text(encoding="utf-8"):
        raise SystemExit(f"Ranchu integration only supports QEMU 11.1.3: {root}")

    virt_file = root / "hw/arm/virt.c"
    meson_file = root / "hw/arm/meson.build"
    header_file = root / "include/hw/arm/ranchu.h"
    device_file = root / "hw/arm/ranchu-goldfish.c"
    for required in (virt_file, meson_file):
        if not required.is_file():
            raise SystemExit(f"QEMU source is incomplete: missing {required}")

    write_new(header_file, HEADER)
    write_new(device_file, GOLDFISH_SOURCE)

    virt = virt_file.read_text(encoding="utf-8")
    if "ranchu_fdt_setup(fdt);" not in virt:
        virt = replace_once(
            virt,
            '#include "hw/arm/virt.h"\n',
            '#include "hw/arm/virt.h"\n#include "hw/arm/ranchu.h"\n',
            "virt machine header include",
        )
        virt = replace_once(
            virt,
            '    qemu_fdt_setprop_string(fdt, "/", "model", "linux,dummy-virt");\n',
            '    qemu_fdt_setprop_string(fdt, "/", "model", "linux,dummy-virt");\n'
            '    if (ranchu_machine_enabled(ms)) {\n'
            '        ranchu_fdt_setup(fdt);\n'
            '    }\n',
            "FDT root-node setup",
        )
        virt = replace_once(
            virt,
            "    create_gic(vms, sysmem);\n",
            "    create_gic(vms, sysmem);\n"
            "    if (ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        ranchu_create_devices(vms);\n"
            "    }\n",
            "Goldfish device realization point",
        )
        virt = replace_once(
            virt,
            "    virt_flash_fdt(vms, sysmem, secure_sysmem ?: sysmem);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        virt_flash_fdt(vms, sysmem, secure_sysmem ?: sysmem);\n"
            "    }\n",
            "Ranchu boot ROM / virt flash guard",
        )
        virt = replace_once(
            virt,
            "    create_msi_controller(vms);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        create_msi_controller(vms);\n"
            "    }\n",
            "Ranchu PCI MSI controller guard",
        )
        virt = replace_once(
            virt,
            "    fdt_add_pmu_nodes(vms);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        fdt_add_pmu_nodes(vms);\n"
            "    }\n",
            "Ranchu PMU interrupt map guard",
        )
        virt = replace_once(
            virt,
            "    if (!vms->secure) {\n"
            "        Chardev *serial1 = serial_hd(1);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms)) && !vms->secure) {\n"
            "        Chardev *serial1 = serial_hd(1);\n",
            "Ranchu UART1 / Goldfish events address guard",
        )
        virt = replace_once(
            virt,
            "    create_rtc(vms);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        create_rtc(vms);\n"
            "    }\n",
            "RTC mapping conflict guard",
        )
        virt = replace_once(
            virt,
            "    create_pcie(vms);\n"
            "    create_cxl_host_reg_region(vms);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        create_pcie(vms);\n"
            "        create_cxl_host_reg_region(vms);\n"
            "    }\n",
            "Ranchu PCI / CXL address and IRQ guard",
        )
        virt = replace_once(
            virt,
            "    if (aarch64 && firmware_loaded && virt_is_acpi_enabled(vms)) {\n"
            "        vms->acpi_dev = create_acpi_ged(vms);\n"
            "        vms->generic_error_notifier.notify = virt_generic_error_req;\n"
            "        notifier_list_add(&acpi_generic_error_notifiers,\n"
            "                          &vms->generic_error_notifier);\n"
            "    } else {\n"
            "        create_gpio_devices(vms, VIRT_GPIO, sysmem);\n"
            "    }\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        if (aarch64 && firmware_loaded && virt_is_acpi_enabled(vms)) {\n"
            "            vms->acpi_dev = create_acpi_ged(vms);\n"
            "            vms->generic_error_notifier.notify = virt_generic_error_req;\n"
            "            notifier_list_add(&acpi_generic_error_notifiers,\n"
            "                              &vms->generic_error_notifier);\n"
            "        } else {\n"
            "            create_gpio_devices(vms, VIRT_GPIO, sysmem);\n"
            "        }\n"
            "    }\n",
            "Ranchu GPIO / ACPI device guard",
        )
        virt = replace_once(
            virt,
            "    if (vms->secure && !vmc->no_secure_gpio) {\n"
            "        create_gpio_devices(vms, VIRT_SECURE_GPIO, secure_sysmem);\n"
            "    }\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))\n"
            "        && vms->secure && !vmc->no_secure_gpio) {\n"
            "        create_gpio_devices(vms, VIRT_SECURE_GPIO, secure_sysmem);\n"
            "    }\n",
            "Ranchu secure GPIO guard",
        )
        virt = replace_once(
            virt,
            "    vms->fw_cfg = create_fw_cfg(vms, &address_space_memory);\n"
            "    rom_set_fw(vms->fw_cfg);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        vms->fw_cfg = create_fw_cfg(vms, &address_space_memory);\n"
            "        rom_set_fw(vms->fw_cfg);\n"
            "    }\n",
            "Ranchu FW_CFG address guard",
        )
        virt = replace_once(
            virt,
            "    create_platform_bus(vms);\n",
            "    if (!ranchu_machine_enabled(MACHINE(vms))) {\n"
            "        create_platform_bus(vms);\n"
            "    }\n",
            "Ranchu platform bus address guard",
        )
        virt = replace_once(
            virt,
            "    if (machine->nvdimms_state->is_enabled) {\n",
            "    if (!ranchu_machine_enabled(machine)\n"
            "        && machine->nvdimms_state->is_enabled) {\n",
            "Ranchu NVDIMM FW_CFG guard",
        )
        virt = replace_once(
            virt,
            "    AddressSpace *as = arm_boot_address_space(cpu, info);\n\n"
            "    cxl_hook_up_pxb_registers(vms->bus, &vms->cxl_devices_state,\n",
            "    AddressSpace *as = arm_boot_address_space(cpu, info);\n\n"
            "    /* Ranchu has no generic virt PCI/ACPI/fw_cfg topology. */\n"
            "    if (ranchu_machine_enabled(ms)) {\n"
            "        if (arm_load_dtb(info->dtb_start, info, info->dtb_limit, as, ms, cpu) < 0) {\n"
            "            exit(1);\n"
            "        }\n"
            "        return;\n"
            "    }\n\n"
            "    cxl_hook_up_pxb_registers(vms->bus, &vms->cxl_devices_state,\n",
            "Ranchu final DTB callback",
        )
        type_marker = "static void machvirt_machine_init(void)\n"
        type_block = (
            "static void ranchu_machine_class_init(ObjectClass *oc, const void *data)\n"
            "{\n"
            "    MachineClass *mc = MACHINE_CLASS(oc);\n"
            "    arm_virt_compat_default_set(mc);\n"
            "    mc->desc = \"Android/ARM Ranchu with Goldfish compatibility devices\";\n"
            "    mc->max_cpus = 16;\n"
            "}\n"
            "\n"
            "static void ranchu_machine_instance_init(Object *obj)\n"
            "{\n"
            "    VirtMachineState *vms = VIRT_MACHINE(obj);\n"
            "    vms->gic_version = VIRT_GIC_VERSION_2;\n"
            "    vms->highmem = false;\n"
            "    vms->highmem_ecam = false;\n"
            "    vms->highmem_mmio = false;\n"
            "    vms->highmem_redists = false;\n"
            "}\n"
            "\n"
            "static const TypeInfo ranchu_machine_info = {\n"
            "    .name = TYPE_RANCHU_MACHINE,\n"
            "    .parent = TYPE_VIRT_MACHINE,\n"
            "    .class_init = ranchu_machine_class_init,\n"
            "    .instance_init = ranchu_machine_instance_init,\n"
            "    .interfaces = arm_aarch64_machine_interfaces,\n"
            "};\n"
            "\n"
        )
        virt = replace_once(virt, type_marker, type_block + type_marker,
                            "Ranchu machine class insertion")
        virt = replace_once(
            virt,
            "    type_register_static(&virt_machine_info);\n",
            "    type_register_static(&virt_machine_info);\n"
            "    type_register_static(&ranchu_machine_info);\n",
            "Ranchu machine type registration",
        )
        virt_file.write_text(virt, encoding="utf-8")

    meson = meson_file.read_text(encoding="utf-8")
    meson_line = "arm_common_ss.add(when: 'CONFIG_ARM_VIRT', if_true: files('virt.c'))\n"
    if "ranchu-goldfish.c" not in meson:
        meson = replace_once(
            meson,
            meson_line,
            meson_line + "arm_common_ss.add(when: 'CONFIG_ARM_VIRT', if_true: files('ranchu-goldfish.c'))\n",
            "ARM virt Meson source registration",
        )
        meson_file.write_text(meson, encoding="utf-8")

    # Verify every integration seam and leave a compact build-time marker.
    final_virt = virt_file.read_text(encoding="utf-8")
    final_meson = meson_file.read_text(encoding="utf-8")
    required = (
        "ranchu_fdt_setup(fdt);",
        "ranchu_create_devices(vms);",
        "TYPE_RANCHU_MACHINE",
        "ranchu_machine_info",
        "if (ranchu_machine_enabled(ms))",
        "arm_load_dtb(info->dtb_start, info, info->dtb_limit, as, ms, cpu)",
        "create_rtc(vms);",
        "create_pcie(vms);",
        "create_gpio_devices(vms, VIRT_GPIO, sysmem);",
        "create_fw_cfg(vms, &address_space_memory)",
        "create_platform_bus(vms);",
    )
    missing = [token for token in required if token not in final_virt]
    if missing or "ranchu-goldfish.c" not in final_meson:
        raise SystemExit(f"Ranchu integration validation failed; missing: {missing}")
    (root / "RANCHU-INTEGRATION.txt").write_text(
        "QEMU 11.1.3 Ranchu integration phase 1\n"
        "Machine: ranchu (derived from ARM virt)\n"
        "Goldfish endpoints: framebuffer, battery, audio, events, pipe, sync\n"
        "Important: Goldfish endpoints are MMIO compatibility stubs only.\n"
        "Host pipe services, gfxstream, working framebuffer presentation, sensors,\n"
        "and audio transport are not implemented by this phase.\n",
        encoding="utf-8",
    )
    print("Ranchu phase-1 patch applied: machine, FDT nodes and Goldfish MMIO stubs registered.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
