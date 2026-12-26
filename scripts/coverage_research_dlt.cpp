#include <bits/stdc++.h>
using namespace std;

// Exact DLT any-prize coverage under the app's 2026 rule:
// 2 back hits, or 1 back + >=2 front, or 0 back + >=3 front.
// Enumerates all 324,632 front draws x 66 back draws for each portfolio.

struct Ticket { uint64_t front; int back; };
vector<uint64_t> fronts;
vector<pair<int,int>> backs;
constexpr int FRONT_COUNT = 324632;
constexpr int WORDS = (FRONT_COUNT + 63) / 64;

uint64_t makeMask(const array<int,5>& values) {
    uint64_t mask = 0;
    for (int value : values) mask |= 1ULL << value;
    return mask;
}
void generateFronts(int start, int depth, array<int,5>& values) {
    if (depth == 5) { fronts.push_back(makeMask(values)); return; }
    for (int value = start; value < 35 - (5 - depth) + 1; ++value) {
        values[depth] = value;
        generateFronts(value + 1, depth + 1, values);
    }
}

// Greedy simple graph: choose unused back pairs with the lowest current endpoint degrees.
vector<int> balancedEdges(int count, mt19937_64& rng) {
    vector<int> degree(12, 0), selected;
    set<int> used;
    for (int step = 0; step < count; ++step) {
        int best = -1;
        double bestScore = 1e9;
        for (int edge = 0; edge < 66; ++edge) {
            if (used.count(edge)) continue;
            int a = backs[edge].first, b = backs[edge].second;
            double score = max(degree[a], degree[b]) * 100.0
                         + (degree[a] + degree[b])
                         + static_cast<double>(rng() % 1000) / 100000.0;
            if (score < bestScore) { bestScore = score; best = edge; }
        }
        if (best < 0) break;
        used.insert(best);
        selected.push_back(best);
        ++degree[backs[best].first];
        ++degree[backs[best].second];
    }
    return selected;
}

long long exactAnyPrizeCoverage(const vector<Ticket>& tickets) {
    vector<vector<uint64_t>> covered(66, vector<uint64_t>(WORDS, 0));
    vector<char> full(66, 0);
    for (const auto& ticket : tickets) {
        vector<uint64_t> atLeastTwo(WORDS, 0), atLeastThree(WORDS, 0);
        for (int i = 0; i < FRONT_COUNT; ++i) {
            int hits = __builtin_popcountll(ticket.front & fronts[i]);
            if (hits >= 2) atLeastTwo[i >> 6] |= 1ULL << (i & 63);
            if (hits >= 3) atLeastThree[i >> 6] |= 1ULL << (i & 63);
        }
        for (int drawBack = 0; drawBack < 66; ++drawBack) {
            int a = backs[drawBack].first, b = backs[drawBack].second;
            int hits = ((ticket.back >> a) & 1) + ((ticket.back >> b) & 1);
            if (hits == 2) { full[drawBack] = 1; continue; }
            if (full[drawBack]) continue;
            const auto& source = hits == 1 ? atLeastTwo : atLeastThree;
            auto& target = covered[drawBack];
            for (int word = 0; word < WORDS; ++word) target[word] |= source[word];
        }
    }
    long long total = 0;
    for (int drawBack = 0; drawBack < 66; ++drawBack) {
        if (full[drawBack]) { total += FRONT_COUNT; continue; }
        for (uint64_t word : covered[drawBack]) total += __builtin_popcountll(word);
    }
    return total;
}

int main() {
    array<int,5> values{};
    generateFronts(0, 0, values);
    for (int a = 0; a < 12; ++a)
        for (int b = a + 1; b < 12; ++b) backs.push_back({a,b});

    mt19937_64 rng(20261226);
    vector<int> frontIndices(fronts.size());
    iota(frontIndices.begin(), frontIndices.end(), 0);

    for (int count : {5,10,20,30}) {
        vector<double> randomScores, balancedScores;
        int wins = 0;
        for (int seed = 0; seed < 100; ++seed) {
            shuffle(frontIndices.begin(), frontIndices.end(), rng);
            vector<int> chosenFronts(frontIndices.begin(), frontIndices.begin() + count);
            vector<Ticket> randomTickets, balancedTickets;
            for (int i = 0; i < count; ++i) {
                int pairIndex = static_cast<int>(rng() % 66);
                int mask = (1 << backs[pairIndex].first) | (1 << backs[pairIndex].second);
                randomTickets.push_back({fronts[chosenFronts[i]], mask});
            }
            vector<int> balanced = balancedEdges(count, rng);
            for (int i = 0; i < count; ++i) {
                int pairIndex = balanced[i];
                int mask = (1 << backs[pairIndex].first) | (1 << backs[pairIndex].second);
                balancedTickets.push_back({fronts[chosenFronts[i]], mask});
            }
            double randomRate = static_cast<double>(exactAnyPrizeCoverage(randomTickets))
                              / (FRONT_COUNT * 66.0);
            double balancedRate = static_cast<double>(exactAnyPrizeCoverage(balancedTickets))
                                / (FRONT_COUNT * 66.0);
            randomScores.push_back(randomRate);
            balancedScores.push_back(balancedRate);
            if (balancedRate > randomRate + 1e-12) ++wins;
        }
        double randomMean = accumulate(randomScores.begin(), randomScores.end(), 0.0) / 100.0;
        double balancedMean = accumulate(balancedScores.begin(), balancedScores.end(), 0.0) / 100.0;
        cout << count
             << " random=" << randomMean * 100.0
             << "% balanced=" << balancedMean * 100.0
             << "% diff_pp=" << (balancedMean - randomMean) * 100.0
             << " winRate=" << wins << "/100\n";
    }
}
