#pragma once

#include "duckdb.hpp"

namespace duckdb {

//! Register the reader's SQL table macros.
void RegisterChatlogMacros(ExtensionLoader &loader);

} // namespace duckdb
