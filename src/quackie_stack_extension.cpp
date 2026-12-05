#define DUCKDB_EXTENSION_MAIN

#include "quackie_stack_extension.hpp"
#include "chatlog_macros.hpp"
#include "duckdb.hpp"

namespace duckdb {

static void LoadInternal(ExtensionLoader &loader) {
	RegisterAgyPair(loader);
	RegisterChatlogMacros(loader);
}

void QuackieStackExtension::Load(ExtensionLoader &loader) {
	LoadInternal(loader);
}
std::string QuackieStackExtension::Name() {
	return "quackie_stack";
}

std::string QuackieStackExtension::Version() const {
#ifdef EXT_VERSION_QUACKIE_STACK
	return EXT_VERSION_QUACKIE_STACK;
#else
	return "";
#endif
}

} // namespace duckdb

extern "C" {

DUCKDB_CPP_EXTENSION_ENTRY(quackie_stack, loader) {
	duckdb::LoadInternal(loader);
}
}
