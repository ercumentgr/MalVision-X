# Güvenlik

API varsayılan olarak yerel erişime göre yapılandırılır. İstek ve dosya boyutu sınırlıdır. Ham içerik uygulamada kalıcı dosya olarak saklanmaz ve kullanıcı adı hiçbir dosya yolu oluşturmaz. Multipart ayrıştırıcısı büyük yüklemeleri geçici dizine spool edebilir ve yükleme kapatılınca siler. Tasarlanan iş yükü, yalnızca güvenilen yerel operatördür. API oturum doğrulaması içermez.

Worker sınırları Linux CPU süresi, sanal adres alanı ve ebeveynin duvar saati zaman aşımı ile uygulanır. Seccomp filtreleri yeni ağ soketi ve süreç çalıştırma çağrılarını reddeder. Worker aynı uygulama kullanıcısı altında başlar. Container kök olmayan kullanıcı, salt okunur kök dosya sistemi, capability düşürme ve localhost port bağlama kullanır.

Gri byteplot dosyanın baytlarını geri kazanmaya elverişlidir. Analiz depolaması ve görüntü API'si bu nedenle özgün örnekle aynı hassasiyette değerlendirilmelidir. Yerel depoyu yetkisiz kişilere açma. Ayrıştırıcı güvenlik kusurları, dosya çalıştırmadan da ortaya çıkabilir. Joblib yalnızca uygulamanın kendi yerel modelini yükler. Dışarıdan model dosyası içe aktarılmaz.
