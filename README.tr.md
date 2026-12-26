# Limitdrasil

**AI kullanım limitlerin masaüstünde.**

<p align="center"><img src="docs/neoncity.png" width="300" alt="Limitdrasil, Neon City"></p>

AI kullanım limitlerinin ne kadarını harcadığını ve ne zaman yenileneceğini gösteren küçük bir masaüstü aracı.
Windows, Linux ve macOS'ta çalışır. macOS'ta menü çubuğunda yaşar: ağacına tıklayınca widget açılır ve kapanır,
ağaca sağ tıklayınca Çıkış'ın da olduğu menü açılır.

[English](README.md)

| World Tree | Hot Alloy | Thunder | Frost and Ember |
|---|---|---|---|
| ![World Tree](docs/worldtree.png) | ![Hot Alloy](docs/alloy.png) | ![Thunder](docs/thunder.png) | ![Frost and Ember](docs/frostember.png) |

| Desert Lab | Strip Mall Counsel | Neon City | Silver Hunt |
|---|---|---|---|
| ![Desert Lab](docs/desertlab.png) | ![Strip Mall Counsel](docs/counsel.png) | ![Neon City](docs/neoncity.png) | ![Silver Hunt](docs/silverhunt.png) |

| Palm Coast | Red and Yellow | Midnight | Paper |
|---|---|---|---|
| ![Palm Coast](docs/palmcoast.png) | ![Red and Yellow](docs/matchday.png) | ![Midnight](docs/midnight.png) | ![Paper](docs/paper.png) |

| Orbit | Terminal |  |  |
|---|---|---|---|
| ![Orbit](docs/orbit.png) | ![Terminal](docs/terminal.png) |  |  |

Ad, *limit* ile İskandinav mitolojisindeki dünya ağacı *Yggdrasil*'in birleşimi.

## Desteklenen araçlar

| Araç | Veri nereden geliyor |
|---|---|
| Claude | Bilgisayarındaki Claude Code: `claude -p "/usage"` |
| Codex | Bilgisayarındaki Codex: `codex app-server` |
| GitHub Copilot *(deneysel)* | [Copilot CLI](https://github.com/github/copilot-cli): `account.getQuota` |
| Antigravity, Gemini modelleri dahil *(deneysel)* | [Antigravity CLI](https://antigravity.google/docs/cli/commands/usage) 1.5.28+: `agy usage --json` |
| Grok Build, eski adıyla Cursor *(deneysel)* | Grok Build CLI 2.x: `grok usage --json` |
| JetBrains AI *(deneysel)* | [Air CLI](https://www.jetbrains.com/help/air/cli-commands.html) 3+: `air limit --json` |
| Amp, aylık planlar *(deneysel)* | [Amp CLI](https://ampcode.com/docs/cli): `amp usage` |
| Kiro *(deneysel)* | [Kiro CLI](https://kiro.dev/docs/reference/cli-commands/) 3.x: V2 motorunda `/usage` |
| Muse Code *(deneysel)* | [Muse Code](https://dev.meta.ai/docs/muse-code.md) 1.4.13+: `muse usage --json` |

Aracı kur ve giriş yap; widget onu kendisi bulur. Sağ tık > AI araçları menüsü desteklenen bütün araçları listeler; kurulu
olmayan birini seçince resmi sayfası açılır. Claude ve Codex için VS Code eklentisi yeterli.

**Deneysel** araçlar widget'ta bu etiketle görünür. Antigravity komutu bir denemede gerçek limitleri verdi. Diğerleri henüz
gerçek bir hesabın limitlerini göstermedi; deneyenlerin geri bildirimi işe yarar. Diğer araçlar gibi, kurulu oldukları anda
çalışmaya başlarlar. Kapatmak için sağ tık > AI araçları menüsünü kullan. Önce şunları bil:

- **Antigravity** her sorguda Antigravity ayarlarındaki MCP sunucularını başlatır veya onlara bağlanır; kullanıcılar Linux'ta yerel
  sunucuların açık kalabildiğini bildiriyor. Bunu [engellemenin yolu henüz yok](https://github.com/google-antigravity/antigravity-cli/issues/2169). Google komutu belgeliyor ama onu çağıran
  programlara resmi onay vermiyor.
- **Kiro** her sorguda küçük, boş bir oturum dosyası bırakır ve MCP sunucularını yükleyebilir. Kullanıcılar komutun kredi
  harcamadığını bildiriyor; biz ölçmedik.
- **Cursor:** eski Cursor CLI limit bilgisi veremez. Bu widget için hesap bağlama veya birleştirme; kalıcı olabilir.

Başka bir araç mı istiyorsun? [Tek küçük dosyayla ekleyebilirsin](CONTRIBUTING.md#add-an-ai-tool) (İngilizce).

## Kurulum

**Windows 10 / 11:** Releases bölümünden `.zip` dosyasını indir, çıkar ve `Limitdrasil.exe` dosyasını aç.
Program imzalı değil, bu yüzden Windows ilk açılışta uyarı gösterebilir.

**Linux (x86-64, X11 veya XWayland):** Releases bölümünden `.tar.gz` dosyasını indir, sonra:

```
tar xf Limitdrasil-*.tar.gz
./Limitdrasil
```

**macOS:** Releases bölümünden `.zip` dosyasını indir, çıkar ve `Limitdrasil.app` dosyasını aç. Dock simgesi olmadan menü
çubuğunda başlar: ağaca tıklayınca widget açılır ve kapanır, sağ tıklayınca ayarlar menüsü açılır. Uygulama notarize
edilmediği için macOS ilk açılışta uyarır; Sistem Ayarları → Gizlilik ve Güvenlik → Yine de Aç. Terminalde çıkarırsan
paketin imzası bozulmasın diye `ditto -x -k Limitdrasil-*.zip` kullan.

macOS 26'da denendi (arm64, Retina). Widget ekranın 2x ölçeğinde çizilir, yazıları keskin kalır.

Uygulama, derlendiği Mac'in mimarisi için hazırlanır. Finder'dan açıldığında AI araçlarını `/opt/homebrew/bin`,
`/usr/local/bin`, `~/.local/bin` ve yaygın Node kurulum klasörlerinde de arar. Çentikli bir MacBook'ta kalabalık menü
çubuğu, diğer uygulamalarda olduğu gibi yeni ağacı çentiğin altına düşürebilir; ⌘ tuşunu basılı tutup ağacı boş bir
yere sürükle.

**Kaynak koddan:** Tk içeren Python 3.10+ gerekir (Debian ve Ubuntu: `sudo apt install python3-tk python3-pil python3-pil.imagetk`;
macOS: python.org'dan Python ya da Homebrew'da `python-tk` formülü; diğerleri: `pip install Pillow`). Python paketlerini
kur (`pip install Pillow pyobjc-framework-Cocoa` macOS'ta, diğerlerinde `pip install Pillow`), sonra `start.bat` ya da
`sh start.sh` çalıştır. macOS'ta PyObjC yoksa widget yine sıradan bir pencere olarak açılır; `--no-menu-bar` doğrudan
bunu ister.

AI aracı olmadan denemek için `--demo` ekle.

## Kullanım

- **Taşı:** sürükle
- **Tema, boyut, dil, araçlar:** widget'a ya da macOS'ta menü çubuğundaki ağaca sağ tıkla (Çıkış yalnızca ağacın
  menüsündedir; panelde sağ tık uygulamayı kapatmaz)
- **Boyutlandır:** Ctrl + fare tekerleği
- **Aç / kapa (macOS):** menü çubuğundaki ağaca yeniden tıkla ya da panele çift tıkla
- **Simge durumuna küçült / gizle:** çift tıkla (Windows ve macOS menü çubuğu widget'ı)

macOS'ta panel menü çubuğundaki ağacın altında sabit durur, başka yere sürüklenemez.

Çubuğun rengi %75'te ve %90'da değişir.
Claude 5, Codex 2, diğerleri 10-30 dakikada bir sorgulanır. İlk Claude verisi yarım dakika sürebilir.

## Gizlilik

- Widget parola, token veya API anahtarı okumaz, saklamaz, göndermez.
- Kendisi ağ isteği yapmaz. Bilgisayarındaki resmi araçları çalıştırır, onlar kendi servisleriyle konuşur.
- Kullanım takibi yoktur. Ayarlar `%APPDATA%\limitdrasil`, `~/.config/limitdrasil` ya da macOS'ta
  `~/Library/Application Support/limitdrasil` klasöründe kalır.

Claude Code sürümün `/usage` komutunu bu kipte tanımıyorsa ilk sorguyu normal mesaj sayabilir.
Widget bunu fark eder ve yeniden başlatılana kadar bir daha sormaz.

## Lisans ve markalar

[MIT](LICENSE). Bu bağımsız bir projedir. Anthropic, OpenAI, GitHub, Google, xAI, JetBrains, Amp Frontier, Amazon Web Services, Meta veya başka bir şirketle bağlantısı yoktur, onlar tarafından desteklenmez.
Ürün adları sahiplerinin markasıdır ve yalnızca verinin hangi araca ait olduğunu belirtmek için geçer.
