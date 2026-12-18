// peel-ach-check: validates set files with the same code the emulator uses to load them,
// including a full parse of every trigger.
//
// Usage: peel-ach-check FILE...

#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "peel/achievements.h"

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: peel-ach-check FILE...\n";
        return 2;
    }

    int failed = 0;
    for (int i = 1; i < argc; ++i) {
        std::ifstream file(argv[i], std::ios::binary);
        if (!file) {
            ++failed;
            std::cout << "FAIL " << argv[i] << "\n  - cannot open\n";
            continue;
        }
        std::ostringstream text;
        text << file.rdbuf();

        const auto problems = peel::achievements::ValidateSet(text.str());
        if (problems.empty()) {
            std::cout << "ok   " << argv[i] << "\n";
            continue;
        }
        ++failed;
        std::cout << "FAIL " << argv[i] << "\n";
        for (const std::string& problem : problems) {
            std::cout << "  - " << problem << "\n";
        }
    }

    std::cout << (argc - 1) << " file(s) checked, " << failed << " with problems\n";
    return failed ? 1 : 0;
}
