# Veri seti rehberi

Malimg yayımlanmış gri tonlamalı malware görselleriyle aile tanımayı incelemek için kullanılan bir kaynaktır. MaleVis'in yayımlanan görsel sürümleri renkli görseller ve farklı etiketler taşır. Microsoft Malware Classification Challenge'ın Kaggle dağıtımı hex byte dökümleri ve ASM metinleri içerir. Orijinal PE byte düzeninin eksiksiz olduğunu varsayma. Bu prototip, aile ve binary modellerini yerel olarak doğrulanmış PE analizlerinden eğitir. Bu üç kaynağın belirli dağıtımlarının lisans kabulü veya format dönüşümü teslim kapsamında yapılmadı.

Verinin izinlerini, kaynağını, aile etiketlerini ve örnekler arasındaki ilişkiyi manifestten önce doğrula. Benign örnekleri doğrulanabilir bir kaynaktan seç. Yakın kopyalara ve aynı sürüm hattındaki varyantlara ortak bir `group` değeri ver. Her sınıfın en az üç bağımsız grubu olmalı ve her gruplu ayrımda tüm sınıflar temsil edilmelidir.

```json
[
  {"analysis_id":"<yerel-kimlik>","label":"benign","group":"vendor-release-A"},
  {"analysis_id":"<yerel-kimlik>","label":"malware","family":"<doğrulanmış-aile>","group":"collection-lineage-C"}
]
```

Tam SHA-256 tekrarları reddedilir. Yakın kopya grup etiketleri operatörün veri hazırlığına bağlıdır. Uygulama örnek indirmez. Sentetik demo ayrı tutulur.
