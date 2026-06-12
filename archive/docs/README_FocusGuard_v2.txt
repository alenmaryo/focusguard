FocusGuard v2

1) Hızlı kullanım (VS Code açmadan):
- Aynı klasördeyken run_focusguard.bat dosyasına çift tıkla.
- Python kurulu değilse önce kurman gerekir.

2) EXE oluşturma:
- build_focusguard_exe.bat dosyasına çift tıkla.
- İşlem bitince dist\FocusGuard.exe oluşur.
- Bundan sonra doğrudan EXE ile çalıştırabilirsin.

3) Chrome sekme kuralı nasıl çalışır?
- chrome.exe izinli uygulamalar listesinde olmalı.
- Allowed Chrome Tabs listesine eklediğin başlık/anahtar kelimeler dışında bir Chrome sekmesi aktif olursa kesme ekranı gelir.
- Yeni Sekme de izin dışı kabul edilir.
- İstersen kesme ekranındaki 'Sekmeyi Kapat' butonuyla aktif sekmeyi kapatabilirsin.

4) Önemli not:
- Bu sürüm, aktif sekmenin pencere başlığını kontrol eder.
- Arka plandaki pasif sekmeleri okumaz; aktif olduğunda yakalar ve interrupt eder.
