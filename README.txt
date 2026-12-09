VOICE PLAY - Phần mềm đổi giọng + lọc ồn cho Windows

A. TẠO FILE CÀI ĐẶT (làm 1 lần trên máy có Python)
   1. Giải nén thư mục VoicePlay.
   2. Bấm đúp build_setup.bat  (cần Internet; script tự cài thư viện + Inno Setup).
   3. Lấy file:  Output\VoicePlay_Setup.exe

   Cách khác không cần cài gì: đẩy thư mục này lên GitHub, vào Actions > "Build Voice Play Setup" > Run workflow,
   tải VoicePlay_Setup.exe ở mục Artifacts.

B. NGƯỜI DÙNG CUỐI
   Chỉ cần chạy VoicePlay_Setup.exe -> Next -> Install. Không cần cài Python hay gì khác.

C. DÙNG VỚI OBS / ZOOM / DISCORD
   - Chọn Micro (đầu vào) = mic thật; Đầu ra = tai nghe của bạn.
   - OBS: thêm nguồn "Audio Output Capture" và chọn đúng thiết bị tai nghe đó (không cần phần mềm phụ).
     Hoặc cài VB-Cable (miễn phí), chọn Đầu ra = "CABLE Input", rồi chọn "CABLE Output" làm micro trong OBS/Discord/game.
   - Luôn đeo tai nghe để micro không thu lại tiếng loa.
