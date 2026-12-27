# İpek Ertürk · Product Owner ve öğrenci deneyimi

## CSE 311

Öğrencinin bir program outcome puanını açıklayabilmesi için #14’ün acceptance criteria maddelerini aç. Ders, LO, grade ve mapping weight bilgilerini göster. Sonucun aynı hesaplama ile uyuşması ve yalnızca ilgili öğrencinin verilerinin görünmesi gerekiyor.

**Hangi geri bildirim tasarımı değiştirdi?** 390 piksel genişlikte tablo sayıları satır içinde bölüyordu. Mobil görünümde başlıkları her değerin yanına taşıdık. Klavye ile hesaplama açıldı ve LO bağlantısı izlendi. #17 için A4 çıktısında sayfa sonlarını ayrıca kontrol ettik.

**Bir iş nasıl tamamlanıyor?** #17’nin feature branch’i, PR #44, Begüm’ün onayı, iki PostgreSQL kontrolü ve integration CI bağlantısını sırayla göster. Sonra Project 8’de Done durumunu aç.

## CSE 321

Öğrenci dashboard’unda dönem filtresi ders listesini değiştirir. Program outcome hesabı kayıtlı bütün dönemleri kapsar. Printable report tüm dönemleri, notları ve hesaplamaları gösterir. [Öğrenci görünümü](../../academics/views.py) kullanıcı kimliğini ve Student rolünü doğrular.

**Puan nasıl açıklanır?** Midterm 90 ve Project 80. LO 1 için 90 × 0,6 + 80 × 0,4 = 86. LO 2 için 116 ÷ 1,4 ≈ 82,9. PO 1 için iki LO ağırlığı 2 ve 1. Tam hassasiyetle hesaplanan sonuç ekranda 85,0 görünür.

## Uygulama provası

`demo_elif` ile My outcomes ve Printable report ekranlarını aç. İkinci öğrenciyle Elif’in URL’sini dene. HTTP 404 sonucunu göster. Bir grade değişikliğinin rapora nasıl yansıdığını ve Berkay’ın CSV işleminin neden atomic olduğunu açıkla. Faruk’un ölçümlerinde medyan ile p95 arasındaki farkı anlat.
