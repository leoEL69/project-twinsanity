#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include "write_rgb.inc"

int main() {
    unsigned checks = 0;
    constexpr auto path = "capture.ppm";
    for (auto [w, h] : {std::pair{1, 1}, {19, 8}, {512, 448}, {513, 449}, {640, 512},
                        {1920, 1080}, {21845, 3}, {21846, 3}}) {
        std::vector<uint8_t> input(size_t(w) * h * 4);
        for (size_t i = 0; i < input.size(); ++i)
            input[i] = uint8_t((i + 17 * (i / 256) + 31 * (i / 16384)) & 255u);
        for (bool flip : {false, true}) {
            if (WriteRgbRows(path, input, w, h, flip) != 1) return 1;
            const std::string header = "P6\n" + std::to_string(w) + " " + std::to_string(h) + "\n255\n";
            std::ifstream file(path, std::ios::binary);
            const std::vector<uint8_t> bytes{std::istreambuf_iterator<char>(file), {}};
            if (bytes.size() != header.size() + size_t(w) * h * 3 ||
                !std::equal(header.begin(), header.end(), bytes.begin())) return 2;
            for (size_t i = 0; i < input.size() / 4; ++i) {
                const size_t j = flip ? (h - 1 - i / w) * w + i % w : i;
                if (std::memcmp(input.data() + 4 * i, bytes.data() + header.size() + j * 3, 3) != 0) return 3;
            }
            ++checks;
        }
        input.pop_back();
        if (WriteRgbRows(path, input, w, h, false) != 0) return 4;
    }
    std::printf("PPM: %u exact RGB frames, 8 short buffers rejected\n", checks);
}
