// Sidecar -> LV2: runs a machine or an effect written for Sidecar's plugin interface (rmp_api.h, rmp_api3.h) as an
// ordinary LV2 plugin. Compiled together with the machine's own sources; meta.h comes from its manifest (build.py).
// SPDX-License-Identifier: GPL-3.0-or-later
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <lv2/atom/atom.h>
#include <lv2/atom/util.h>
#include <lv2/core/lv2.h>
#include <lv2/midi/midi.h>
#include <lv2/time/time.h>
#include <lv2/urid/urid.h>
#include "rmp/rmp_api3.h"

extern "C" const rmp_plugin rmp_entry;

enum Kind { NUM, BIP, LIST, FREE, SYNC, STAGE, SPREAD, VOICES, MIX };
struct Ctl { int p; Kind kind; int n; };       // p: 0..15, n: number of names
#include "meta.h"                              // kUri, kEffect, kVoices, kLegato, kGain, kCtl[], kNumCtl

namespace
{
constexpr int kBlock = 12, kMaxVoices = 8;
constexpr float kFs = 48000.0f;

// ── The machine's host ──────────────────────────────────────────────────
void hostLog(const char*) {}
uint32_t hostRandom(uint32_t* s) { uint32_t x = *s ? *s : 2463534242u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return *s = x; }
int32_t noPool(int32_t, rmp_pool_info*) { return RMP_POOL_EMPTY; }
int32_t noPoolRead(int32_t, uint32_t, float*, int32_t) { return 0; }
rmp3_host g_host3 = { RMP3_MAGIC, sizeof(rmp3_host), RMP3_MINOR,
    RMP3_CAP_TRANSPORT | RMP3_CAP_ARENA | RMP3_CAP_GUARD | RMP3_CAP_STEREO | RMP3_CAP_AUDIO_IN | RMP3_CAP_EFFECT | RMP3_CAP_BLOCK_P | RMP3_CAP_FX_P16,
    4, 1500, 64u << 20, 0, {} };
rmp_host g_host = { RMP_API, kFs, kBlock, hostLog, hostRandom, {} };
const rmp3_plugin* api3() { return rmp_entry.api >= 2u ? static_cast<const rmp3_plugin*>(rmp_entry.reserved[RMP_P_V3]) : nullptr; }
bool startOnce()
{
    static const bool ok = [] {
        g_host.api = 3;
        g_host.reserved[RMP_H_POOL_INFO] = reinterpret_cast<void*>(noPool);
        g_host.reserved[RMP_H_POOL_READ] = reinterpret_cast<void*>(noPoolRead);
        g_host.reserved[RMP_H_V3] = &g_host3;
        return rmp_entry.magic == RMP_PLUGIN_MAGIC && (rmp_entry.init == nullptr || rmp_entry.init(&g_host) == 0);
    }();
    return ok;
}
void* zeroed(size_t bytes)
{
    void* p = nullptr;
    if (bytes == 0 || posix_memalign(&p, 64, (bytes + 63) & ~size_t(63)) != 0) return nullptr;
    std::memset(p, 0, bytes);
    return p;
}

struct FlushToZero
{
#if defined(__aarch64__)
    uint64_t saved;
    FlushToZero() { __asm__ volatile("mrs %0, fpcr" : "=r"(saved)); __asm__ volatile("msr fpcr, %0" : : "r"(saved | (1ull << 24))); }
    ~FlushToZero() { __asm__ volatile("msr fpcr, %0" : : "r"(saved)); }
#elif defined(__SSE2__)
    unsigned saved = __builtin_ia32_stmxcsr();
    FlushToZero() { __builtin_ia32_ldmxcsr(saved | 0x8040); }
    ~FlushToZero() { __builtin_ia32_ldmxcsr(saved); }
#endif
};

// ── Other sample rates: the machines are hard-wired to 48 kHz ───────────
class Resampler
{
public:
    void prepare(double step)
    {
        step_ = step; pos_ = kTaps / 2; write_ = kTaps;
        const double cut = std::min(1.0, 1.0 / step) * 0.95;
        for (int p = 0; p <= kPhases; ++p)
        {
            double sum = 0, v[kTaps];
            for (int i = 0; i < kTaps; ++i)
            {
                const double x = (i - (kTaps / 2 - 1)) - static_cast<double>(p) / kPhases;
                const double s = std::abs(x) < 1e-9 ? cut : std::sin(M_PI * cut * x) / (M_PI * x);
                const double w = std::abs(x) >= kTaps / 2 ? 0.0 : 0.5 + 0.5 * std::cos(M_PI * x / (kTaps / 2));
                sum += v[i] = s * w;
            }
            for (int i = 0; i < kTaps; ++i) table_[p][i] = static_cast<float>(v[i] / sum);
        }
    }
    void push(float l, float r) { l_[write_ & kMask] = l; r_[write_ & kMask] = r; ++write_; }
    bool ready() const { return static_cast<uint64_t>(pos_) + kTaps / 2 < write_; }
    void pull(float& l, float& r)
    {
        const auto base = static_cast<uint64_t>(pos_);
        const double f = (pos_ - static_cast<double>(base)) * kPhases;
        const int p = static_cast<int>(f);
        const auto a = static_cast<float>(f - p);
        l = r = 0;
        for (int i = 0; i < kTaps; ++i)
        {
            const float c = table_[p][i] + a * (table_[p + 1][i] - table_[p][i]);
            const auto k = (base + static_cast<uint64_t>(i) - (kTaps / 2 - 1)) & kMask;
            l += c * l_[k]; r += c * r_[k];
        }
        pos_ += step_;
    }

private:
    static constexpr int kTaps = 16, kPhases = 128;
    static constexpr uint64_t kMask = 4095;
    float table_[kPhases + 1][kTaps] {}, l_[kMask + 1] {}, r_[kMask + 1] {};
    double pos_ = 0, step_ = 1;
    uint64_t write_ = 0;
};

// ── The plugin ──────────────────────────────────────────────────────────
struct Voice
{
    void *state = nullptr, *arena = nullptr;
    int note = -1;
    bool gate = false, sounding = false;
    uint64_t age = 0;
    int quiet = 0;
};
struct Event { uint32_t frame; uint8_t m[3]; };

struct Plugin
{
    double rate = kFs;
    LV2_URID midi = 0, sequence = 0, position = 0, bpmKey = 0, speedKey = 0, beatKey = 0, barKey = 0, barBeatKey = 0, perBarKey = 0,
             object = 0, blank = 0, aFloat = 0, aDouble = 0, aInt = 0, aLong = 0;
    const LV2_Atom_Sequence* in = nullptr;
    const float* audioIn[2] {};
    float* audioOut[2] {};
    const float* ctl[kNumCtl] {};
    float last[kNumCtl] {};
    float p[RMP_PARAMS] {}, mix = 0.5f, mixNow = 0.5f;
    int limit = kVoices;                       // voices in use
    Voice voices[kMaxVoices];
    void* shared = nullptr;
    int held[128] {}, numHeld = 0;
    uint64_t clock = 0;
    bool pedal = false, released[128] {};
    rmp3_transport transport { 0, 120.0f, 20833.333f, 0, -1, 0, 0, 0 };
    double beat = 0, free = 0;
    bool knowsBeat = false;
    uint32_t block = 0;
    Resampler toMachine, fromMachine;
    float pendingIn[2][kBlock] {}; int numPending = 0;
    Event events[256]; int numEvents = 0;

    // Knobs
    float control(int i) const { const float v = ctl[i] != nullptr ? *ctl[i] : 0.0f; return std::isfinite(v) ? v : 0.0f; }
    static float zone(int index, int n) { return std::min(127.0f, std::floor((static_cast<float>(std::clamp(index, 0, n - 1)) + 0.5f) * 128.0f / static_cast<float>(n))); }
    bool readKnobs(bool force)
    {
        bool changed = force;
        for (int i = 0; i < kNumCtl; ++i) { const float v = control(i); changed = changed || v != last[i]; last[i] = v; }
        if (!changed) return false;
        float stage = 0, spread = 0, time = 0; int sync = 0;
        for (int i = 0; i < kNumCtl; ++i)
        {
            const auto& c = kCtl[i];
            const float v = last[i];
            switch (c.kind)
            {
                case NUM: p[c.p] = std::clamp(v, 0.0f, 127.0f); break;
                case BIP: p[c.p] = std::clamp(v + 64.0f, 0.0f, 127.0f); break;
                case LIST: p[c.p] = zone(static_cast<int>(std::lround(v)), c.n); break;
                case FREE: time = std::clamp(v, 0.0f, 63.9f); break;
                case SYNC: sync = static_cast<int>(std::lround(v)); break;
                case STAGE: stage = v; break;
                case SPREAD: spread = std::clamp(v, 0.0f, 100.0f) * 0.01f; break;
                case VOICES: limit = std::clamp(static_cast<int>(std::lround(v)), 1, kVoices); break;
                case MIX: mix = std::clamp(v, 0.0f, 100.0f) * 0.01f; break;
            }
        }
        for (int i = 0; i < kNumCtl; ++i) // two of ours on one of theirs
        {
            const auto& c = kCtl[i];
            if (c.kind == SYNC) p[c.p] = sync > 0 ? 64.0f + 8.0f * static_cast<float>(std::min(sync, c.n) - 1) + 4.0f : time;
            if (c.kind == STAGE) { const int z = std::clamp(static_cast<int>(std::lround(stage)), 0, 2), low = (z * 128 + 2) / 3; p[c.p] = static_cast<float>(low) + std::floor(spread * (z == 2 ? 41.0f : 42.0f)); }
        }
        if (rmp_entry.params != nullptr)
            for (int i = 0; i < kVoices; ++i) rmp_entry.params(voices[i].state, p);
        return true;
    }

    // Notes
    void start(Voice& v, int note, float velocity)
    {
        v.note = note; v.gate = true; v.sounding = true; v.age = ++clock; v.quiet = 0;
        if (rmp_entry.note_on != nullptr) rmp_entry.note_on(v.state, static_cast<float>(note), velocity);
    }
    void stop(Voice& v)
    {
        if (!v.gate) return;
        v.gate = false; v.quiet = 0; v.age = ++clock;
        if (rmp_entry.note_off != nullptr) rmp_entry.note_off(v.state);
    }
    void noteOn(int note, float velocity)
    {
        released[note] = false;
        numHeld = static_cast<int>(std::remove(held, held + numHeld, note) - held);
        if (numHeld < 128) held[numHeld++] = note;
        Voice* best = nullptr;
        for (int i = 0; i < limit; ++i) if (voices[i].sounding && voices[i].note == note) best = &voices[i];
        for (int i = 0; i < limit && best == nullptr; ++i) if (!voices[i].sounding) best = &voices[i];
        if (best == nullptr) // the one that was let go longest ago, or else the oldest
            for (int i = 0; i < limit; ++i)
                if (best == nullptr || (best->gate && !voices[i].gate) || (best->gate == voices[i].gate && voices[i].age < best->age)) best = &voices[i];
        start(*best, note, velocity);
    }
    void noteOff(int note)
    {
        if (pedal) { released[note] = true; return; }
        numHeld = static_cast<int>(std::remove(held, held + numHeld, note) - held);
        for (int i = 0; i < kVoices; ++i)
            if (voices[i].gate && voices[i].note == note)
            {
                if ((kLegato || limit == 1) && kGlides && numHeld > 0) start(voices[i], held[numHeld - 1], 0.6f); // back to the key still held
                else stop(voices[i]);
            }
    }
    void allOff() { numHeld = 0; pedal = false; for (int i = 0; i < kVoices; ++i) stop(voices[i]); }
    void handle(const uint8_t* m)
    {
        switch (m[0] & 0xf0)
        {
            case 0x90: if (m[2] > 0) { noteOn(m[1] & 127, static_cast<float>(m[2]) / 127.0f); break; } noteOff(m[1] & 127); break;
            case 0x80: noteOff(m[1] & 127); break;
            case 0xb0:
                if (m[1] == 64)
                {
                    pedal = m[2] >= 64;
                    if (!pedal) for (int n = 0; n < 128; ++n) if (released[n]) { released[n] = false; noteOff(n); }
                }
                else if (m[1] == 120 || m[1] == 123) allOff();
                break;
            default: break;
        }
    }

    // Time
    double number(const LV2_Atom* a, double fallback) const
    {
        if (a == nullptr) return fallback;
        if (a->type == aFloat) return reinterpret_cast<const LV2_Atom_Float*>(a)->body;
        if (a->type == aDouble) return reinterpret_cast<const LV2_Atom_Double*>(a)->body;
        if (a->type == aInt) return reinterpret_cast<const LV2_Atom_Int*>(a)->body;
        if (a->type == aLong) return static_cast<double>(reinterpret_cast<const LV2_Atom_Long*>(a)->body);
        return fallback;
    }
    void readTime(const LV2_Atom_Object* o)
    {
        const LV2_Atom *b = nullptr, *s = nullptr, *at = nullptr, *bar = nullptr, *inBar = nullptr, *perBar = nullptr;
        lv2_atom_object_get(o, bpmKey, &b, speedKey, &s, beatKey, &at, barKey, &bar, barBeatKey, &inBar, perBarKey, &perBar, 0);
        const double bpm = number(b, transport.bpm);
        if (bpm > 1) { transport.bpm = static_cast<float>(bpm); transport.tick_us = static_cast<float>(60.0e6 / (24.0 * bpm)); }
        const bool was = (transport.flags & RMP3_T_RUNNING) != 0, now = number(s, was ? 1 : 0) != 0;
        transport.flags &= ~(RMP3_T_START | RMP3_T_STOP | RMP3_T_JUMP);
        transport.flags = (transport.flags & ~RMP3_T_RUNNING) | (now ? RMP3_T_RUNNING : 0u) | (now && !was ? RMP3_T_START : 0u) | (!now && was ? RMP3_T_STOP : 0u);
        double p2 = number(at, -1);
        if (p2 < 0 && bar != nullptr) p2 = number(bar, 0) * number(perBar, 4) + number(inBar, 0);
        if (p2 >= 0)
        {
            if (std::abs(p2 - beat) > 0.1) transport.flags |= RMP3_T_JUMP;
            beat = p2; knowsBeat = true;
        }
    }
    void passTime(int n)
    {
        const double ticks = n / kFs * transport.bpm / 60.0 * 24.0;
        free = std::fmod(free + ticks, 2304.0);
        transport.free_tick = static_cast<float>(free);
        transport.flags &= ~(RMP3_T_START | RMP3_T_STOP | RMP3_T_JUMP);
        if (transport.flags & RMP3_T_RUNNING) beat += ticks / 24.0;
    }
    void setTime()
    {
        const bool locked = knowsBeat && (transport.flags & RMP3_T_RUNNING);
        transport.flags = (transport.flags & ~(RMP3_T_LOCKED | RMP3_T_CLOCKED)) | RMP3_T_CLOCKED | (locked ? RMP3_T_LOCKED : 0u);
        const double tick = std::max(0.0, beat * 24.0);
        transport.song_tick = locked ? static_cast<int32_t>(tick) : -1;
        transport.song_frac = locked ? static_cast<float>(tick - std::floor(tick)) : 0.0f;
        transport.step16 = locked ? static_cast<uint32_t>(transport.song_tick / 6) : 0u;
    }

    // Sound, n <= kBlock at 48 kHz
    void render(const float* const* input, float* l, float* r, int n)
    {
        setTime();
        const auto* v3 = api3();
        float out[2][16], mono[16];
        const float silence[16] {};
        std::fill_n(l, n, 0.0f); std::fill_n(r, n, 0.0f);
        for (int i = 0; i < (kEffect ? 1 : kVoices); ++i)
        {
            auto& v = voices[i];
            if (!kEffect && !v.sounding) continue;
            const bool own3 = v3 != nullptr && v3->render != nullptr;
            float* right = out[1];
            if (own3)
            {
                rmp3_block b {};
                b.size = sizeof b; b.n = n; b.gen = block; b.flags = kEffect ? RMP3_B_WET_ONLY : 0u;
                b.out[0] = out[0]; b.out[1] = v3->out_channels > 1 ? out[1] : nullptr;
                if (b.out[1] == nullptr) { right = out[0]; b.flags |= RMP3_B_MONO_OUT; }
                if (kEffect)
                {
                    for (int k = 0; k < n; ++k) mono[k] = 0.5f * (input[0][k] + input[1][k]);
                    b.in[0] = v3->in_channels > 1 ? input[0] : mono;
                    b.in[1] = v3->in_channels > 1 ? input[1] : nullptr;
                }
                if (v3->aux_channels > 0) b.aux[0] = silence;
                if (v3->aux_channels > 1) b.aux[1] = silence;
                b.p = p; b.p_changed = 0xffffu; b.place = kEffect ? RMP3_AT_SEND : RMP3_AT_VOICE; b.transport = &transport;
                rmp3_sig_in none[4]; for (auto& s : none) s = { silence, 0, 0 };
                float value[4] {}, *signal[4] {}, scratch[4][16];
                for (int k = 0; k < std::min<int>(4, v3->sig_out_n); ++k) if (v3->sig_out != nullptr && v3->sig_out[k].rate == RMP3_SIG_AUDIO) signal[k] = scratch[k];
                b.sig_in = none; b.sig_audio = signal; b.sig_value = value;
                v3->render(v.state, &b);
            }
            else { rmp_entry.render(v.state, out[0], n); right = out[0]; }
            float peak = 0;
            for (int k = 0; k < n; ++k)
            {
                float a = out[0][k], c = right[k];
                if (!std::isfinite(a)) a = 0;
                if (!std::isfinite(c)) c = 0;
                peak = std::max(peak, std::max(std::abs(a), std::abs(c)));
                l[k] += a * kGain; r[k] += c * kGain;
            }
            if (!kEffect)
            {
                v.quiet = peak < 3.0e-5f ? v.quiet + n : 0;
                if (v.quiet > (v.gate ? 4 * 48000 : 12000)) v.sounding = false;
            }
        }
        if (kEffect)
        {
            for (int k = 0; k < n; ++k)
            {
                mixNow += (mix - mixNow) * 0.002f;
                const float dry = std::min(1.0f, 2.0f - 2.0f * mixNow), wet = std::min(1.0f, 2.0f * mixNow);
                l[k] = input[0][k] * dry + l[k] * wet; r[k] = input[1][k] * dry + r[k] * wet;
            }
        }
        ++block;
        passTime(n);
    }
};

LV2_Handle instantiate(const LV2_Descriptor*, double rate, const char*, const LV2_Feature* const* features)
{
    LV2_URID_Map* map = nullptr;
    for (; features != nullptr && *features != nullptr; ++features) if (!std::strcmp((*features)->URI, LV2_URID__map)) map = static_cast<LV2_URID_Map*>((*features)->data);
    if (map == nullptr || !startOnce()) return nullptr;
    auto* s = new Plugin;
    auto id = [&](const char* uri) { return map->map(map->handle, uri); };
    s->rate = rate;
    s->midi = id(LV2_MIDI__MidiEvent); s->position = id(LV2_TIME__Position); s->bpmKey = id(LV2_TIME__beatsPerMinute); s->speedKey = id(LV2_TIME__speed);
    s->beatKey = id(LV2_TIME__beat); s->barKey = id(LV2_TIME__bar); s->barBeatKey = id(LV2_TIME__barBeat); s->perBarKey = id(LV2_TIME__beatsPerBar);
    s->object = id(LV2_ATOM__Object); s->blank = id(LV2_ATOM__Blank); s->aFloat = id(LV2_ATOM__Float); s->aDouble = id(LV2_ATOM__Double); s->aInt = id(LV2_ATOM__Int); s->aLong = id(LV2_ATOM__Long);
    if (std::abs(rate - kFs) > 0.5) { s->fromMachine.prepare(kFs / rate); s->toMachine.prepare(rate / kFs); }

    const auto* v3 = api3();
    const uint32_t sharedBytes = v3 != nullptr ? std::max(v3->shared_min, v3->shared_want) : 0, arenaBytes = v3 != nullptr ? std::max(v3->voice_min, v3->voice_want) : 0;
    s->shared = zeroed(sharedBytes);
    if (v3 != nullptr && v3->setup != nullptr)
    {
        const rmp3_setup setup { &g_host, &g_host3, s->shared, sharedBytes, arenaBytes, static_cast<uint32_t>(kVoices), kEffect ? 64 : 1 };
        for (int i = 0; i < 100000 && v3->setup(&setup) == RMP3_SETUP_MORE; ++i) {}
    }
    for (int i = 0; i < kVoices; ++i)
    {
        auto& v = s->voices[i];
        v.state = zeroed(std::max(64u, rmp_entry.state_bytes)); v.arena = zeroed(arenaBytes);
        if (rmp_entry.voice_init != nullptr) rmp_entry.voice_init(v.state);
        if (v3 != nullptr && v3->voice_attach != nullptr)
        {
            const rmp3_voice where { s->shared, v.arena, sharedBytes, arenaBytes, kEffect ? 64 : 1, kEffect ? -1 : i, kEffect ? -1 : i, kEffect ? RMP3_AT_SEND : RMP3_AT_VOICE };
            v3->voice_attach(v.state, &where);
        }
        if (auto enter = rmp_voice_enter_of(&rmp_entry)) enter(v.state);
    }
    return s;
}
void connect(LV2_Handle h, uint32_t port, void* data)
{
    auto* s = static_cast<Plugin*>(h);
    constexpr uint32_t first = kEffect ? 5 : 3;
    if (port == 0) s->in = static_cast<const LV2_Atom_Sequence*>(data);
    else if (kEffect && port <= 2) s->audioIn[port - 1] = static_cast<const float*>(data);
    else if (port < first) s->audioOut[port - (kEffect ? 3 : 1)] = static_cast<float*>(data);
    else if (port - first < static_cast<uint32_t>(kNumCtl)) s->ctl[port - first] = static_cast<const float*>(data);
}
void activate(LV2_Handle h)
{
    auto* s = static_cast<Plugin*>(h);
    s->allOff();
    s->readKnobs(true);
    s->mixNow = s->mix;
}
void run(LV2_Handle h, uint32_t frames)
{
    auto* s = static_cast<Plugin*>(h);
    if (s->audioOut[0] == nullptr || s->audioOut[1] == nullptr) return;
    FlushToZero ftz;
    s->readKnobs(false);
    s->numEvents = 0;
    if (s->in != nullptr)
        LV2_ATOM_SEQUENCE_FOREACH(s->in, e)
        {
            if (e->body.type == s->midi && e->body.size >= 2 && s->numEvents < 256)
            {
                auto& to = s->events[s->numEvents++];
                const auto* m = reinterpret_cast<const uint8_t*>(e + 1);
                to.frame = static_cast<uint32_t>(std::clamp<int64_t>(e->time.frames, 0, std::max<int64_t>(0, int64_t(frames) - 1)));
                to.m[0] = m[0]; to.m[1] = m[1]; to.m[2] = e->body.size > 2 ? m[2] : 0;
            }
            else if (e->body.type == s->object || e->body.type == s->blank)
                if (const auto* o = reinterpret_cast<const LV2_Atom_Object*>(&e->body); o->body.otype == s->position) s->readTime(o);
        }
    const float *inL = kEffect && s->audioIn[0] != nullptr ? s->audioIn[0] : nullptr, *inR = kEffect && s->audioIn[1] != nullptr ? s->audioIn[1] : inL;
    float *outL = s->audioOut[0], *outR = s->audioOut[1];
    const bool same = std::abs(s->rate - kFs) <= 0.5;
    float a[2][kBlock], b[2][kBlock];
    int next = 0;
    for (uint32_t at = 0; at < frames;)
    {
        while (next < s->numEvents && s->events[next].frame <= at) s->handle(s->events[next++].m);
        uint32_t n = std::min<uint32_t>(kBlock, frames - at);
        if (next < s->numEvents) n = std::min(n, s->events[next].frame - at);
        for (uint32_t k = 0; k < n; ++k) { a[0][k] = inL != nullptr ? inL[at + k] : 0.0f; a[1][k] = inR != nullptr ? inR[at + k] : 0.0f; }
        if (same)
        {
            const float* input[2] = { a[0], a[1] };
            s->render(input, b[0], b[1], static_cast<int>(n));
            std::copy_n(b[0], n, outL + at); std::copy_n(b[1], n, outR + at);
        }
        else
        {
            if (kEffect)
                for (uint32_t k = 0; k < n; ++k)
                {
                    s->toMachine.push(a[0][k], a[1][k]);
                    while (s->toMachine.ready())
                    {
                        s->toMachine.pull(s->pendingIn[0][s->numPending], s->pendingIn[1][s->numPending]);
                        if (++s->numPending < kBlock) continue;
                        const float* input[2] = { s->pendingIn[0], s->pendingIn[1] };
                        s->render(input, b[0], b[1], kBlock);
                        for (int q = 0; q < kBlock; ++q) s->fromMachine.push(b[0][q], b[1][q]);
                        s->numPending = 0;
                    }
                }
            for (uint32_t k = 0; k < n; ++k)
            {
                while (!kEffect && !s->fromMachine.ready())
                {
                    const float* input[2] = { a[0], a[1] };
                    s->render(input, b[0], b[1], kBlock);
                    for (int q = 0; q < kBlock; ++q) s->fromMachine.push(b[0][q], b[1][q]);
                }
                if (s->fromMachine.ready()) s->fromMachine.pull(outL[at + k], outR[at + k]);
                else outL[at + k] = outR[at + k] = 0.0f;   // an effect's first blocks
            }
        }
        at += n;
    }
}
void cleanup(LV2_Handle h)
{
    auto* s = static_cast<Plugin*>(h);
    for (int i = 0; i < kVoices; ++i)
    {
        if (auto leave = rmp_voice_leave_of(&rmp_entry)) leave(s->voices[i].state);
        std::free(s->voices[i].state); std::free(s->voices[i].arena);
    }
    std::free(s->shared);
    delete s;
}
const LV2_Descriptor descriptor { kUri, instantiate, connect, activate, run, nullptr, cleanup, [](const char*) -> const void* { return nullptr; } };
}

LV2_SYMBOL_EXPORT const LV2_Descriptor* lv2_descriptor(uint32_t index) { return index == 0 ? &descriptor : nullptr; }
