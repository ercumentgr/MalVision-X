# Teslim durumu

## Tamamlanan

- Sınırlı dosya yükleme, statik PE ayrıştırma, seccomp ve işlem kaynak sınırları.
- Grayscale, RGB, bit-plane, geçiş matrisi, entropi, doku, frekans ve bölgesel sapma ölçümleri.
- Türkçe ve İngilizce navigasyon, piksel-offset inceleme, elle kernel gösterimi, geçmiş, karşılaştırma ve raporlar.
- SQLite kayıtları, SHA-256 ve yapılandırmaya dayalı önbellek, iş durumu ve sıradaki işleri iptal etme.
- Etiketli yerel PE manifesti, gruplu model eğitimi, çekimser sınıflandırma, Isolation Forest, açıklama ve deney koşulları.
- Git uyumlu kaynak, Docker/Compose yapılandırması, API, test ve ders dokümanları.

## Veri gerektiren doğrulamalar

- Akademik veri setlerinin belirli dağıtımlarının lisans doğrulaması ve görsel/byte dökümü formatlarından içe aktarma.
- Gerçek veriyle sınıflandırma, bilinmeyen aile ve varyant ölçümü. Paket eğitilmiş model veya başarı oranı içermez.

## Bilinen sınırlamalar

- Bölgesel ölçümler dosya içi medyan referansını, tek seçilebilir pencere genişliğini ve maske, offset tablosu ve görüntü üstü kutular kullanır. Benign referanslı bölge modeli eklenmedi.
- Dil seçimi temel arayüze uygulanır. Teknik alan adları, iş durumları, sunucu hataları ve PDF bölümleri bütünüyle yerelleştirilmedi.
- İmza dizini kontrol edilir. Authenticode doğrulaması yapılmaz.
- Model olasılıkları ayrıca kalibre edilmedi. Yakın kopya gruplarının doğruluğu manifesti hazırlayan kişiye bağlıdır.
- İş kuyruğu tek API sürecinde bellekte tutulur. Çalışan işler kullanıcı tarafından iptal edilemez. Model eğitiminde analiz worker'ındaki kaynak sınırları uygulanmaz.
- JSON entegrasyon çıktısı vardır. Hazır SIEM bağlantısı eklenmedi.

## Teslim doğrulamaları

- Python 3.12 yerel ortamında 10 Pytest testi geçti. TypeScript derlemesi, ESLint ve 4 Vitest testi geçti.
- Yerel Chromium testi sentetik PE yükleme, bölüm okuma, piksel-offset inceleme, Prewitt 5×5, yan yana karşılaştırma, PDF indirme ve dil değiştirme akışlarını geçti.
- İlk Python 3.11 Docker imajı oluşturuldu ve Compose yapılandırması doğrulandı. Son imaj derlemesi ve Compose başlatması çalışma alanında disk doluluğu nedeniyle tamamlanamadı. Son sürüm yerel Uvicorn üzerinde doğrulandı.
- Docker'da özel sertifika kullanan ağlar için Dockerfile, `docker build --secret id=build_ca,src=/path/to/ca-bundle.pem .` komutunu destekler.
