# Monomodule für den Raspberry Pi bauen

    git clone https://github.com/shnolk/monomodule && cd monomodule && git checkout 23e5410
    cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DMNM_BUILD_TESTS=OFF -DMNM_COPY_PLUGINS=OFF
    cmake --build build --target MnmOne_VST3 MnmSix_VST3 MnmFx_VST3

Am Quellcode ist nichts geändert. Hier wurde auf einem PC mit gcc 13 für aarch64 gebaut, gegen glibc 2.35 und mit JUCE 8.0.12 statt 8.0.9. `moduleinfo.json` fehlt, weil das Hilfsprogramm dafür auf dem Pi laufen müsste.
