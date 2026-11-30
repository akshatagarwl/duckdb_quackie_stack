#define DUCKDB_EXTENSION_MAIN

#include "chatlog_extension.hpp"
#include "chatlog_macros.hpp"
#include "duckdb.hpp"

namespace duckdb {

static void LoadInternal(ExtensionLoader &loader) {
	RegisterChatlogMacros(loader);
}

void ChatlogExtension::Load(ExtensionLoader &loader) {
	LoadInternal(loader);
}
std::string ChatlogExtension::Name() {
	return "chatlog";
}

std::string ChatlogExtension::Version() const {
#ifdef EXT_VERSION_CHATLOG
	return EXT_VERSION_CHATLOG;
#else
	return "";
#endif
}

} // namespace duckdb

extern "C" {

DUCKDB_CPP_EXTENSION_ENTRY(chatlog, loader) {
	duckdb::LoadInternal(loader);
}
}
