# SilentGuard — Kurulum ve Çalıştırma Rehberi (Türkçe)

## Gereksinimler
- Windows 10/11 (Yönetici yetkisi gerekmez)
- Python 3.11+ (Python 3.13.17 ile doğrulanmıştır)
- İnternet bağlantısı (ilk kurulumda pip paketleri ve TFHub YAMNet önbelleği için)

## Adım Adım Kurulum
1. `SilentGuard_Portable.zip` dosyasını mümkünse kısa bir klasör yoluna (ör. `C:\SilentGuard`) çıkarın. *(Not: Windows'ta Long Paths desteği kapalıysa çok derin klasör yolları TensorFlow C++ başlık dosyalarında 260 karakter sınırına takılabilir.)*
2. `KURULUM.bat` dosyasına çift tıklayın (veya PowerShell/CMD'den `.\KURULUM.bat` çalıştırın).
   - Sanal ortam (`.venv`) otomatik oluşturulur, `requirements.txt` kurulur ve `.env.example` dosyasından `.env` kopyalanır.
3. Uygulamayı başlatmak için `BASLAT.bat` çalıştırın ve tarayıcıdan `http://127.0.0.1:8000` adresine gidin.
4. Otomatik birim ve entegrasyon testlerini çalıştırmak için `SISTEM_TESTI.bat` kullanın.

## İki Oturumlu Demo Senaryosu
1. Tarayıcıda iki sekme açın: `http://127.0.0.1:8000`.
2. **1. Sekme (Kullanıcı):** `User Session` düğmesine tıklayın ve `User Console` sekmesine geçin.
3. **2. Sekme (Destekçi / Bakıcı):** `Caregiver Session` düğmesine tıklayın ve `Supporter` sekmesine geçin.
4. **1. Sekmede:** `Run Genuine Fire Bell (CC0)` düğmesine basın. Anında görsel uyarı açılır ve geri sayım başlar.
5. `Request Help Now` düğmesine basın (veya zaman aşımını bekleyin). **2. Sekmede** WebSocket üzerinden canlı bildirim görünür.
6. **2. Sekmede:** `Confirm Supporter Receipt` düğmesine basın (alındı onayı).
7. **1. Sekmede:** `I Am Safe (Self-Report)` düğmesine basarak güvenli olduğunuzu açıkça bildirin.
