# Third-Party Notices

Original SilentGuard source code is licensed under the MIT License (`LICENSE`).
Third-party models, datasets, and libraries retain their own respective licenses:

1. **YAMNet (Google / TensorFlow Hub)**
   - Source: `https://tfhub.dev/google/yamnet/1`
   - License: Apache License 2.0
   - Ontology: AudioSet (Google)

2. **ESC-50 Dataset (Karol J. Piczak)**
   - Source: `https://github.com/karolpiczak/ESC-50`
   - License: CC BY-NC 4.0 (audio clips) / MIT (code)
   - Note: Not redistributed in this repository; acquired externally into `DATA_DIR`.

3. **SSE_Library_ALARMS (Craig Smith / USC Cinema / Sunset Editorial)**
   - Source: `https://archive.org/details/SSE_Library_ALARMS`
   - License: CC0 1.0 Universal (Public Domain Dedication)
   - Compact excerpts included in `demo_data/audio/`.

4. **NFPA Fire Alarm Recording (`NFPA_Fire_Alarm.ogg`)**
   - Source: `https://commons.wikimedia.org/wiki/File:NFPA_Fire_Alarm.ogg`
   - Compact excerpt (`demo_fire_alarm_nfpa.wav`) included in `demo_data/audio/`.

5. **WESAD Dataset (Schmidt et al., 2018)**
   - Original Citation: Philip Schmidt, Attila Reiss, Robert Duerichen, Claus Marberger, Kristof Van Laerhoven. "Introducing WESAD, a Multimodal Dataset for Wearable Stress and Affect Detection." ICMI 2018.
   - Mirror used: `LouisSimon/wesad-parquet` (`wesad_4_3_120.parquet`).
   - Compact anonymized replay windows for 3 subjects included in `demo_data/wesad_replay.json`.
