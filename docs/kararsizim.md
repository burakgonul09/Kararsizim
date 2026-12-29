# Kararsızım — Proje Dokümanı

## 0. Bu dosya nasıl kullanılır?

1. Boş bir proje klasörü aç ve bu dosyayı `PROJE.md` adıyla içine koy.
2. Klasörü Antigravity ile aç.
3. Plan modunu kullan (Planning / `/plan`). Ajan kod yazmadan önce planını göstersin, sen onayla.
4. Fazları **sırayla ve teker teker** ver. Her fazın sonunda hazır bir prompt var.
5. Kabul kriterlerini kendin test et. Hepsi çalışıyorsa git commit al, sonra diğer faza geç.

---

## 1. Proje özeti

**Kararsızım**, kullanıcıların karar veremedikleri konularda diğer kullanıcılara danıştığı bir anket uygulamasıdır.

Örnek: "Bugün sinemaya mı gitsem, restorana mı?" Kullanıcı 2 ile 5 arasında seçenek ekler, herkes görür ve oylar.

- Hedef kitle: gençler
- Arayüz dili: Türkçe
- Öncelik: mobil ekran, sonra masaüstü
- İlk hedef: çalışan, yayında olan basit bir prototip

## 2. Kapsam

**Prototipte olacaklar**
- E-posta, kullanıcı adı ve parola ile üyelik, giriş, çıkış
- Üyelerin anket oluşturması ve kendi anketini silmesi
- Herkesin tüm anketleri görmesi ve oy kullanması (üyelik gerekmez)
- Oy sonrası sonuçların yüzde ve oy sayısı olarak gösterilmesi
- Django admin ile içerik yönetimi

**Prototipte olmayacaklar (ajan bunları eklemesin)**
- Takip sistemi, yorum, beğeni, bildirim, mesajlaşma
- Profil fotoğrafı, görsel yükleme, kategori, arama
- Sosyal giriş, e-posta doğrulama, parola sıfırlama
- React, Vue, Tailwind, npm veya herhangi bir build aracı
- Django REST Framework, Celery, Redis, Docker

## 3. Roller ve yetkiler

| İşlem | Misafir | Üye |
|---|---|---|
| Anketleri görme | Evet | Evet |
| Oy verme | Evet | Evet |
| Anket oluşturma | Hayır (giriş sayfasına yönlenir) | Evet |
| Anket silme | Hayır | Yalnızca kendi anketi |

## 4. Ürün kuralları

**Anket**
- Soru: zorunlu, 5–200 karakter
- Seçenek: en az 2, en fazla 5; her biri 1–80 karakter
- Boş seçenek kaydedilmez. Aynı seçenek iki kez yazılamaz (büyük/küçük harf fark etmez).
- Yayınlanan anket düzenlenemez, yalnızca silinebilir. Böylece oylar verildikten sonra seçenekler değiştirilemez.
- Anketlerde yalnızca kullanıcı adı görünür. **E-posta hiçbir sayfada, API yanıtında veya HTML kaynağında görünmez.**

**Oylama**
- Bir kişi bir ankette bir kez, tek seçeneğe oy verir. Oy değiştirilemez.
- Anket sahibi de oy verebilir.
- Sonuçlar oy verdikten sonra görünür (başkalarının oyundan etkilenmemek için). Anket sahibi sonuçları her zaman görür.
- Misafir tekrarı: ilk oyda tarayıcıya imzalı, rastgele bir `voter_token` çerezi yazılır (1 yıl, HttpOnly, SameSite=Lax, canlıda Secure).
- Üye tekrarı: hem kullanıcı hesabı hem çerez kontrol edilir.
- IP adresi saklanmaz.
- Bilinen sınır: çerezini silen misafir tekrar oy verebilir. Prototip için kabul edilebilir.

**Kullanıcı**
- Kullanıcı adı: 3–20 karakter, yalnızca `a-z`, `0-9`, `_`; küçük harfe çevrilerek saklanır; benzersiz
- E-posta: küçük harfe çevrilerek saklanır; benzersiz; giriş e-posta ile yapılır
- Parola: en az 8 karakter, Django'nun parola doğrulayıcıları açık

## 5. Sayfalar

| Adres | İçerik |
|---|---|
| `/` | Tüm anketler, en yeni üstte, sayfa başına 10 |
| `/anket/<id>/` | Anket detayı, oylama veya sonuçlar, bağlantıyı kopyala butonu |
| `/anket/yeni/` | Anket oluşturma (üye) |
| `/anket/<id>/oy/` | Oy verme (yalnızca POST) |
| `/anket/<id>/sil/` | Silme (yalnızca POST, sahibi, onaylı) |
| `/kayit/`, `/giris/`, `/cikis/` | Üyelik işlemleri (çıkış yalnızca POST) |
| `/anketlerim/` | Üyenin kendi anketleri |
| `/admin/` | Django admin |

## 6. Veri modeli

**User** (`accounts`, özel kullanıcı modeli)
- `email` (benzersiz, `USERNAME_FIELD`)
- `username` (benzersiz)
- `password`, `created_at`, `is_active`, `is_staff`

> Özel kullanıcı modeli **ilk migration'dan önce** oluşturulmalı. Sonradan değiştirmek çok zahmetlidir.

**Poll** (`polls`)
- `owner` → User (CASCADE)
- `question` (max 200)
- `created_at` (indeksli)

**Option**
- `poll` → Poll (CASCADE)
- `text` (max 80)
- `position` (1–5)

**Vote**
- `poll` → Poll (CASCADE)
- `option` → Option (CASCADE)
- `user` → User (boş olabilir, SET_NULL)
- `voter_token` (UUID)
- `created_at`
- Kısıtlar: `UNIQUE(poll, voter_token)` ve `user` doluyken `UNIQUE(poll, user)`
- Seçeneğin o ankete ait olduğu sunucuda kontrol edilir.

Oy sayıları ayrı bir sayaçta tutulmaz, sorguyla hesaplanır (`annotate(Count(...))`). Liste sayfasında N+1 sorgu olmamalı.

## 7. Teknik mimari

- Python 3.12 (`.python-version` dosyasında belirt)
- Django 5.2 LTS
- Veritabanı: Supabase (yalnızca PostgreSQL olarak). Üyelik için **Django auth** kullanılır, Supabase Auth ve supabase-py kullanılmaz.
- Ön yüz: Django template + düz CSS + düz JavaScript
- Paketler: `Django>=5.2,<5.3`, `psycopg[binary]`, `dj-database-url`, `python-dotenv`

```
kararsizim/
├── manage.py
├── requirements.txt
├── .python-version
├── .env.example
├── .gitignore
├── AGENTS.md
├── PROJE.md
├── config/          # settings, urls, wsgi
├── accounts/        # User modeli, kayıt, giriş
├── polls/           # Poll, Option, Vote
├── templates/       # base.html, accounts/, polls/
└── static/
    ├── css/style.css
    └── js/          # vote.js, poll_form.js
```

**Davranış**
- Oylama `fetch` ile yapılır, sayfa yenilenmeden sonuç görünür. JavaScript kapalıysa normal form gönderimi de çalışır.
- Anket formunda "Seçenek ekle" ve "Kaldır" butonları 2–5 sınırını uygular. Aynı sınır sunucuda da kontrol edilir.
- Aynı anda iki oy isteği gelirse `IntegrityError` yakalanır ve "Bu ankete zaten oy verdin" gösterilir.

## 8. Güvenlik

- `SECRET_KEY` ve veritabanı adresi yalnızca ortam değişkeninde; `.env` asla git'e girmez.
- `DEBUG` varsayılan olarak `False`.
- Tüm POST isteklerinde CSRF koruması (`fetch` istekleri dahil).
- Kullanıcı metinleri escape edilir: template'te `|safe`, JS'te `innerHTML` kullanılmaz.
- **Supabase Data API'yi kapat.** Uygulama veritabanına doğrudan bağlanıyor. API açık kalır ve tablolarda RLS olmazsa, kullanıcı tablosu dışarıdan okunabilir.

## 9. Tasarım

Açık arka plan, canlı renkler, renklerin açık tonlarıyla katmanlanmış temiz bir görünüm.

**Ana fikir:** 5 seçeneğin her birinin kendi rengi var. Oy verince seçenek butonu, o renkle yüzdesi kadar dolan bir çubuğa dönüşür. Uygulamanın akılda kalan öğesi budur; geri kalan her şey sade olsun.

| Kullanım | Renk | Açık ton |
|---|---|---|
| Arka plan | `#FAFAFF` | |
| Kart | `#FFFFFF` | |
| Metin | `#1E1B2E` | |
| Ana renk / 1. seçenek | `#7C3AED` | `#EDE9FE` |
| 2. seçenek | `#EC4899` | `#FCE7F3` |
| 3. seçenek | `#F97316` | `#FFEDD5` |
| 4. seçenek | `#14B8A6` | `#CCFBF1` |
| 5. seçenek | `#0EA5E9` | `#E0F2FE` |

- Yazı tipleri (Google Fonts): başlıklar **Bricolage Grotesque**, metin **Figtree**
- Renkler CSS değişkeni olarak `:root` içinde tanımlanır
- Dolu renk üzerine küçük beyaz yazı koyma; yazılar koyu renk, çubuk dolgusu açık ton
- Dokunma alanları en az 44px, görünür klavye odağı
- Animasyon yalnızca oy sonrası çubuk dolması; `prefers-reduced-motion` dikkate alınır
- Seçilen seçenek renkle birlikte ✓ işaretiyle de belli edilir
- Boş durum metni: "Henüz anket yok. İlk kararsızlığını paylaş."

## 10. Ortam değişkenleri ve yayın

| Değişken | Yerel (`.env`) | Vercel |
|---|---|---|
| `SECRET_KEY` | rastgele değer | farklı bir rastgele değer |
| `DEBUG` | `True` | `False` |
| `DATABASE_URL` | boş (SQLite); Faz 5'te Supabase **Session pooler** (5432) | Supabase **Transaction pooler** (6543) |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | `.vercel.app` |
| `CSRF_TRUSTED_ORIGINS` | boş | `https://*.vercel.app` |

**Ayarlarda dikkat edilecekler**
- `DATABASE_URL` boşsa SQLite kullan; `DEBUG=False` iken boşsa hata ver.
- Transaction pooler için: `CONN_MAX_AGE=0`, `DISABLE_SERVER_SIDE_CURSORS=True`, prepared statement kapalı.
- `STATIC_URL="/static/"`, `STATICFILES_DIRS=[BASE_DIR/"static"]`, `STATIC_ROOT=BASE_DIR/"staticfiles"`. Vercel `collectstatic` komutunu kendisi çalıştırır.
- Migration'ları Vercel'de değil, kendi bilgisayarından Session pooler adresiyle çalıştır.
- Supabase bölgesi ile Vercel fonksiyon bölgesi aynı yerde olsun (Türkiye için Frankfurt uygun).

## 11. Ajan kuralları (AGENTS.md içeriği)

```markdown
# Kararsızım — ajan kuralları
- Kapsam ve teknik kararlar için PROJE.md dosyasını esas al.
- Yalnızca istenen fazı yap; sonraki fazlara geçme, kapsam dışı özellik ekleme.
- Kod yazmadan önce planını göster ve onay bekle.
- Basit çözümü seç; PROJE.md'de olmayan bir paket gerekiyorsa önce sor.
- Kod içi isimler İngilizce, arayüz metinleri ve açıklamaların Türkçe.
- .env dosyasını ve gizli bilgileri git'e ekleme.
- Yıkıcı komutlardan (veritabanı sıfırlama, dosya silme) önce sor.
- Her fazda testleri yaz ve `python manage.py test` çalıştır.
- Faz sonunda ne yaptığını ve benim nasıl test edeceğimi kısaca anlat.
```

---

## 12. Fazlar

### Faz 1 — İskelet ve üyelik

**Kapsam:** Django projesi, sanal ortam, ayarlar, özel User modeli, kayıt/giriş/çıkış, temel `base.html`.

**Kabul kriterleri**
- [ ] E-posta, kullanıcı adı ve parola ile kayıt olunuyor
- [ ] E-posta ile giriş ve çıkış çalışıyor
- [ ] Aynı e-posta veya kullanıcı adı ikinci kez alınamıyor
- [ ] Üst menüde kullanıcı adı görünüyor, e-posta görünmüyor

**Prompt**
```
PROJE.md dosyasının tamamını oku. 11. bölümdeki içerikle AGENTS.md oluştur.
Sonra yalnızca Faz 1'i yap. Özel User modelini ilk migration'dan önce kur.
Şimdilik SQLite kullan, tasarımı sade tut. Önce planını göster.
```

### Faz 2 — Anketler

**Kapsam:** Poll ve Option modelleri, oluşturma formu, liste, detay, silme, "Anketlerim", admin kaydı.

**Kabul kriterleri**
- [ ] 2–5 seçenekli anket oluşturuluyor; 1 veya 6 seçenek sunucuda reddediliyor
- [ ] Misafir "Anket oluştur"a basınca girişe yönleniyor, girişten sonra forma dönüyor
- [ ] Liste en yeniden eskiye ve sayfalı
- [ ] Başkasının anketi silinemiyor

**Prompt**
```
PROJE.md'ye göre yalnızca Faz 2'yi yap. 4. bölümdeki anket kurallarını
hem formda hem sunucuda uygula ve testlerini yaz. Önce planını göster.
```

### Faz 3 — Oylama

**Kapsam:** Vote modeli, çerez mantığı, oy endpoint'i, sonuç gösterimi, `vote.js`.

**Kabul kriterleri**
- [ ] Misafir oy verebiliyor ve sayfa yenilenmeden sonucu görüyor
- [ ] Aynı tarayıcıdan ikinci oy reddediliyor
- [ ] Üye başka bir tarayıcıdan aynı ankete tekrar oy veremiyor
- [ ] Başka ankete ait seçenek ile oy verilemiyor
- [ ] Oy vermeden sonuç sayıları sayfa kaynağında da yer almıyor

**Prompt**
```
PROJE.md'ye göre yalnızca Faz 3'ü yap. 4. bölümdeki oylama kurallarına
birebir uy; tekrar oy senaryoları için test yaz. Önce planını göster.
```

### Faz 4 — Arayüz

**Kapsam:** 9. bölümdeki tasarımın tüm sayfalara uygulanması, mobil uyum, boş ve hata durumları.

**Kabul kriterleri**
- [ ] 360px genişlikte yatay kaydırma yok
- [ ] Oy sonrası renkli çubuklar doğru yüzdeyle doluyor
- [ ] Form hataları ilgili alanın yanında, anlaşılır Türkçe ile
- [ ] Faz 1–3 testleri hâlâ geçiyor

**Prompt**
```
PROJE.md'nin 9. bölümündeki tasarımı uygula. Yalnızca düz CSS ve JavaScript
kullan, iş mantığını değiştirme. Mobil ve masaüstü görünümü tarayıcıda
kontrol edip ekran görüntülerini göster. Önce planını göster.
```

### Faz 5 — Supabase ve Vercel

**Senin yapacakların**
1. Supabase projesi aç, Data API'yi kapat, "Connect" ekranından iki bağlantı adresini al.
2. Kodu GitHub'a yükle.
3. Vercel'de projeyi içe aktar ve ortam değişkenlerini gir.

**Kabul kriterleri**
- [ ] Migration'lar Supabase'de çalıştı, admin kullanıcısı oluşturuldu
- [ ] Canlı adreste CSS ve JS yükleniyor
- [ ] Kayıt, anket açma ve misafir oyu canlıda çalışıyor
- [ ] `DEBUG=False`

**Prompt**
```
PROJE.md'nin 8. ve 10. bölümlerine göre projeyi Supabase ve Vercel'e
hazırla. Güncel Vercel Django ve Supabase bağlantı dokümanlarını kontrol et.
`python manage.py check --deploy` uyarılarını incele. Benim panelde elle
yapmam gerekenleri adım adım yaz. Gizli bilgileri benden sohbete yazmamı
isteme; .env dosyasına ben gireceğim.
```

---

## 13. Sonraki sürümler (şimdi yapılmayacak)

Herkese açık duyurmadan önce öncelikli olanlar:
- Aydınlatma metni / gizlilik sayfası (e-posta topladığın için KVKK)
- Anket şikâyet etme butonu
- Spam'e karşı istek sınırlama
- Parola sıfırlama ve e-posta doğrulama

Daha sonra: popüler anketler, kategoriler, süreli anketler, paylaşım görseli, karanlık tema.
