#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <set>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

using namespace std;

namespace {
constexpr int FRONT_N = 35;
constexpr int FRONT_K = 5;
constexpr int BACK_N = 12;
constexpr int BACK_K = 2;
constexpr long long FRONT_TOTAL = 324632;
constexpr long long BACK_TOTAL = 66;
constexpr long long OUTCOME_TOTAL = FRONT_TOTAL * BACK_TOTAL;

struct Ticket {
    uint64_t frontMask = 0;
    int backPair = -1;
};

vector<uint64_t> frontDraws;
vector<pair<int, int>> backDraws;
array<unsigned __int128, 66> backAtLeastOneMask{};
array<unsigned __int128, 66> backExactMask{};
unsigned __int128 allBackMask = 0;

long long popcount128(unsigned __int128 value) {
    return __builtin_popcountll(static_cast<uint64_t>(value))
         + __builtin_popcountll(static_cast<uint64_t>(value >> 64));
}

void generateFrontDraws(int start, int depth, array<int, FRONT_K>& chosen) {
    if (depth == FRONT_K) {
        uint64_t mask = 0;
        for (int value : chosen) mask |= (1ULL << (value + 1));
        frontDraws.push_back(mask);
        return;
    }
    const int last = FRONT_N - (FRONT_K - depth);
    for (int value = start; value <= last; ++value) {
        chosen[depth] = value;
        generateFrontDraws(value + 1, depth + 1, chosen);
    }
}

void initializeUniverse() {
    array<int, FRONT_K> chosen{};
    generateFrontDraws(0, 0, chosen);
    for (int a = 0; a < BACK_N; ++a) {
        for (int b = a + 1; b < BACK_N; ++b) backDraws.push_back({a, b});
    }
    if (static_cast<long long>(frontDraws.size()) != FRONT_TOTAL ||
        static_cast<long long>(backDraws.size()) != BACK_TOTAL) {
        throw runtime_error("Lottery outcome universe size mismatch");
    }
    allBackMask = (static_cast<unsigned __int128>(1) << BACK_TOTAL) - 1;
    for (int ticketPair = 0; ticketPair < BACK_TOTAL; ++ticketPair) {
        const auto [a, b] = backDraws[ticketPair];
        for (int drawPair = 0; drawPair < BACK_TOTAL; ++drawPair) {
            const auto [x, y] = backDraws[drawPair];
            if (a == x || a == y || b == x || b == y) {
                backAtLeastOneMask[ticketPair] |=
                    (static_cast<unsigned __int128>(1) << drawPair);
            }
            if (ticketPair == drawPair) {
                backExactMask[ticketPair] |=
                    (static_cast<unsigned __int128>(1) << drawPair);
            }
        }
    }
}

int findBackPair(int first, int second) {
    --first;
    --second;
    if (first > second) swap(first, second);
    if (first < 0 || second >= BACK_N || first == second) {
        throw runtime_error("Invalid back-zone pair");
    }
    for (int i = 0; i < BACK_TOTAL; ++i) {
        if (backDraws[i] == make_pair(first, second)) return i;
    }
    throw runtime_error("Back-zone pair not found");
}

vector<Ticket> readPortfolio(istream& input) {
    int count = 0;
    if (!(input >> count) || count <= 0 || count > 20000) {
        throw runtime_error("Input must start with a positive ticket count");
    }
    vector<Ticket> tickets;
    tickets.reserve(count);
    for (int row = 0; row < count; ++row) {
        array<int, FRONT_K> front{};
        for (int& value : front) {
            if (!(input >> value) || value < 1 || value > FRONT_N) {
                throw runtime_error("Invalid front-zone number");
            }
        }
        int backA = 0, backB = 0;
        if (!(input >> backA >> backB)) throw runtime_error("Missing back-zone pair");
        sort(front.begin(), front.end());
        if (adjacent_find(front.begin(), front.end()) != front.end()) {
            throw runtime_error("Repeated front-zone number in a ticket");
        }
        uint64_t frontMask = 0;
        for (int value : front) frontMask |= (1ULL << value);
        tickets.push_back({frontMask, findBackPair(backA, backB)});
    }
    return tickets;
}

// Returns the exact number of all possible draw outcomes covered by at least
// first, second, ..., seventh prize by the whole portfolio.
// Prize mapping follows the seven-tier DLT rules effective from issue 26014:
// 1:5+2; 2:5+1; 3:5+0 or 4+2; 4:4+1;
// 5:4+0 or 3+2; 6:3+1 or 2+2;
// 7:3+0, 2+1, 1+2, or 0+2.
array<long long, 7> exactCoverage(const vector<Ticket>& tickets) {
    array<long long, 7> covered{};
    for (uint64_t drawFront : frontDraws) {
        array<unsigned __int128, 7> masks{};
        for (const Ticket& ticket : tickets) {
            const int frontHits = __builtin_popcountll(drawFront & ticket.frontMask);
            if (frontHits >= 5) {
                masks[0] |= backExactMask[ticket.backPair];
                masks[1] |= backAtLeastOneMask[ticket.backPair];
                for (int tier = 2; tier < 7; ++tier) masks[tier] |= allBackMask;
            } else if (frontHits == 4) {
                masks[2] |= backExactMask[ticket.backPair];
                masks[3] |= backAtLeastOneMask[ticket.backPair];
                for (int tier = 4; tier < 7; ++tier) masks[tier] |= allBackMask;
            } else if (frontHits == 3) {
                masks[4] |= backExactMask[ticket.backPair];
                masks[5] |= backAtLeastOneMask[ticket.backPair];
                masks[6] |= allBackMask;
            } else if (frontHits == 2) {
                masks[5] |= backExactMask[ticket.backPair];
                masks[6] |= backAtLeastOneMask[ticket.backPair];
            } else {
                masks[6] |= backExactMask[ticket.backPair];
            }
        }
        for (int tier = 0; tier < 7; ++tier) covered[tier] += popcount128(masks[tier]);
    }
    return covered;
}

void printCoverage(const vector<Ticket>& tickets) {
    const auto coverage = exactCoverage(tickets);
    cout << "Tickets: " << tickets.size() << "\n";
    cout << "Complete outcome space: " << OUTCOME_TOTAL << "\n";
    for (int tier = 0; tier < 7; ++tier) {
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
    unordered_set<uint64_t> uniqueFronts;
    unordered_set<string> uniqueTickets;
    for (const Ticket& ticket : tickets) {
        uniqueFronts.insert(ticket.frontMask);
        uniqueTickets.insert(to_string(ticket.frontMask) + ":" + to_string(ticket.backPair));
    }
    cout << "Unique front combinations: " << uniqueFronts.size() << "\n";
    cout << "Unique complete tickets: " << uniqueTickets.size() << "\n";
}

void selfTest() {
    if (frontDraws.size() != 324632 || backDraws.size() != 66 ||
        OUTCOME_TOTAL != 21425712) {
        throw runtime_error("Outcome-space self-test failed");
    }
    // A single ticket can win first on one draw, second-or-better on 21,
    // and at least third on every back result when its five fronts are drawn.
    const uint64_t front = (1ULL << 1) | (1ULL << 2) | (1ULL << 3) |
                           (1ULL << 4) | (1ULL << 5);
    vector<Ticket> one{{front, findBackPair(1, 2)}};
    const auto c = exactCoverage(one);
    const array<long long, 7> expected{1, 21, 216, 3216, 14316, 141916, 1429197};
    if (c != expected) {
        cerr << "ACTUAL";
        for (long long value : c) cerr << " " << value;
        cerr << "\\n";
        throw runtime_error("Prize-tier coverage self-test failed");
    }
    cout << "SELF_TEST_OK front=324632 back=66 total=21425712\n";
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
            cout << "Usage: coverage_exact_dlt [--self-test] < portfolio.txt\n"
                 << "Input: N, then N rows of five front numbers and two back numbers.\n";
            return 0;
        }
        const vector<Ticket> portfolio = readPortfolio(cin);
        printCoverage(portfolio);
        return 0;
    } catch (const exception& error) {
        cerr << "ERROR: " << error.what() << "\n";
        return 2;
    }
}
