# Android 11 VM — AOSP ARM64

Este projeto está sendo preparado para executar um **Android 11 ARM64 convidado** dentro de um aplicativo Android nativo, sem substituir o Android do telefone.

## Arquitetura

- **Aplicativo hospedeiro:** APK nativo Android ARM64.
- **Motor:** QEMU 11.1.3 para Android, compilado como biblioteca nativa ARM64 a partir do projeto QubeVM.
- **Sistema convidado planejado:** produto de telefone AOSP Cuttlefish `aosp_cf_arm64_phone-userdebug`, baseado no manifesto Android 11 deste repositório.
- **Aceleração:** TCG por software como fallback; KVM só é usado quando o kernel do telefone oferece `/dev/kvm` com acesso real ao aplicativo.

O produto Cuttlefish ARM64 é o alvo que fornece um sistema Android com perfil de telefone e interface, ao contrário do produto `qemu_arm64` mínimo, destinado principalmente a ADB e aplicações de linha de comando. O alvo `aosp_cf_arm64_phone` existe no AOSP Android 11. <https://android.googlesource.com/device/google/cuttlefish/%2B/refs/tags/android-platform-11.0.0_r13/AndroidProducts.mk>

## Como compilar

### 1. APK nativo com o motor QEMU

Abra **Actions → Build Android 11 VM APK (QEMU engine) → Run workflow**.

O workflow compila o QEMU para `arm64-v8a`, prepara o aplicativo nativo e assina com estes GitHub Actions Secrets, já configurados no repositório:

- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

A keystore é decodificada apenas em armazenamento temporário do runner. Ela não é gravada no Git.

**Importante:** esse artefato é o aplicativo hospedeiro com o motor QEMU. Ele não contém a imagem do Android 11 convidado. Não confundir a geração do APK do motor com a inicialização de um Android 11 completo.

### 2. Imagem de telefone Android 11 ARM64

Abra **Actions → Build Android 11 ARM64 phone guest (Cuttlefish) → Run workflow**.

Esse workflow usa um runner **self-hosted** Linux x86_64, com pelo menos 64 GiB de RAM e aproximadamente 400 GiB livres. A compilação integral do AOSP é grande demais para o runner hospedado comum do GitHub.

O workflow reutiliza a árvore em `$HOME/aosp/android11`, sincroniza o manifesto deste repositório e compila:

```bash
source build/envsetup.sh
lunch aosp_cf_arm64_phone-userdebug
m -j"$(nproc)" dist
```

O artefato resultante inclui o pacote de imagens Cuttlefish ARM64 e, quando produzido pelo AOSP, o pacote de ferramentas de host correspondente.

### 3. Integração e teste de inicialização — etapa ainda pendente

O pacote Cuttlefish é uma imagem de Android 11 com interface de telefone, mas foi projetado para o ambiente Cuttlefish. O fato de a imagem compilar **não prova** que ela inicializará diretamente no perfil QEMU genérico do aplicativo.

A próxima integração precisa:
1. importar e validar a imagem convidada no armazenamento privado do aplicativo;
2. configurar o perfil QEMU ARM64 com kernel, ramdisk, partições e argumentos de inicialização compatíveis;
3. testar o boot real até a interface do Android 11;
4. ajustar entrada por toque/teclado, tela, áudio e rede.

Até que esses testes terminem, não considerar a imagem convidada ou o APK como versão de lançamento pronta.

## Limitações do aparelho hospedeiro

Um APK comum não pode habilitar o Android Virtualization Framework privilegiado do sistema hospedeiro. Também não pode assumir controle direto de todos os componentes físicos do telefone. O acesso a câmera, microfone, sensores, GPS, rede e arquivos precisa ser feito por permissões e pontes explícitas no aplicativo; a disponibilidade de cada recurso no Android convidado depende dessa integração.

Sem acesso a KVM, o QEMU usa TCG por software. Isso evita exigir root, mas pode deixar o Android convidado lento. A velocidade e a compatibilidade precisam ser medidas no telefone real.

## Código e licenças

O motor Android QEMU é incorporado como submódulo do projeto [QubeVM](https://github.com/rhn-1k/QubeVM), fixado em um commit específico. O projeto QubeVM é licenciado sob GPLv3; o QEMU e suas bibliotecas auxiliares mantêm suas licenças originais. Consulte os arquivos de licença antes de redistribuir binários.

## Manifesto

A base AOSP deste repositório usa a tag `android-11.0.0_r8`. Para sincronizar a árvore:

```bash
repo init -u https://github.com/768ull/aosp-android.git -b android-11.0.0
repo sync -j8 -f --force-sync --no-clone-bundle --no-tags
```
