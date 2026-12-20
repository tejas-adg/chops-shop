#include "release.hpp"

#include <cmath>
#include <set>

using namespace chops::corner;
using release::check;

namespace {
using Row = std::vector<std::string>;

template<class Test>
void read_rows(const std::string& path, std::size_t columns, std::size_t total, Test test) {
    std::ifstream file(path);
    std::string line;
    check(bool(std::getline(file, line)), "missing matrix file");
    std::size_t rows = 0;
    while (std::getline(file, line)) {
        Row cells;
        std::istringstream in(line);
        std::string value;
        while (std::getline(in, value, '\t')) {
            check(!value.empty(), "empty matrix cell");
            cells.push_back(value);
        }
        check(cells.size() == columns, "wrong column count");
        test(cells);
        ++rows;
    }
    check(rows == total, "matrix incomplete");
}

void pose(const Frame& frame, std::string_view key) {
    if (key == "quiet / sit") {
        check(frame.pose == "sit" && frame.detail == "interlude: quiet", "wrong interlude");
        return;
    }
    auto split = key.find(" / ");
    check(split != key.npos, "malformed beat");
    const auto fields = key.substr(split + 3);
    split = fields.find(" / ");
    const auto description = split == fields.npos ? std::string_view{} : fields.substr(split + 3);
    check(frame.pose == fields.substr(0, split) && frame.detail == description,
          "unexpected beat for " + std::string(key));
}

int route_id(const std::string& name) {
    if (name == "nap") return nap;
    check(name.size() == 4 && name[0] == 'r', "unknown witness");
    return std::stoi(name.substr(1));
}

Scene forced(int id) {
    return Scene(scenario(id == nap ? "nap" : std::to_string(id), 42).value());
}

void edges(const std::string& path) {
    int timed = 0, choices = 0, joins = 0;
    std::set<std::string> names;
    std::set<std::pair<std::string, std::string>> pairs;
    read_rows(path, 11, 503, [&](const Row& c) {
        if (c[0] == "join") {
            check(c[7].find("ambient-") == 0, "missing ambient witness");
            Scene scene(scenario("ambient", std::stoul(c[7].substr(8))).value());
            pose(scene.at(0), c[2]);
            ++joins;
            return;
        }
        if (c[0] != "choose" && c[0] != "beat ends") return;
        check(pairs.emplace(c[1], c[2]).second, "duplicate edge");
        auto scene = forced(route_id(c[7]));
        const auto start = std::stoll(c[9]), end = std::stoll(c[10]);
        if (c[0] == "beat ends") {
            check(end > start, "invalid beat times");
            names.insert(c[1]);
            pose(scene.at(start / 1e6), c[1]);
            pose(scene.at((end - 1) / 1e6), c[1]);
        }
        const auto after = scene.at(end / 1e6);
        if (c[2] == "scheduler") check(scene.routes_started() == 2, "missing route handoff");
        else pose(after, c[2]);
        if (c[0] == "choose") ++choices;
        else ++timed;
    });
    check(timed == 460 && choices == 7 && names.size() == 191 && joins == 24, "missing beat or join");
}

void routes(const std::string& folder) {
    std::array<std::string, route_count + 1> activity;
    std::set<std::array<std::string, 3>> paths;
    read_rows(folder + "routes.tsv", 9, 901, [&](const Row& c) {
        const auto id = route_id(c[0]);
        check(activity.at(id).empty() && paths.insert({c[1],c[2],c[3]}).second, "duplicate route");
        activity[id] = c[2];
        auto direct = forced(id);
        const auto end = std::stod(c[5]);
        direct.at(end - .000002);
        check(direct.route() == id && direct.routes_started() == 1, "early route handoff");
        direct.at(end + .000002);
        check(direct.routes_started() == 2, "late route handoff");
        Scene live(scenario("scheduled", std::stoul(c[6])).value());
        live.at(std::stoll(c[8]) / 1e6);
        check(live.route() == id && live.routes_started() == std::stoul(c[7]), "bad route witness");
    });
    std::set<std::pair<std::string, std::string>> pairs;
    read_rows(folder + "successors.tsv", 6, 650, [&](const Row& c) {
        check(c[0] != c[1] && pairs.emplace(c[0], c[1]).second, "duplicate or repeated activity");
        Scene live(scenario("scheduled", std::stoul(c[3])).value());
        const auto us = std::stoll(c[5]);
        live.at((us - 1) / 1e6);
        check(activity.at(live.route()) == c[0], "incorrect predecessor");
        live.at(us / 1e6);
        check(activity.at(live.route()) == c[1] && live.routes_started() == std::stoul(c[4]),
              "incorrect successor");
    });
}
} // namespace

int main(int argc, char** argv) try {
    check(argc == 2, "expected matrix directory");
    const std::string folder = std::string(argv[1]) + "/";
    edges(folder + "animation-state-matrix.tsv");
    routes(folder);
    std::cout << "460 timed edges, 7 choices, 24 joins, 901 route witnesses and 650 activity pairs matched\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
