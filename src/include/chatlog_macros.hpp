#pragma once

#include "duckdb.hpp"

namespace duckdb {

//! Register the reader's SQL table macros.
void RegisterChatlogMacros(ExtensionLoader &loader);

//! Register quackie_stack_agy_pair_steps, the agy result pairing (src/agy_pair.cpp).
void RegisterAgyPair(ExtensionLoader &loader);

} // namespace duckdb
