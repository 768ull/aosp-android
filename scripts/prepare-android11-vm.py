#!/usr/bin/env python3
"""Prepare the pinned QubeVM Android project for this Android 11 VM build."""
from pathlib import Path
import os
import re
import shutil
import sys

root = Path(__file__).resolve().parents[1]
app = root / "runtime/qubevm/qube-android-app"
lib = root / "runtime/qubevm/qube-android-lib"
gradle_file = app / "build.gradle"
lib_gradle_file = lib / "build.gradle"
manifest_file = app / "src/main/AndroidManifest.xml"
strings_file = lib / "src/main/res/values/strings.xml"
activity_file = app / "src/main/java/com/qubevm/main/QubeEmuActivity.java"
application_file = lib / "src/main/java/com/max2idea/android/qube/main/QubeApplication.java"
root_gradle_file = root / "runtime/qubevm/build.gradle"
executor_file = lib / "src/main/java/com/max2idea/android/qube/jni/VMExecutor.java"
installer_source = root / "overlays/android11/Android11GuestInstaller.java"
profile_source = root / "overlays/android11/Android11GuestProfile.java"
installer_target = lib / "src/main/java/com/max2idea/android/qube/main/Android11GuestInstaller.java"
profile_target = lib / "src/main/java/com/max2idea/android/qube/machine/Android11GuestProfile.java"

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Esperava encontrar {label} exatamente uma vez; encontrei {count}.")
    return text.replace(old, new, 1)

if not all(path.is_file() for path in (gradle_file, lib_gradle_file, manifest_file, strings_file, activity_file, application_file, root_gradle_file, executor_file, installer_source, profile_source)):
    raise SystemExit("Submódulo QubeVM não foi inicializado corretamente.")

# Add Google's documented Maven Central mirror as a fallback for transient
# Central resolution failures in hosted CI runners. Keep Google's Android Maven
# repository and canonical Maven Central as additional sources.
root_gradle = root_gradle_file.read_text(encoding="utf-8")
maven_central_line = "        mavenCentral()"
if root_gradle.count(maven_central_line) != 2:
    raise SystemExit("Esperava duas declarações mavenCentral() no build.gradle raiz.")
root_gradle = root_gradle.replace(
    maven_central_line,
    '        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }\n'
    + maven_central_line,
)
root_gradle_file.write_text(root_gradle, encoding="utf-8")

gradle = gradle_file.read_text(encoding="utf-8")
gradle = replace_once(
    gradle,
    'applicationId = "com.qubevm.main"',
    'applicationId = "org.aosp.android11vm"',
    "applicationId do QubeVM",
)
signing_block = re.compile(r"(?ms)^    signingConfigs \{.*?^    \}\n(?=    buildTypes)")
replacement = """    signingConfigs {
        release {
            def releaseKeystore = System.getenv("ANDROID_KEYSTORE_FILE")
            def releaseStorePassword = System.getenv("ANDROID_KEYSTORE_PASSWORD")
            def releaseKeyAlias = System.getenv("ANDROID_KEY_ALIAS")
            def releaseKeyPassword = System.getenv("ANDROID_KEY_PASSWORD")
            if (!releaseKeystore || !releaseStorePassword || !releaseKeyAlias || !releaseKeyPassword) {
                throw new GradleException("Os quatro GitHub Actions Secrets de assinatura são obrigatórios.")
            }
            storeFile = file(releaseKeystore)
            storePassword = releaseStorePassword
            keyAlias = releaseKeyAlias
            keyPassword = releaseKeyPassword
            enableV1Signing = true
            enableV2Signing = true
            enableV3Signing = true
            enableV4Signing = true
        }
    }
"""
gradle, count = signing_block.subn(replacement, gradle, count=1)
if count != 1:
    raise SystemExit("Não foi possível substituir a configuração de assinatura do QubeVM.")
gradle = replace_once(gradle, "    compileSdk = 37", "    compileSdk = 36", "compileSdk")
gradle = replace_once(gradle, "    targetSdk = 37", "    targetSdk = 34", "targetSdk compatível com Android 14")
gradle = replace_once(
    gradle,
    "    ndkVersion = rootProject.ext.ndkVersion\n",
    "    ndkVersion = rootProject.ext.ndkVersion\n\n"
    "    // Use conventional extraction of .so files for vendor PackageInstaller compatibility.\n"
    "    packaging {\n"
    "        jniLibs {\n"
    "            useLegacyPackaging = true\n"
    "        }\n"
    "    }\n",
    "configuração de empacotamento nativo",
)
gradle_file.write_text(gradle, encoding="utf-8")

# The library module also uses compileSdk/targetSdk. Keep both modules aligned
# with the stable SDK packages installed by the workflow.
lib_gradle = lib_gradle_file.read_text(encoding="utf-8")
lib_gradle = replace_once(lib_gradle, "    compileSdk = 37", "    compileSdk = 36", "compileSdk da biblioteca")
lib_gradle = replace_once(lib_gradle, "        targetSdk = 37", "        targetSdk = 34", "targetSdk da biblioteca compatível com Android 14")
lib_gradle_file.write_text(lib_gradle, encoding="utf-8")

manifest = manifest_file.read_text(encoding="utf-8")
manifest = replace_once(
    manifest,
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android"',
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android" xmlns:tools="http://schemas.android.com/tools"',
    "namespace tools para substituir o ícone herdado",
)
build_number = os.environ.get("GITHUB_RUN_NUMBER", "3")
if not build_number.isdigit() or int(build_number) < 3:
    raise SystemExit("GITHUB_RUN_NUMBER inválido para gerar uma versão atualizável.")
app_version_name = f"0.1.{build_number}"
manifest = replace_once(manifest, 'android:versionCode="70106"', f'android:versionCode="{build_number}"', "versionCode")
manifest = replace_once(manifest, 'android:versionName="7.1.6"', f'android:versionName="{app_version_name}"', "versionName")
manifest = replace_once(
    manifest,
    '<application android:label="@string/app_name">',
    '<application android:label="@string/app_name" android:icon="@mipmap/ic_launcher" android:roundIcon="@mipmap/ic_launcher_round" tools:replace="android:icon">',
    "extração compatível das bibliotecas nativas",
)
if "android.permission.INTERNET" not in manifest:
    manifest = manifest.replace(
        '<application ',
        '<uses-permission android:name="android.permission.INTERNET" />\n\n    <application ',
        1,
    )
manifest_file.write_text(manifest, encoding="utf-8")

strings = strings_file.read_text(encoding="utf-8")
strings = re.sub(r'(<string name="app_name">).*?(</string>)', r'\1Android 11 VM\2', strings, count=1, flags=re.S)
strings = re.sub(r'(<string name="app_short_name">).*?(</string>)', r'\1Android 11\2', strings, count=1, flags=re.S)
strings = re.sub(
    r'(<string name="welcomeText">).*?(</string>)',
    r'\1Motor nativo de máquina virtual para iniciar um sistema Android 11 ARM64. A imagem do sistema convidado precisa ser instalada antes da primeira inicialização.\2',
    strings,
    count=1,
    flags=re.S,
)
strings_file.write_text(strings, encoding="utf-8")

# This build includes only the aarch64 QEMU backend. Force the matching guest architecture,
# otherwise the upstream app default would attempt to load the absent x86_64 library.
activity = activity_file.read_text(encoding="utf-8")
activity = replace_once(
    activity,
    "        Config.clientClass = this.getClass();\n        QubeApplication.applyArchQuirks();",
    "        Config.clientClass = this.getClass();\n"
    "        QubeApplication.arch = Config.Arch.aarch64;\n"
    "        QubeApplication.applyArchQuirks();",
    "arquitetura padrão do QubeVM",
)
activity_file.write_text(activity, encoding="utf-8")


# Copy the Android 11 first-run installer and machine profile into the pinned submodule.
installer_target.parent.mkdir(parents=True, exist_ok=True)
profile_target.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(installer_source, installer_target)
shutil.copyfile(profile_source, profile_target)

# Android SDK guest storage is attached through virtio-mmio block devices.
executor = executor_file.read_text(encoding="utf-8")
virtio_marker = '"virtio-blk-device".equals(hdInterface)'
if virtio_marker in executor:
    # Make this preparation idempotent while still checking the whole mapping exists.
    required_tokens = (
        '"virtio-blk-device-ro".equals(hdInterface)',
        'paramsList.add("virtio-blk-device,drive=" + driveId)',
        'imagePath.toLowerCase(java.util.Locale.US).endsWith(".qcow2")',
    )
    missing = [token for token in required_tokens if token not in executor]
    if missing:
        raise SystemExit(
            "A integração virtio-mmio já existe, mas está incompleta: " + ", ".join(missing)
        )
else:
    # Match the Java declaration independent of indentation and CRLF/LF line endings.
    # The previous exact-string replacement failed on whitespace-only upstream changes.
    cache_line = re.compile(
        r"(?m)^(?P<indent>[ \t]*)String[ \t]+cache[ \t]*=[ \t]*"
        r"QubeSettingsManager\.getDiskCache\(QubeApplication\.getInstance\(\)\);[ \t]*$"
    )
    matches = list(cache_line.finditer(executor))
    if len(matches) != 1:
        nearby = [
            line.strip()
            for line in executor.splitlines()
            if "getDiskCache" in line or "String cache" in line
        ]
        raise SystemExit(
            "Não foi possível aplicar o mapeamento virtio-mmio: esperava uma declaração "
            "de cache em VMExecutor.addHardDisk; encontrei "
            f"{len(matches)}. Linhas relacionadas: {nearby}"
        )
    indent = matches[0].group("indent")
    drive_patch = "\n".join([
        indent + "String cache = QubeSettingsManager.getDiskCache(QubeApplication.getInstance());",
        indent + 'if ("virtio-blk-device".equals(hdInterface) || "virtio-blk-device-ro".equals(hdInterface)) {',
        indent + '    String driveId = "hd" + index;',
        indent + '    String imageFormat = imagePath.toLowerCase(java.util.Locale.US).endsWith(".qcow2")',
        indent + '            ? "qcow2" : "raw";',
        indent + '    String driveParams = "if=none,index=" + index + ",id=" + driveId',
        indent + '            + ",media=disk,format=" + imageFormat + ",file=" + qemuOpt(imagePath);',
        indent + '    if ("virtio-blk-device-ro".equals(hdInterface)) {',
        indent + '        driveParams += ",readonly=on";',
        indent + "    }",
        indent + '    if (cache != null && !cache.equals("default")) {',
        indent + '        driveParams += ",cache=" + cache;',
        indent + "    }",
        indent + '    paramsList.add("-drive");',
        indent + "    paramsList.add(driveParams);",
        indent + '    paramsList.add("-device");',
        indent + '    paramsList.add("virtio-blk-device,drive=" + driveId);',
        indent + "    return;",
        indent + "}",
    ])
    executor, count = cache_line.subn(lambda _match: drive_patch, executor, count=1)
    if count != 1:
        raise SystemExit("Falha inesperada ao inserir suporte a discos virtio-mmio.")
    if virtio_marker not in executor:
        raise SystemExit("A validação posterior do suporte virtio-mmio falhou.")
executor_file.write_text(executor, encoding="utf-8")

# QubeVM upstream enabled KVM merely because the host ABI was ARM64. Check actual access
# to /dev/kvm so stock Android correctly falls back to TCG instead of failing at VM startup.
application = application_file.read_text(encoding="utf-8")
application = replace_once(
    application,
    "                Config.enableKVM = isHostArmv8();",
    "                File kvmDevice = new File(\"/dev/kvm\");\n"
    "                Config.enableKVM = isHostArmv8() && kvmDevice.exists()\n"
    "                        && kvmDevice.canRead() && kvmDevice.canWrite();",
    "detecção real de acesso ao KVM",
)
application_file.write_text(application, encoding="utf-8")

print("QubeVM preparado: instalador Android 11, perfil ARM64 virtio-mmio, TCG e assinatura V1/V2/V3/V4.")
