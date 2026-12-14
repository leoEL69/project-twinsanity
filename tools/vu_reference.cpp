// Local comparison harness. Link the native project's interpreter and run
// only vector microprograms with synthetic data and no external GIF sink.
#include "engine/vu/vu_unit.h"
#include "engine/vu/tiers/vu_interpreter_tier.h"
#include <cstdio>
#include <cstdint>
#include <cstring>

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    FILE* in = std::fopen(argv[1],"rb");
    FILE* out = std::fopen(argv[2],"wb");
    if (!in || !out) return 2;
    uint32_t param[5];
    while (std::fread(param,4,5,in)==5) {
        VuUnit u(1,nullptr,false,false);
        auto& state = u.state();
        auto& r = u.regs();
        const uint32_t begin=param[0], count=param[1], pc=param[2], steps=param[3];
        if (begin + count > 2048 || pc >= 2048 || steps > 8192) return 3;
        // Supply NOPs when a synthetic branch target is outside the installed segment.
        const uint32_t nop[] = {0x8000033c, 0x000002ff};
        for (int i=0; i<2048; ++i) std::memcpy(state.micro+8*i,nop,8);
        if (std::fread(state.micro+8*begin,8,count,in)!=count) return 4;
        for (int i=1;i<32;i++) {
            for(int j=0;j<4;j++) r.VF[i].F[j] = float((i*4+j)%23 - 11)/4.0f;
        }
        for (int i=1;i<16;i++) r.VI[i]=param[4] ? 0 : uint16_t(i*101);
        for (int i=0;i<4;i++) r.ACC.F[i] = float(i+1)/4.0f;
        r.Q = 0.75f;
        r.I = 0x3f000000;
        r.R = 0x3f855555;
        for (int i=0;i<4096;i++) {
            uint32_t value=0x3f000000u + ((i*93u)&0xfffu)*2048u;
            std::memcpy(state.data+i*4,&value,4);
        }
        u.SetVifTop(300,0);
        VuInterpreterTier tier(steps);
        tier.Run(u,pc*8);
        uint32_t hash=2166136261u;
        for(auto byte:state.data) hash=(hash^byte)*16777619u;
        // Compare explicit architectural fields only, without structure padding.
        std::fwrite(r.VF,16,32,out);
        std::fwrite(r.VI,2,16,out);
        std::fwrite(&r.ACC,16,1,out);
        std::fwrite(&r.Q,4,1,out);
        std::fwrite(&r.I,4,1,out);
        std::fwrite(&r.R,4,1,out);
        std::fwrite(&r.status_flag,2,1,out);
        std::fwrite(&r.mac_flag,2,1,out);
        std::fwrite(&r.clip_flag,4,1,out);
        std::fwrite(&hash,4,1,out);
        uint32_t last = state.cur_bundle_pc / 8;
        std::fwrite(&last,4,1,out);
    }
    std::fclose(in);
    std::fclose(out);
    return 0;
}

