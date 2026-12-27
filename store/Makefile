CC ?= gcc
CFLAGS ?= -O2
B ?= build
H = plugin_api_v1.h audio_fx_api_v2.h midi_fx_api_v1.h sidechain.h
all: $(B)/bridge.so $(B)/send.so $(B)/probe
$(B)/bridge.so: bridge.c $(H) ; mkdir -p $(B); $(CC) $(CFLAGS) -Wall -Wno-misleading-indentation -Wno-format-truncation -fPIC -shared -fvisibility=hidden $< -o $@ -lm -ldl
$(B)/send.so: send.c sidechain.h ; mkdir -p $(B); $(CC) $(CFLAGS) -Wall -Wno-misleading-indentation -Wno-format-truncation -fPIC -shared -fvisibility=hidden $< -o $@
$(B)/probe: probe.c $(H) ; mkdir -p $(B); $(CC) $(CFLAGS) -Wall -Wno-misleading-indentation -Wno-format-truncation $< -o $@ -ldl
clean: ; rm -rf $(B)
