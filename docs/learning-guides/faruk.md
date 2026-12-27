# Faruk Emre Afşar · Scrum Master ve veri mimarisi

## CSE 311

Önce [Project 8](https://github.com/users/Lilithson/projects/8) üzerinden #17’yi göster. İpek’in `9054dbf` commit’ini Begüm onayladı. İpek PR #44’ü `develop` dalına birleştirdi. Integration CI, `56c59d9` üzerinde geçti. Bu zincir, bir işin Done durumuna hangi kanıtlarla geçtiğini gösterir.

**Velocity nasıl hesaplandı?** İlk üç sprint backlog’unda tamamlanan geçici puanlar 34, 44 ve 32. Ortalama 36,7. Birleştirmeler 26–27 Aralık’ta gerçekleşti. Haftalık velocity için gerçekleşen sprint tarihleri ve ekipçe onaylanmış puanlar gerekir.

## CSE 321

[Modellerde](../../academics/models.py) CourseOffering üzerinden Course, AcademicTerm ve InstructorProfile ilişkilerini göster. Aynı ders farklı dönemlerde ayrı offering kayıtlarına sahip olabilir. Enrollment, öğrenci ile offering arasındaki ilişkiyi kurar. Grade, enrollment ve assessment çiftine bağlıdır.

**Neden normalizasyon?** Ders adı tek yerde saklanıyor. Öğrenciye özel belgeler ortak ders bilgilerini çoğaltır. Bir değişiklikte bütün kopyaların güncellenmesi gerekir.

**Performans kanıtı nedir?** [Benchmark](../testing/reporting-efficiency.md) 1.000 öğrenci, 10.000 enrollment ve 27.000 grade içeriyor. Department report için medyan 1.045,04 ms’den 399,67 ms’ye düştü. Sıralama kaldırıldı ve yalnızca gerekli alanlar okundu. Tek istemciyle 20 sıcak istek ölçüldü.

## Uygulama provası

`demo_head` ile program outcome mapping listesini aç. Department report hedefini 80 yap. PO 1 için 85,0 ve PO 3 için 72,0 göster. Her ortalamada kaç öğrencinin puanı olduğunu belirt. Sonra İpek’in öğrenci ekranında aynı hesaplamanın kaynaklarını, Begüm’ün grade entry ekranını ve Berkay’ın CSV rollback testini açıklamayı dene.
