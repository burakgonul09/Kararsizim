# Kararsızım — Ajan Kuralları ve Proje Rehberi

## 1. Çalışma kuralları
- **Her fazdan önce `docs/kararsizim.md` dosyasını oku.**
- Kapsam ve teknik kararlar için `docs/kararsizim.md` dosyasını esas al.
- Yalnızca istenen fazı yap; sonraki fazlara geçme, kapsam dışı özellik ekleme.
- Kod yazmadan önce planını göster ve onay bekle.
- Basit çözümü seç; `docs/kararsizim.md`'de olmayan bir paket gerekiyorsa önce sor.
- Kod içi isimler İngilizce, arayüz metinleri ve açıklamalar Türkçe.
- `.env` dosyasını ve gizli bilgileri git'e ekleme; sohbete yapıştırılmasını isteme.
- Yıkıcı komutlardan (veritabanı sıfırlama, dosya silme, force push) önce sor.
- Her fazda testleri yaz ve `python manage.py test` çalıştır.
- Faz sonunda ne yaptığını ve nasıl test edileceğini kısaca anlat.

## 2. Teknoloji yığını ve güncel sürümler
- **Python:** `3.14.6` (`.python-version`: `3.14`)
- **Framework:** `Django 6.1.4` (`requirements.txt`: `Django>=6.1.4,<6.2`)
- **Paketler:** `psycopg[binary]>=3.3.11,<4`, `dj-database-url>=3.2.0,<4`, `python-dotenv>=1.2.5,<2`
- **Veritabanı:** Yerelde SQLite (`db.sqlite3`); canlıda Supabase (yalnızca PostgreSQL — Supabase Auth / `supabase-py` kullanılmaz).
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
├── config/               # settings.py, urls.py, wsgi.py, asgi.py
├── accounts/             # Özel User modeli, kayıt/giriş/çıkış, admin, testler
├── polls/                # Poll, Option, Vote modelleri, oluşturma/liste/detay/oy/silme, admin, testler
├── templates/            # base.html, accounts/, polls/
└── static/
    ├── css/style.css
    ├── img/logo.svg      # Logo ve favicon
    └── js/               # poll_form.js, poll_detail.js, vote.js
```

## 4. Sık kullanılan komutlar (Windows / PowerShell)
Sanal ortamı aktive etmeden doğrudan `.venv` Python'ı ile çalıştır:
```powershell
.\.venv\Scripts\python.exe manage.py runserver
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
- **Ortam ayarları:** `DEBUG` varsayılan `False`; `SECRET_KEY` zorunlu; `DATABASE_URL` boşsa yalnızca `DEBUG=True` iken SQLite kullanılır (`DEBUG=False` iken hata verir).
- **Supabase/Vercel notu:** PostgreSQL bağlantısında `CONN_MAX_AGE=0`, `DISABLE_SERVER_SIDE_CURSORS=True` ve `OPTIONS["prepare_threshold"] = None` ayarlıdır. Canlıda Supabase Data API kapalı olmalıdır.
- **Ürün kararları:**
  - Liste sayfasında (`/`) seçenek yüzdeleri ve tekil oy sayıları gizli tutulur; yalnızca toplam oy sayısı gösterilir.
  - Anket oluşturma sonrası `/anket/<id>/` detay sayfasına yönlendirilir.
  - Silme onayı JS kapalıyken de çalışan HTML onay adımı + `POST` ile yapılır.

## 6. Faz durumu
- [x] **Faz 1 — İskelet ve üyelik:** Tamamlandı (`accounts` ilk migration uygulandı, `check` temiz, 9/9 test geçti).
- [x] **Faz 2 — Anketler:** Tamamlandı (`polls` migration uygulandı, `check` temiz, toplam 21/21 test geçti).
- [x] **Faz 3 — Oylama:** Tamamlandı (`Vote` modeli Supabase'e kuruldu, `check` temiz, toplam 34/34 test geçti).
- [x] **Faz 4 — Arayüz:** Tamamlandı (`logo.svg`, Google Fonts, 5 renkli dolan oy çubuğu, `prefers-reduced-motion`, 360px mobil uyum, erişilebilirlik: "İçeriğe geç" bağlantısı, alan-hata bağlantısı, oy sonrası odak yönetimi, ≥3:1 form kenarlığı; 43/43 test geçti).
- [ ] **Faz 5 — Supabase ve Vercel:** Sıradaki adım (Vercel yayını, `DEBUG=False`, `check --deploy`).
