# Begüm Uzuner · Yetkilendirme ve akademik iş akışları

## CSE 311

Kullanıcı hikâyesinin acceptance criteria maddelerini ekrandaki davranışla eşleştir. #10 için atanmış offering, geçerli grade aralığı ve stale submission kontrolünü göster. #15 için course report filtresini ve eksik puan sayılarını açıkla. İpek’in #17 çalışmasında PR #44 üzerindeki incelemeyi örnek olarak kullan.

**Yetkilendirme testi neden gerekli?** Bir bağlantıyı gizlemek doğrudan URL erişimini engellemez. Testlerde farklı bir öğretim elemanı, öğrenci ve bölüm başkanıyla aynı endpoint’e gidilir. Öğretim elemanı yalnızca atanmış offering kayıtlarına erişir.

## CSE 321

[Grade entry](../../academics/views.py) sırasında offering ve enrollment satırları kilitlenir. Form, ekrandaki eski değeri veritabanındaki güncel değerle karşılaştırır. Başka bir işlem notu değiştirmişse öğretim elemanı sayfayı yeniden yüklemelidir.

**Assessment weight ile mapping weight arasındaki fark nedir?** Assessment weight ders notu içindir. LO hesabı assessment-to-LO weight kullanır. Midterm 90 ve Project 80 için LO 1 ağırlıkları 0,6 ve 0,4 olduğunda sonuç 86 olur. LO-to-PO weight ikinci aşamada uygulanır.

## Uygulama provası

`demo_instructor` ile CSE311 Course performance report ekranını aç. Midterm ve Project ortalamalarını göster. CSV onayından sonra DEMO002’nin midterm notunu 70’ten 75’e değiştir. İpek’in öğrenci raporunda değişikliği doğrula. Faruk’un department report ortalamasında her öğrencinin neden bir kez sayıldığını ve Berkay’ın rollback testini açıkla.
