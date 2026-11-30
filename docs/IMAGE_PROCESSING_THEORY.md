# Sayısal görüntü işleme teorisi

## Byteplot ve dağılımlar

Gri byteplot için offset `o = yW + x`. RGB için piksel üçlüsünün offsetleri `3o, 3o+1, 3o+2`. Son satırda dosya uzunluğunu geçen konumlar görsel padding'dir. Histogram, hash, entropi ve bit hesabı doğrudan gerçek baytları kullanır. 128×128 model girdisi tam satırları yeniden örnekler, tek satırdan küçük dizilerde gerçek baytların tamamını kullanır. Böylece model çıktısı piksel-offset incelemesinde kullanılmaz.

Bit düzlemi `k` için `(byte >> k) & 1` hesaplanır. Geçiş matrisi `T[a,b] = Σ 1(xᵢ=a ve xᵢ₊₁=b)` raster dizisindeki komşuluğu gösterir. Isı haritası `log(1+T)` üzerinden çizilir.

Normalize histogram `pᵢ = nᵢ/N`. Shannon entropisi `H = −Σ pᵢ log₂ pᵢ`, sıfır olasılıklar toplam dışındadır. 256 eşit olasılıklı simge 8 bit entropi verir. Yerel pencereler yarım pencere adımıyla ilerler. Isı haritası her pencere ölçümünü bir sonraki pencerenin başlangıcına kadar gösterir. Sıkıştırılmış meşru veride de yüksek değer görülebilir.

Global histogram eşitleme yaklaşık `255 × CDF(v)` eşlemesiyle kontrastı artırır. CLAHE yerel bloklarda histogram tepe değerlerini sınırlandırır ve blok geçişlerini enterpole eder. Histogram kesişimi `Σ min(pᵢ,qᵢ)`, merkezlenmiş korelasyon `cos(p−ortalama(p),q−ortalama(q))`, simetrik ki-kare `½Σ(p−q)²/(p+q)` ve Bhattacharyya uzaklığı `√(1−Σ√(pᵢqᵢ))` ile ölçülür.

## Türevler

Eğitim ekranı, OpenCV filter2D ile aynı işaret yönünü korumak için çekirdeği çevirmeden çapraz korelasyon kullanır. Matematiksel konvolüsyonda çekirdek iki eksende ters çevrilir. Komşuluk `P`, çekirdek `K` için `G=Σ PᵢⱼKᵢⱼ`. Sınırda en yakın piksel tekrarlanır. İki eksen için büyüklük `√(Gx²+Gy²)`, yoğunluk ise büyüklüğü 20'yi aşan piksellerin oranıdır.

| Operatör | X veya tek çekirdek |
|---|---|
| Roberts | `[[1,0],[0,-1]]` ve yatay yansıması |
| Prewitt | `[[-1,0,1],[-1,0,1],[-1,0,1]]` |
| Sobel | `[[-1,0,1],[-2,0,2],[-1,0,1]]` |
| Scharr | `[[-3,0,3],[-10,0,10],[-3,0,3]]` |
| Laplacian | `[[0,1,0],[1,-4,1],[0,1,0]]` |

Roberts dışındaki çift eksenli operatörlerde Y transpozla elde edilir. 5×5 Prewitt `[1,1,1,1,1] ⊗ [-1,-1,0,1,1]`, 5×5 Sobel `[1,4,6,4,1] ⊗ [-1,-2,0,2,1]` olarak oluşturulur. Örneğin `[[1,2,3],[1,2,3],[1,2,3]]` üzerinde 3×3 Sobel `Gx=8, Gy=0` verir. Canny, türev sonrası tepe bastırma ve histerezis uygular. Uygulamada eşikler 50 ve 150'dir. Kenar özellikleri sık geçişleri ve PE yerleşimindeki yapısal sınırları görünür kılar.

## Filtreleme ve segmentasyon

Ortalama filtre `Σ P / k²`, Gaussian `Σ P e^{−r²/(2σ²)} / Σ e^{−r²/(2σ²)}`, medyan `median(P)` ile hesaplanır. Bilateral ağırlık, uzaklığa bağlı Gaussian ile yoğunluk farkına bağlı Gaussian'ın çarpımıdır. Keskinleştirme `1.5I−0.5G`, yüksek geçiren `|I−G|`, düşük geçiren `G` olarak uygulanır. Yumuşatma ve fark alma, gürültülü dokuyu düzenli sınır yapısından ayırmaya yardım eder.

Global eşik `I>127`, adaptif eşik yerel Gaussian ortalaması eksi 2, Otsu ise sınıflar arası varyansı maksimize eden eşiği kullanır. Erosion yerel minimum, dilation yerel maksimum, opening erosion ardından dilation, closing bunun tersi, morfolojik gradient ise dilation−erosion'dır. 8 bağlantılı bileşenler maskeden konum, boyut ve alan çıkarır. Dosya blokları byte offsetiyle raporlanır.

## Doku ve frekans

GLCM, 16 gri seviye için sağ ve alt komşuluklara göre normalize simetrik `P(i,j)` hesaplar. Contrast `Σ(i−j)²P`, dissimilarity `Σ|i−j|P`, homogeneity `ΣP/(1+(i−j)²)`, ASM `ΣP²`, energy `√ASM` ve correlation `Σ(i−μᵢ)(j−μⱼ)P/(σᵢσⱼ)`. LBP komşuları merkezle karşılaştırarak sekiz bitli yerel desenleri sayar, HOG 8×8 hücrelerde yön ağırlıklarını toplar. Gabor dört açıdaki bant tepkilerinin standart sapmasını, yerel kontrast ise `√(E[I²]−E[I]²)` ortalamasını kullanır. Doku entropisi LBP dağılımına uygulanır.

2B FFT `F(u,v)=Σf(x,y)e^{-2πi(ux/W+vy/H)}` üzerinden güç `|F|²` ve log spektrum hesaplanır. Merkezde normalize yarıçap 0.1 altı düşük bant olarak ölçülür. DCT, kosinüs tabanındaki AC enerji oranını verir. Haar DWT komşu ortalama ve farklarla üç detay bandından enerji üretir. Tekrarlı dolgular veya düzenli byte yapıları frekans tepelerini artırabilir. Bölgesel yüksek frekans göstergesi yatay birinci fark enerjisinin varyansa oranıdır.

## Karşılaştırma

SSIM ortalama, varyans ve kovaryansı yerel pencerelerde birleştirir. aHash ortak ortalama eşiğini, dHash yan yana piksellerin sırasını, pHash DCT katsayılarının medyanını kullanır. Hash anlaşması eşleşen bit oranıdır. Mutlak fark haritası iki 128×128 model rasterını karşılaştırır. Yeniden boyutlandırılmış bir konum için gerçek dosya offseti çıkarılamaz.
