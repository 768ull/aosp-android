# Android 11 VM — base AOSP

Este repositório mantém o manifesto PureAOSP baseado no Android 11 e acrescenta a infraestrutura para gerar um aplicativo Android nativo com um motor QEMU ARM64.

## Objetivo

Executar um sistema Android 11 convidado em uma máquina virtual isolada, sem substituir o Android 14 do telefone.

- **Hospedeiro do APK:** Android ARM64 (o aparelho continua com o seu Android atual).
- **Motor:** QEMU 11.1.3 compilado como bibliotecas nativas Android ARM64, baseado no projeto QubeVM.
- **Sistema convidado:** alvo AOSP `qemu_arm64-userdebug`, definido pelo projeto `device/generic/qemu`.
- **Aceleração:** TCG (emulação por software) como caminho compatível; suporte KVM é opcional e só funciona se o kernel do aparelho realmente expuser esse recurso ao aplicativo.

O alvo AOSP `qemu_arm64` é uma imagem mínima para QEMU upstream. Não é uma ROM de fabricante e não inclui automaticamente Google Play Services, aplicativos de fabricante ou certificação Play Protect.

## Compilações

### 1. APK nativo com o motor QEMU

Abra **Actions → Build Android 11 VM APK (QEMU engine) → Run workflow**.

O workflow compila o QEMU para `arm64-v8a`, monta o aplicativo Android nativo e assina o APK com os quatro GitHub Actions Secrets:

- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

A keystore é criada apenas no diretório temporário do runner. Ela não é gravada no Git.

O artefato dessa etapa contém o aplicativo e o motor de virtualização. **Ele ainda não é uma imagem Android 11 pronta para iniciar**: a imagem convidada é produzida pela etapa 2.

### 2. Imagem convidada Android 11

Abra **Actions → Build Android 11 QEMU guest image → Run workflow**.

Esse workflow exige um runner self-hosted Linux x86_64 com Ubuntu 18.04 ou posterior, pelo menos 64 GB de RAM e cerca de 400 GB livres. Esses requisitos vêm da documentação de compilação AOSP; um runner comum hospedado pelo GitHub não oferece o armazenamento necessário.

O workflow mantém a árvore AOSP em `$HOME/aosp/android11` para que o `repo sync` e compilações futuras possam reaproveitar os arquivos baixados. Ao final, publica um artefato com os arquivos de boot e imagens gerados em `out/target/product/generic_arm64`.

### 3. Integração final

O motor QEMU e a imagem convidada são artefatos separados para evitar colocar centenas de megabytes de imagem de sistema dentro de cada APK. A etapa seguinte será ligar a imagem gerada ao perfil de máquina virtual do aplicativo e automatizar sua instalação no armazenamento privado do app.

## Limitações importantes

Um aplicativo comum não consegue habilitar o Android Virtualization Framework privilegiado do sistema hospedeiro. Por isso, não presumimos que exista KVM no telefone. O modo TCG não exige root, mas pode ser lento ao emular o sistema convidado. A compatibilidade e o desempenho precisam ser medidos no aparelho real.

## Código de terceiros e licenças

O motor QEMU para Android é incorporado como submódulo do projeto [QubeVM](https://github.com/rhn-1k/QubeVM), fixado em um commit específico e licenciado sob GPLv3. O QEMU e as bibliotecas auxiliares mantêm suas licenças originais. Consulte os arquivos de licença no submódulo antes de redistribuir builds.

## Manifesto AOSP

O manifesto deste repositório usa a tag `android-11.0.0_r8`. Para sincronizar a árvore AOSP:

```bash
repo init -u https://github.com/768ull/aosp-android.git -b android-11.0.0
repo sync -j8 -f --force-sync --no-clone-bundle --no-tags
```
