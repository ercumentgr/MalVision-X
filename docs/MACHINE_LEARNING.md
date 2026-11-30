# Makine öğrenmesi

Binary model benign/malware etiketlerini, aile modeli sadece etiketli malware ailelerini kullanır. Random Forest, RBF SVM, KNN ve Logistic Regression aynı seed ve gruplarla denenir. SVM, KNN ve Logistic Regression ölçeklemesi eğitim sırasında fit edilir. Validation macro F1 en iyi adayı seçer. Holdout yalnızca seçilen model için sonuç üretir.

0.75 altındaki tahminler çekimser kalır. Binary Isolation Forest eğitim kümesinin benign bölümüne fit edilir ve bilinen malware kararı yokken negatif anomali skoru anormal sonucu doğurabilir. Olasılıklar ayrıca kalibre edilmemiştir. Yerel açıklama, etkisi araştırılan girdiyi eğitim medyanıyla değiştirip aynı sınıf olasılığındaki değişimi ölçer. Bu yöntem tekil girdilerin tepkisini gösterir ve korelasyonlu girdiler arasındaki ortak etkileri tam ayrıştıramaz.
