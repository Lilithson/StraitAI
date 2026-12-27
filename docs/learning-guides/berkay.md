# Berkay Bıyık · Hesaplama, CSV import ve doğrulama

## CSE 311

TDD örneği olarak #13’teki CSV preview testlerini göster. İlk çalıştırmada route eksikti. Sonraki testler −1 ve 101 değerlerinin kabul edildiğini ortaya çıkardı. Grade modelinin validator’ları kullanıldı ve tüm testler geçti. [Workflow](../../.github/workflows/ci.yml) her push ve pull request için PostgreSQL ortamında kontrolleri çalıştırır.

**CI ve CD nasıl ayrılıyor?** CI, değişikliği test edip integration için kanıt üretir. Continuous Delivery, doğrulanmış paketi yayına hazırlar. Üretime otomatik deployment için ayrı bir süreç gerekir. Release etiketi ve paketi #21 kapsamında doğrulanacak.

## CSE 321

[Hesaplama](../../outcomes/calculations.py) her geçerli sonucu ağırlığıyla çarpar. Toplamı kullanılan ağırlıkların toplamına böler. Eksik not iki toplamdan da çıkarılır. Sıfırın ağırlığı paydaya eklenir. LO 1 = 86, LO 2 = 116 ÷ 1,4. PO 1 = (2 × 86 + 116 ÷ 1,4) ÷ 3 ≈ 85,0.

**CSV neden atomic?** [Import servisi](../../grade_import/services.py) önce bütün satırları doğrular. Onay sırasında enrollment ve grade kayıtları yeniden kontrol edilir. Bir değişiklik bütün batch’i reddeder. Testte insert sonrasında update hatası oluşunca insert de geri alındı. İki eşzamanlı onaydan yalnızca biri kaydedildi.

## Uygulama provası

Önce 101 içeren CSV dosyasını yükle. Row 3 hatasını göster. Dosyayı 70 ile düzelt ve onayla. Begüm’ün grade edit ekranında notu 75’e değiştir. İpek’in raporunda Elif’in sonucunun sabit kaldığını göster. Faruk’un PostgreSQL planlarında index scan ve sequential scan seçimini açıklamayı dene.
