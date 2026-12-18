#pragma once
#include <stdint.h>
namespace field {
struct Glyph {uint32_t pos;int8_t advance,left,top,width,height;};
extern const Glyph letters[];
extern const uint8_t ink[];
enum Font:int {Note, Body, Bold, Title, Headline, Large, Figure, Number};
}
