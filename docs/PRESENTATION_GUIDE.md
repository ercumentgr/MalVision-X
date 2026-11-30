# Ders sunumu

1. Bir dakikada problemi ve PE çalıştırmadan statik inceleme yaklaşımını anlat.
2. Sentetik örneği yükle. Bir piksele tıklayıp `yW+x` ile offseti elle doğrula. RGB için üç kanal offsetini göster.
3. Sobel ve Prewitt'te 3×3 ve 5×5 kullan. Komşuluk, ağırlık, terim ve toplamları ekranda karşılaştır.
4. Entropi ve bölge ekranlarında düzen değişikliğinin hangi öznitelikten geldiğini yorumla.
5. İkinci güvenli örneği çıkarıp fark haritasını, PE bilgilerini ve raporu göster.
6. Model eğitimi için etiket, yakın kopya grupları, validation ve test ayrımını anlat. Etiketli veri yoksa Model Durumu'nu açıp eğitimsiz sonucu göster.

**Hoca neden byteplot kullanıldığını sorarsa** düzenli byte bölgelerinin doku ve frekans öznitelikleriyle karşılaştırılabildiğini açıkla. Byte dizisinin seçilen raster genişliğine duyarlı olduğunu belirt.

**Hoca yüksek entropiyi sorarsa** eşit frekanslı 256 byte değerinde 8 bit çıktığını, sıkıştırmanın da benzer dağılım oluşturabildiğini göster.

**Hoca aynı aileyi nasıl belirlediğini sorarsa** SSIM'in normalize edilmiş görüntü benzerliği ve sınıflandırıcının etiketli örneklerle eğitilmiş ayrı bir model olduğunu açıkla.
