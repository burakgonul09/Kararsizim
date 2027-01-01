# Kararsızım — Ajan Kuralları ve Proje Rehberi

## 1. Çalışma kuralları
- **Her fazdan önce `docs/kararsizim.md` dosyasını oku.**
- **Anlatım tarzı:** Teknik terimleri her zaman hiç bilmeyen birine anlatır gibi kısa, sade ve günlük Türkçeyle açıkla.
- Kapsam ve teknik kararlar için `docs/kararsizim.md` dosyasını esas al.
- Yalnızca istenen fazı yap; sonraki fazlara geçme, kapsam dışı özellik ekleme.
- Kod yazmadan önce planını göster ve onay bekle.
- Basit çözümü seç; `docs/kararsizim.md`'de olmayan bir paket gerekiyorsa önce sor.
- Kod içi isimler İngilizce, arayüz metinleri ve açıklamalar Türkçe.
- `.env` dosyasını ve gizli bilgileri git'e ekleme; sohbete yapıştırılmasını isteme.
- Yıkıcı komutlardan (veritabanı sıfırlama, dosya silme, force push) önce sor.
- Commit ve push işlemini kullanıcı onayından sonra adım adım yap.
- Her fazda testleri yaz ve `python manage.py test` çalıştır.
- Faz sonunda ne yaptığını ve nasıl test edileceğini kısaca anlat.

## 2. Teknoloji yığını ve güncel sürümler
- **Python:** `3.14.6` (`.python-version`: `3.14`)
- **Framework:** `Django 6.1.4` (`requirements.txt`: `Django>=6.1.4,<6.2`)
- **Paketler:** `psycopg[binary]>=3.3.11,<4`, `dj-database-url>=3.2.0,<4`, `python-dotenv>=1.2.5,<2`
- **Veritabanı:** Supabase (yalnızca PostgreSQL — Supabase Auth / `supabase-py` kullanılmaz). Otomatik testler (`manage.py test`) `DEBUG` ne olursa olsun bilgisayar belleğindeki SQLite'ta çalışır.
- **Ön yüz:** Django template + düz CSS + düz JavaScript (React, Vue, Tailwind, npm veya build aracı yok).
- **Kapsam dışı araçlar:** DRF, Celery, Redis, Docker.

*(Not: Dokümanda Python 3.12 / Django 5.2 LTS yazsa da kullanıcı kararıyla tüm bağımlılıklarda güncel sürümler tercih edildi.)*

## 3. Klasör yapısı
```text
Kararsizim/
├── manage.py
├── requirements.txt
├── .python-version
├── .env.example          # Gerçek .env git dışındadır
├── .gitignore
├── AGENTS.md
├── docs/kararsizim.md    # Tek kaynak proje dokümanı
├── config/               # settings.py, urls.py, wsgi.py, asgi.py, form_a11y.py
├── accounts/             # Özel User modeli, kayıt/giriş/çıkış, admin, testler
├── polls/                # Poll, Option, Vote modelleri, oluşturma/liste/detay/oy/silme, admin, testler
├── templates/            # base.html, 404.html, 500.html, accounts/, polls/
└── static/
    ├── css/style.css
    ├── img/logo.svg      # İki yöne ayrılan ok tasarımlı vektör logo ve favicon
    └── js/               # poll_form.js, poll_detail.js, vote.js
```

*(Not: `templates/home.html` Faz 1'den kalmadır, artık kullanılmıyor — silmeden önce kullanıcıya sor.)*

## 4. Sık kullanılan komutlar (Windows / PowerShell)
Sanal ortamı aktive etmeden doğrudan `.venv` Python'ı ile çalıştır:
```powershell
.\.venv\Scripts\python.exe manage.py runserver
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --insecure   # DEBUG=False iken yerelde CSS/logo görmek için
.\.venv\Scripts\python.exe manage.py test -v 2
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py check --deploy
```

## 5. Kritik mimari ve güvenlik kuralları
- **Özel `User` modeli (`accounts.User`):** `USERNAME_FIELD = "email"`. Hem `email` hem `username` (`3–20` karakter, `^[a-z0-9_]+$`) küçük harfe çevrilerek saklanır ve benzersizdir.
- **Gizlilik:** Kullanıcı e-postası hiçbir sayfada, HTML kaynağında veya API yanıtında görünmez (`User.__str__` `username` döner).
- **Form ve XSS güvenliği:** Template'lerde `|safe`, JS'te `innerHTML` kullanılmaz. Tüm POST isteklerinde (`fetch` dahil) CSRF koruması zorunludur.
- **HTTP yöntemleri:** Çıkış (`/cikis/`), oy verme ve silme işlemleri yalnızca `POST` kabul eder.
- **Ortam ayarları:** `DEBUG` varsayılan `False`; `SECRET_KEY` zorunlu; `DATABASE_URL` boşsa yalnızca `DEBUG=True` (veya `manage.py test`) iken SQLite kullanılır (`DEBUG=False` iken hata verir).
- **Supabase/Vercel notu:** PostgreSQL bağlantısında `CONN_MAX_AGE=0`, `DISABLE_SERVER_SIDE_CURSORS=True`, `ssl_require=True` ve `OPTIONS["prepare_threshold"] = None` ayarlıdır.
- **Test koruması:** `RUNNING_TESTS = len(sys.argv) > 1 and sys.argv[1] == "test"` kontrolü sayesinde `manage.py test` hiçbir zaman Supabase'e dokunmaz.
- **Ürün kararları:**
  - Liste sayfasında (`/`) seçenek yüzdeleri ve tekil oy sayıları gizli tutulur; yalnızca toplam oy sayısı gösterilir.
  - Anket oluşturma sonrası `/anket/<id>/` detay sayfasına yönlendirilir.
  - Silme onayı JS kapalıyken de çalışan HTML onay adımı (`<details>`) + `POST` ile yapılır.

## 6. Faz durumu
- [x] **Faz 1 — İskelet ve üyelik:** Tamamlandı (`3bdc960`). `accounts` ilk migration uygulandı, 9/9 test geçti.
- [x] **Faz 2 — Anketler:** Tamamlandı (`799512b`). `Poll`, `Option`, oluşturma/liste/detay/silme, admin; toplam 21/21 test geçti.
- [x] **Faz 3 — Oylama:** Tamamlandı (`cf360f6`). `Vote` modeli, imzalı `voter_token` çerezi, `vote.js`, sonuç gizliliği; toplam 34/34 test geçti.
- [x] **Faz 4 — Arayüz + erişilebilirlik + logo + hata sayfaları:** Tamamlandı (`4622efc`, `72974c6`, `a0ef411`). Google Fonts, 5 renkli dolan oy çubuğu, 360px mobil uyum, erişilebilirlik iyileştirmeleri ("İçeriğe geç", `aria-invalid` / `aria-describedby`, oy sonrası odak yönetimi, `aria-current="page"`, ≥3:1 form kenarlığı), yeni özgün `logo.svg` ve Türkçe `404.html` / `500.html` eklendi. **44/44 test geçiyor.**
- [x] **Faz 5 — Vercel ve Supabase yayını:** Tamamlandı (`90f28f6`). Canlı adres: **`https://kararsizim-alpha-nine.vercel.app/`** (Vercel `brkgonul` / `kararsizim`, Frankfurt `fra1`, Python `3.14`, Django `6.1.4`, `DEBUG=False`, Supabase Transaction pooler `6543`, Data API kapalı `503`). Tüm sayfalar ve statik dosyalar (CSS, logo, JS) `200`, özel Türkçe 404 aktif.

## 7. Güncel durum notları
- **Canlı site:** `https://kararsizim-alpha-nine.vercel.app/` *(yönetim paneli: `/admin/`)*
- **GitHub:** `https://github.com/burakgonul09/Kararsizim.git` (`master` → `origin/master`, son commit: `90f28f6`)
- **Vercel proje:** `brkgonul` / `kararsizim` (`prj_8jqbGM9TUIrtQB2CjT13G9cJno9O`), bölge: **`fra1` (Frankfurt)**, preset: **Django**.
  - Ortam değişkenleri Vercel panelinde ayarlı: `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL` (Supabase Transaction pooler `6543`), `ALLOWED_HOSTS=.vercel.app`, `CSRF_TRUSTED_ORIGINS=https://*.vercel.app`.
- **Supabase proje:** `brkgonul` / `kararsizim` (`rsuydjcfffwzwbezpcfz`), bölge: **Frankfurt (`eu-central-1`)**, **Data API kapalı (`503`)**, tüm migration'lar kurulu, `test_postgres` temiz.
- **Testler:** `44/44` geçiyor (`manage.py test` `DEBUG` ne olursa olsun bilgisayar belleğindeki SQLite'ta çalışır).
- **Kalan isteğe bağlı / elle adımlar:**
  1. Yönetim paneli (`/admin/`) için ilk yönetici hesabı: `.\.venv\Scripts\python.exe manage.py createsuperuser` *(yerelde `.env` `5432` ile Supabase'e bağlandığından doğrudan canlı DB'ye ekler)*.
  2. Canlıda kendi elinle son kontrol: kayıt, anket açma, gizli sekmeden misafir oyu.
  3. İsteğe bağlı: kullanılmayan `templates/home.html` temizliği, özel alan adı bağlama veya `docs/kararsizim.md` §13'teki KVKK aydınlatma metni / şikâyet / rate limit geliştirmeleri.
