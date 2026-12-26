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

// Exact union coverage for the six standard SSQ prize tiers:
// 1:6+1; 2:6+0; 3:5+1; 4:5+0 or 4+1;
// 5:4+0 or 3+1; 6:any blue hit.
// Special promotional awards are excluded unless separately versioned.
array<long long, 6> exactCoverage(const vector<Ticket>& tickets) {
    array<long long, 6> covered{};
    uint16_t allBlueMask = 0;
    for (const Ticket& ticket : tickets) allBlueMask |= static_cast<uint16_t>(1U << ticket.blue);

    for (uint64_t drawRed : redDraws) {
        uint16_t blue6 = 0, blue5 = 0, blue4 = 0, blue3 = 0;
        bool has6 = false, has5 = false, has4 = false;
        for (const Ticket& ticket : tickets) {
            const int hits = __builtin_popcountll(drawRed & ticket.redMask);
            const uint16_t bit = static_cast<uint16_t>(1U << ticket.blue);
            if (hits >= 6) { blue6 |= bit; has6 = true; }
            if (hits >= 5) { blue5 |= bit; has5 = true; }
            if (hits >= 4) { blue4 |= bit; has4 = true; }
            if (hits >= 3) blue3 |= bit;
        }
        covered[0] += popcount16(blue6);
        covered[1] += has6 ? BLUE_N : 0;
        covered[2] += has6 ? BLUE_N : popcount16(blue5);
        covered[3] += has5 ? BLUE_N : popcount16(blue4);
        covered[4] += has4 ? BLUE_N : popcount16(blue3);
        covered[5] += popcount16(allBlueMask);
    }
    return covered;
}

void printCoverage(const vector<Ticket>& tickets) {
    const auto coverage = exactCoverage(tickets);
    cout << "Tickets: " << tickets.size() << "\n";
    cout << "Complete outcome space: " << OUTCOME_TOTAL << "\n";
    for (int tier = 0; tier < 6; ++tier) {
        const double pct = 100.0 * coverage[tier] / OUTCOME_TOTAL;
        const double odds = coverage[tier] == 0
            ? 0.0 : static_cast<double>(OUTCOME_TOTAL) / coverage[tier];
        cout << "At least prize " << (tier + 1) << ": "
             << coverage[tier] << "/" << OUTCOME_TOTAL
             << " (" << fixed << setprecision(8) << pct << "%)";
        if (odds > 0) cout << ", 1 in " << setprecision(2) << odds;
        cout << "\n";
    }
    cout << "Exact second-prize outcomes (excluding first): "
         << (coverage[1] - coverage[0]) << "\n";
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
    const auto c = exactCoverage(one);
    const array<long long, 6> expected{1, 16, 178, 7857, 142740, 1107568};
    if (c != expected) {
        cerr << "ACTUAL";
        for (long long value : c) cerr << " " << value;
        cerr << "\n";
        throw runtime_error("SSQ prize-tier self-test failed");
    }
    cout << "SELF_TEST_OK red=1107568 blue=16 total=17721088\n";
}
} // namespace

int main(int argc, char** argv) {
    try {
        initializeUniverse();
        if (argc > 1 && string(argv[1]) == "--self-test") {
            selfTest();
            return 0;
        }
        if (argc > 1 && string(argv[1]) == "--help") {
            cout << "Usage: coverage_exact_ssq [--self-test] < portfolio.txt\n"
                 << "Input: N, then N rows of six red numbers and one blue number.\n";
            return 0;
        }
        printCoverage(readPortfolio(cin));
        return 0;
    } catch (const exception& error) {
        cerr << "ERROR: " << error.what() << "\n";
        return 2;
    }
}
