# Mimari

```mermaid
flowchart LR
  UI[React ve Vite] --> API[FastAPI / API v1]
  API --> Jobs[Sınırlı bellek içi iş kuyruğu]
  Jobs --> Worker[Linux worker / seccomp ve rlimit]
  Worker --> Img[PE ve görüntü çıkarımı]
  Jobs --> ML[Yerel model / çıkarım]
  API --> DB[(SQLite / SQLAlchemy)]
  Jobs --> DB
  API --> Reports[PDF ve JSON]
```

Yükleme `main.py` içinde doğrulanır. Analiz alt süreci örneği stdin üzerinden alır ve JSON sonucunu stdout'a yazar. SQLite, görüntüleri ertelenmiş bir JSON sütununda sakladığı için geçmiş listeleri PNG verisini okumaz. Tam kimlik dosya SHA-256'sı, görüntü genişliği, entropi penceresi, model sürümü, demo modu ve analiz sürümüyle belirlenir. Yeniden analiz aynı kimliği transaction içinde günceller. Model sürümü değişirse yeni bir kayıt açılır.

`analysis.py` byteplot, özellikler ve karşılaştırmayı düzenler. `imaging.py` görüntü işlemlerini, `static_pe.py` PE çözümlemeyi, `learning.py` veri seti ve modeli, `report.py` raporlamayı yönetir. `GET /api/v1/reports/{id}` dış tüketiciler için `malvision.analysis.v1` şemasını taşır.
