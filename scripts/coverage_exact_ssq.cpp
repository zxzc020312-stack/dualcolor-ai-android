#include <algorithm>
#include <array>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <vector>

using namespace std;

namespace {
constexpr int RED_N = 33;
constexpr int RED_K = 6;
constexpr int BLUE_N = 16;
constexpr long long RED_TOTAL = 1107568;
constexpr long long OUTCOME_TOTAL = RED_TOTAL * BLUE_N;

struct Ticket { uint64_t redMask = 0; int blue = -1; };
struct CoverageAudit {
    array<long long, 6> standardTiers{};
    long long anyPrizeIncludingFuyun = 0;
};

vector<uint64_t> redDraws;

long long popcount16(uint16_t value) { return __builtin_popcount(static_cast<unsigned>(value)); }

void generateRedDraws(int start, int depth, array<int, RED_K>& chosen) {
    if (depth == RED_K) {
        uint64_t mask = 0;
        for (int value : chosen) mask |= (1ULL << (value + 1));
        redDraws.push_back(mask);
        return;
    }
    const int last = RED_N - (RED_K - depth);
    for (int value = start; value <= last; ++value) {
        chosen[depth] = value;
        generateRedDraws(value + 1, depth + 1, chosen);
    }
}

void initializeUniverse() {
    array<int, RED_K> chosen{};
    generateRedDraws(0, 0, chosen);
    if (static_cast<long long>(redDraws.size()) != RED_TOTAL ||
        OUTCOME_TOTAL != 17721088) {
        throw runtime_error("SSQ outcome universe size mismatch");
    }
}

vector<Ticket> readPortfolio(istream& input) {
    int count = 0;
    if (!(input >> count) || count <= 0 || count > 20000) {
        throw runtime_error("Input must start with a positive ticket count");
    }
    vector<Ticket> tickets;
    tickets.reserve(count);
    for (int row = 0; row < count; ++row) {
        array<int, RED_K> red{};
        for (int& value : red) {
            if (!(input >> value) || value < 1 || value > RED_N) {
                throw runtime_error("Invalid red-zone number");
            }
        }
        int blue = 0;
        if (!(input >> blue) || blue < 1 || blue > BLUE_N) {
            throw runtime_error("Invalid blue-zone number");
        }
        sort(red.begin(), red.end());
        if (adjacent_find(red.begin(), red.end()) != red.end()) {
            throw runtime_error("Repeated red-zone number in a ticket");
        }
        uint64_t mask = 0;
        for (int value : red) mask |= (1ULL << value);
        tickets.push_back({mask, blue - 1});
    }
    return tickets;
}

// Exact union coverage for standard SSQ tiers:
// 1:6+1; 2:6+0; 3:5+1; 4:5+0 or 4+1;
// 5:4+0 or 3+1; 6:any blue hit.
// During the special rule window, a ticket with >=3 red hits also wins 福运奖.
// The special rule is enabled only when the official jackpot condition is active.
CoverageAudit exactCoverage(const vector<Ticket>& tickets, bool specialFuyun) {
    CoverageAudit audit{};
    uint16_t allBlueMask = 0;
    for (const Ticket& ticket : tickets) allBlueMask |= static_cast<uint16_t>(1U << ticket.blue);

    for (uint64_t drawRed : redDraws) {
        uint16_t blue6 = 0, blue5 = 0, blue4 = 0, blue3 = 0;
        bool has6 = false, has5 = false, has4 = false, has3 = false;
        for (const Ticket& ticket : tickets) {
            const int hits = __builtin_popcountll(drawRed & ticket.redMask);
            const uint16_t bit = static_cast<uint16_t>(1U << ticket.blue);
            if (hits >= 6) { blue6 |= bit; has6 = true; }
            if (hits >= 5) { blue5 |= bit; has5 = true; }
            if (hits >= 4) { blue4 |= bit; has4 = true; }
            if (hits >= 3) { blue3 |= bit; has3 = true; }
        }
        audit.standardTiers[0] += popcount16(blue6);
        audit.standardTiers[1] += has6 ? BLUE_N : 0;
        audit.standardTiers[2] += has6 ? BLUE_N : popcount16(blue5);
        audit.standardTiers[3] += has5 ? BLUE_N : popcount16(blue4);
        audit.standardTiers[4] += has4 ? BLUE_N : popcount16(blue3);
        // Any prize includes higher-tier wins even when the blue number misses:
        // 4+0 is fifth, 5+0 is fourth, and 6+0 is second.
        audit.standardTiers[5] += has4 ? BLUE_N : popcount16(allBlueMask);
        // During the 福运 special window, 3+0 also covers all blue outcomes.
        audit.anyPrizeIncludingFuyun += ((specialFuyun && has3) || has4)
            ? BLUE_N : popcount16(allBlueMask);
    }
    return audit;
}

void printCoverage(const vector<Ticket>& tickets, bool specialFuyun) {
    const auto audit = exactCoverage(tickets, specialFuyun);
    cout << "Tickets: " << tickets.size() << "\n";
    cout << "Complete outcome space: " << OUTCOME_TOTAL << "\n";
    for (int tier = 0; tier < 6; ++tier) {
        const double pct = 100.0 * audit.standardTiers[tier] / OUTCOME_TOTAL;
        const double odds = audit.standardTiers[tier] == 0
            ? 0.0 : static_cast<double>(OUTCOME_TOTAL) / audit.standardTiers[tier];
        cout << "At least standard prize " << (tier + 1) << ": "
             << audit.standardTiers[tier] << "/" << OUTCOME_TOTAL
             << " (" << fixed << setprecision(8) << pct << "%)";
        if (odds > 0) cout << ", 1 in " << setprecision(2) << odds;
        cout << "\n";
    }
    if (specialFuyun) {
        const double pct = 100.0 * audit.anyPrizeIncludingFuyun / OUTCOME_TOTAL;
        cout << "Any prize including 福运奖: " << audit.anyPrizeIncludingFuyun
             << "/" << OUTCOME_TOTAL << " (" << fixed << setprecision(8) << pct << "%)\n";
    }
    cout << "Exact second-prize outcomes (excluding first): "
         << (audit.standardTiers[1] - audit.standardTiers[0]) << "\n";
    unordered_set<uint64_t> uniqueReds;
    unordered_set<string> uniqueTickets;
    for (const Ticket& ticket : tickets) {
        uniqueReds.insert(ticket.redMask);
        uniqueTickets.insert(to_string(ticket.redMask) + ":" + to_string(ticket.blue));
    }
    cout << "Unique red combinations: " << uniqueReds.size() << "\n";
    cout << "Unique complete tickets: " << uniqueTickets.size() << "\n";
    cout << "Distinct blue numbers: " << popcount16([&] {
        uint16_t mask = 0;
        for (const Ticket& ticket : tickets) mask |= static_cast<uint16_t>(1U << ticket.blue);
        return mask;
    }()) << "\n";
}

void selfTest() {
    if (redDraws.size() != RED_TOTAL || OUTCOME_TOTAL != 17721088) {
        throw runtime_error("SSQ outcome-space self-test failed");
    }
    uint64_t redMask = 0;
    for (int value = 1; value <= 6; ++value) redMask |= (1ULL << value);
    const vector<Ticket> one{{redMask, 0}};
    const auto standard = exactCoverage(one, false);
    const array<long long, 6> expected{1, 16, 178, 7873, 145348, 1188988};
    if (standard.standardTiers != expected ||
        standard.anyPrizeIncludingFuyun != standard.standardTiers[5]) {
        throw runtime_error("SSQ standard prize-tier self-test failed");
    }
    const auto special = exactCoverage(one, true);
    if (special.anyPrizeIncludingFuyun != 2066488) {
        throw runtime_error("SSQ 福运奖 exact coverage self-test failed");
    }
    cout << "SELF_TEST_OK red=1107568 blue=16 total=17721088 special_fuyun=verified\n";
}
} // namespace

int main(int argc, char** argv) {
    try {
        initializeUniverse();
        bool specialFuyun = false;
        bool selfTestMode = false;
        for (int i = 1; i < argc; ++i) {
            const string arg = argv[i];
            if (arg == "--self-test") selfTestMode = true;
            else if (arg == "--special-fuyun") specialFuyun = true;
            else if (arg == "--help") {
                cout << "Usage: coverage_exact_ssq [--self-test] [--special-fuyun] < portfolio.txt\n"
                     << "Input: N, then N rows of six red numbers and one blue number.\n"
                     << "--special-fuyun enables the additional 福运奖 coverage when officially active.\n";
                return 0;
            } else {
                throw runtime_error("Unknown argument: " + arg);
            }
        }
        if (selfTestMode) {
            selfTest();
            return 0;
        }
        printCoverage(readPortfolio(cin), specialFuyun);
        return 0;
    } catch (const exception& error) {
        cerr << "ERROR: " << error.what() << "\n";
        return 2;
    }
}
