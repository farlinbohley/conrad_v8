#pragma once
#include <stdint.h>
#include <stddef.h>

namespace field {
namespace packed {
struct Member {
  uint32_t offset;
  uint16_t rounds;
  float base;
  float weight;
  bool classifier;
};
struct Head {
  uint8_t begin,end;
  double threshold,review;
  const char* name;
};
struct Site {
  char code[16];
  char name[64];
  double history[10];  // lat, lon, log_n, level, rate, 3 medians, spread, last_age
  float seasonal[12][5];
};
extern const uint8_t forest[];
constexpr int headCount=18;
extern const Head heads[headCount];
extern const Member parts[];
extern const Site sites[];
extern const size_t siteCount;
extern const char* const buildId;
}
}
