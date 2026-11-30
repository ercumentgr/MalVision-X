# MalVision X

Windows PE dosyalarını statik olarak inceleyen, dosya baytlarını görüntüye dönüştüren ve klasik görüntü işleme yöntemlerini etkileşimli bir laboratuvarda gösteren yerel analiz uygulaması. EXE ve DLL girdileri hiçbir zaman çalıştırılmaz.

## Docker ile başlatma

```bash
docker compose up --build
```

Tarayıcıda http://localhost:8000 adresini aç. Swagger http://localhost:8000/docs adresindedir. İlk başlatmada imajların ve bağımlılıkların indirilmesi gerekir. Analiz sonuçları Compose volume'unda saklanır.

## Linux üzerinde manuel başlatma

Python 3.11 ve `libseccomp.so.2` gerekir. ZIP hazır frontend derlemesini içerir. Kaynakları değiştirirsen veya `frontend/dist` yoksa aşağıdaki ilk üç komutu Node.js 22+ ve npm ile çalıştır. Hazır derlemeyi kullanmak için kök dizinden doğrudan `cd backend` ile başla. Debian veya Ubuntu üzerinde kütüphane paketi `libseccomp2` adını taşır.

```bash
cd frontend
npm ci
npm run build
cd ../backend
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Windows ve macOS için Linux konteynerli Docker Compose yolunu kullan. Frontend geliştirme sırasında ayrı terminalde `cd frontend && npm run dev` komutuyla http://localhost:5173 adresini aç.

## İlk analiz

1. Genel Bakış'tan **Sentetik örnek** düğmesine tıkla veya 2 MiB'a kadar güvenilir bir EXE/DLL yükle.
2. Dosya Analizi'nde katmanı seç. Gerçek byteplot üzerinde piksele tıklayarak offset ve byte değerlerini gör. Kaydırma çubukları, Shift ile sürükleme ve orta düğme ile sürükleme pan sağlar.
3. Görüntü İşleme Laboratuvarı'nda Sobel veya Prewitt seçip 3×3 ve 5×5 sonuçlarını karşılaştır.
4. İkinci bir analiz oluşturup Varyant Karşılaştırma'da iki kaydı seç. Raporlar ekranından PDF veya JSON al.

Ayarlar ekranında 0 otomatik görüntü genişliğini seçer ve 32–1024 sabit aralık olarak desteklenir. Entropi penceresi 256–16384 bayttır. Analiz kimliğini seçerek önceki sonuçları açabilirsin.

## API

```bash
curl -F 'file=@ornek.exe' -F width=128 http://localhost:8000/api/v1/analyze
curl http://localhost:8000/api/v1/jobs/JOB_ID
curl http://localhost:8000/api/v1/analyses/ANALYSIS_ID
curl -o analiz.pdf "http://localhost:8000/api/v1/reports/ANALYSIS_ID?format=pdf"
```

İş uç noktası bittiğinde `result.analysis_id` döndürür. Sıradaki işler `DELETE /api/v1/jobs/{id}` ile iptal edilebilir. Çalışan analiz işleminin 35 saniyelik üst sınırı vardır.

## Yerel veri ve eğitim

Geçerli PE dosyalarını yerel olarak analiz et. Açık, doğrulanmış etiketlerle analiz kimliklerini ve yakın kopyalar için ortak grup kimliklerini Veri Seti Yönetimi'ne aktar. Model Eğitimi'nde bir seed ile eğitimi başlat. Demo kayıtları eğitime alınmaz. Hazır eğitilmiş bir model veya veri seti dağıtılmaz. Ayrıntılar [veri rehberinde](docs/DATASET_GUIDE.md) ve [deney rehberinde](docs/EXPERIMENT_GUIDE.md) bulunur.

## Testler

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
cd ../frontend
npm ci
npm run lint
npm test
npm run build
```

## Mimari ve sınırlamalar

FastAPI, ayrı Linux analiz worker'ı, SQLAlchemy/SQLite ve React arayüzü kullanılır. [Mimari](docs/ARCHITECTURE.md), [güvenlik](docs/SECURITY.md), [görüntü teorisi](docs/IMAGE_PROCESSING_THEORY.md), [sunum rehberi](docs/PRESENTATION_GUIDE.md) ve [teslim durumu](PROJECT_STATUS.md) ayrıntıları açıklar.
