#!/usr/bin/env python3
"""Prepare the pinned QubeVM Android project for this Android 11 VM build."""
from pathlib import Path
import os
import re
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

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Esperava encontrar {label} exatamente uma vez; encontrei {count}.")
    return text.replace(old, new, 1)

if not all(path.is_file() for path in (gradle_file, lib_gradle_file, manifest_file, strings_file, activity_file, application_file, root_gradle_file)):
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
build_number = os.environ.get("GITHUB_RUN_NUMBER", "3")
if not build_number.isdigit() or int(build_number) < 3:
    raise SystemExit("GITHUB_RUN_NUMBER inválido para gerar uma versão atualizável.")
app_version_name = f"0.1.{build_number}"
manifest = replace_once(manifest, 'android:versionCode="70106"', f'android:versionCode="{build_number}"', "versionCode")
manifest = replace_once(manifest, 'android:versionName="7.1.6"', f'android:versionName="{app_version_name}"', "versionName")
manifest = replace_once(
    manifest,
    '<application android:label="@string/app_name">',
    '<application android:label="@string/app_name" android:extractNativeLibs="true">',
    "extração compatível das bibliotecas nativas",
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

print("QubeVM preparado: Android 11 VM ARM64, verificação de /dev/kvm e assinatura V1/V2/V3/V4.")
