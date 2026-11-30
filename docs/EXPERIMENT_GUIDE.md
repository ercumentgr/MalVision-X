# Deney rehberi

Etiketli manifesti yükle. Deney Sonuçları ekranından seed ile çalıştır. Histogram, kenar, doku, frekans, entropi, PE ve birleşik özellikler ayrı koşullardır. Ayrıca her bir özellik grubu çıkarılarak ablation tablosu üretilir ve 64, 128, 256 raster genişlikleri görüntü özellikleri üzerinde karşılaştırılır.

Seçilen algoritma için test accuracy, macro precision, macro recall, macro F1 ve confusion matrix kaydedilir. İki sınıfta FPR, FNR, ROC-AUC ve average precision hesaplanır. Algoritmaların fit süresi ve tracemalloc Python bellek zirvesi raporlanır. Bu ölçüm yerel C kütüphanelerinin toplam RSS'ini kapsamaz. Dosya analiz süresi ayrıca her kayıttadır. CSV özet satırları içerir, JSON ayrıntılı metrikleri taşır.

Bilinmeyen aile deneyinde bir aile dışarıda tutularak olasılık eşiğinde çekimser kalma oranı ölçülür. En az üç aile gerekir. Varyant deneyinde aynı sınıf ve aile içindeki grup etiketleri çift doğrusu olarak kullanılır. İlk 300 örnek üzerinden pHash sıralaması değerlendirilir. Etiketlerdeki benzerlik gruplarının anlamı sonucun geçerliliğini belirler.
