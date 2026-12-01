#!/usr/bin/env python3
"""Prepare the pinned QubeVM Android project for this Android 11 VM build."""
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
app = root / "runtime/qubevm/qube-android-app"
gradle_file = app / "build.gradle"
manifest_file = app / "src/main/AndroidManifest.xml"
strings_file = root / "runtime/qubevm/qube-android-lib/src/main/res/values/strings.xml"

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Esperava encontrar {label} exatamente uma vez; encontrei {count}.")
    return text.replace(old, new, 1)

if not gradle_file.is_file() or not manifest_file.is_file() or not strings_file.is_file():
    raise SystemExit("Submódulo QubeVM não foi inicializado corretamente.")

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
gradle_file.write_text(gradle, encoding="utf-8")

manifest = manifest_file.read_text(encoding="utf-8")
manifest = replace_once(manifest, 'android:versionCode="70106"', 'android:versionCode="1"', "versionCode")
manifest = replace_once(manifest, 'android:versionName="7.1.6"', 'android:versionName="0.1.0"', "versionName")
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
print("QubeVM preparado: nome Android 11 VM, pacote org.aosp.android11vm e assinatura V1/V2/V3/V4.")
