#include "chatlog_macros.hpp"

#include "duckdb/common/string_util.hpp"
#include "duckdb/common/vector/flat_vector.hpp"
#include "duckdb/common/vector/unified_vector_format.hpp"
#include "duckdb/common/vector/vector_writer.hpp"
#include "duckdb/function/scalar_function.hpp"

// quackie_stack_agy_pair_steps: the agy result pairing of one file, from one struct per line
// (t, s, si, nc, nm; NULL for a line that is not a JSON object). It returns one struct per line
// (res, cid, tool) for a candidate line (a MODEL step that is not a planner step), else NULL. The rule
// is the one the SQL macro had (T14): a block is a planner step with calls, up to the next one or the
// next user step. In a block, call k's result is the first candidate after call k-1's result that is a
// GENERIC step or a typed step of call k's tool (lower(type); LIST_DIRECTORY = list_dir; CODE_ACTION =
// replace_file_content or write_to_file). A GENERIC step and a typed step that pairs each take the next
// call; a typed step that does not pair takes none. One pass over the lines: O(n).
//
// SQL NULL is kept where the macro had it: a NULL test makes the call count NULL, and from then on no
// candidate in the block takes a call (m + NULL is NULL in the macro's reduce).

namespace duckdb {

namespace {

// Three-valued logic, as SQL has it.
enum class Tri : uint8_t { F, T, N };

Tri TriAnd(Tri a, Tri b) {
	if (a == Tri::F || b == Tri::F) {
		return Tri::F;
	}
	return (a == Tri::N || b == Tri::N) ? Tri::N : Tri::T;
}

Tri TriOr(Tri a, Tri b) {
	if (a == Tri::T || b == Tri::T) {
		return Tri::T;
	}
	return (a == Tri::N || b == Tri::N) ? Tri::N : Tri::F;
}

// A VARCHAR that can be NULL.
struct Str {
	bool valid = false;
	string_t val;

	Tri Eq(const char *lit) const {
		if (!valid) {
			return Tri::N;
		}
		return val == string_t(lit) ? Tri::T : Tri::F;
	}
};

// Reads the fields of the input structs, whatever the vector types are.
struct StepReader {
	RecursiveUnifiedVectorFormat input;

	const UnifiedVectorFormat &List() const {
		return input.unified;
	}
	const RecursiveUnifiedVectorFormat &Struct() const {
		return input.children[0];
	}
	const RecursiveUnifiedVectorFormat &Field(idx_t f) const {
		return Struct().children[f];
	}

	// sidx: the struct's own index (after its selection vector); -1 when the struct is NULL.
	int64_t StructIndex(idx_t child_pos) const {
		auto &u = Struct().unified;
		auto idx = u.sel->get_index(child_pos);
		return u.validity.RowIsValid(idx) ? int64_t(idx) : -1;
	}

	Str GetStr(int64_t sidx, idx_t f) const {
		Str r;
		if (sidx < 0) {
			return r;
		}
		auto &u = Field(f).unified;
		auto idx = u.sel->get_index(idx_t(sidx));
		if (u.validity.RowIsValid(idx)) {
			r.valid = true;
			r.val = UnifiedVectorFormat::GetData<string_t>(u)[idx];
		}
		return r;
	}

	bool GetNc(int64_t sidx, int64_t &out) const {
		if (sidx < 0) {
			return false;
		}
		auto &u = Field(3).unified;
		auto idx = u.sel->get_index(idx_t(sidx));
		if (!u.validity.RowIsValid(idx)) {
			return false;
		}
		out = UnifiedVectorFormat::GetData<int64_t>(u)[idx];
		return true;
	}

	// The call names of a line: the list entry, or false when the list is NULL.
	bool GetNm(int64_t sidx, list_entry_t &out) const {
		if (sidx < 0) {
			return false;
		}
		auto &u = Field(4).unified;
		auto idx = u.sel->get_index(idx_t(sidx));
		if (!u.validity.RowIsValid(idx)) {
			return false;
		}
		out = UnifiedVectorFormat::GetData<list_entry_t>(u)[idx];
		return true;
	}

	// nm[pos] (0-based), NULL when out of range or NULL.
	Str GetName(const list_entry_t &nm, int64_t pos) const {
		Str r;
		if (pos < 0 || idx_t(pos) >= nm.length) {
			return r;
		}
		auto &u = Field(4).children[0].unified;
		auto idx = u.sel->get_index(nm.offset + idx_t(pos));
		if (u.validity.RowIsValid(idx)) {
			r.valid = true;
			r.val = UnifiedVectorFormat::GetData<string_t>(u)[idx];
		}
		return r;
	}
};

// One output line.
struct Pair {
	bool emit = false; // a MODEL step that is not a planner step
	Tri res = Tri::N;
	bool cand = false;
	bool has_k = false;
	int64_t k = 0;
	int64_t block_sidx = -1; // the struct index of the block's planner step
	bool block_has_nm = false;
	list_entry_t block_nm {0, 0};
};

void AgyPairStepsFunction(DataChunk &args, ExpressionState &state, Vector &result) {
	auto count = args.size();
	StepReader rd;
	Vector::RecursiveToUnifiedFormat(args.data[0], rd.input);
	auto lists = UnifiedVectorFormat::GetData<list_entry_t>(rd.List());

	auto writer = FlatVector::Writer<VectorListType<VectorStructType<bool, string_t, string_t>>>(result, count);
	vector<Pair> pairs;
	for (idx_t row = 0; row < count; row++) {
		auto lidx = rd.List().sel->get_index(row);
		if (!rd.List().validity.RowIsValid(lidx)) {
			writer.WriteNull();
			continue;
		}
		auto entry = lists[lidx];
		auto n = entry.length;
		pairs.assign(n, Pair());

		// The current block: its planner step (-1 for none yet), and the last user step.
		int64_t cur_pl = -1;
		int64_t last_ul = -1;
		int64_t pl_sidx = -1;
		bool pl_has_nm = false;
		list_entry_t pl_nm {0, 0};
		bool m_null = false;
		int64_t m = 0;

		for (idx_t i = 0; i < n; i++) {
			auto sidx = rd.StructIndex(entry.offset + i);
			auto t = rd.GetStr(sidx, 0);
			auto s = rd.GetStr(sidx, 1);
			int64_t nc = 0;
			bool nc_valid = rd.GetNc(sidx, nc);

			if (t.Eq("PLANNER_RESPONSE") == Tri::T && nc_valid && nc > 0) {
				cur_pl = int64_t(i);
				pl_sidx = sidx;
				pl_has_nm = rd.GetNm(sidx, pl_nm);
				m_null = false;
				m = 0;
			}
			if (t.Eq("USER_INPUT") == Tri::T) {
				last_ul = int64_t(i);
			}
			// s = 'MODEL' AND t IS DISTINCT FROM 'PLANNER_RESPONSE'
			bool model_np = s.Eq("MODEL") == Tri::T && t.Eq("PLANNER_RESPONSE") != Tri::T;
			if (!model_np) {
				continue;
			}
			auto &p = pairs[i];
			p.emit = true;
			auto generic = t.Eq("GENERIC");
			p.res = generic;
			if (cur_pl < 0 || last_ul > cur_pl) {
				continue;
			}
			p.cand = true;
			p.block_sidx = pl_sidx;
			p.block_has_nm = pl_has_nm;
			p.block_nm = pl_nm;

			// ok = m < len(nm) AND (GENERIC OR lower(t) = nm[m+1] OR LIST_DIRECTORY/list_dir OR CODE_ACTION/...)
			Tri ok;
			Str name;
			if (m_null || !pl_has_nm) {
				ok = Tri::N;
			} else {
				ok = idx_t(m) < pl_nm.length ? Tri::T : Tri::F;
				name = rd.GetName(pl_nm, m);
			}
			Tri lower_eq = Tri::N;
			if (t.valid && name.valid) {
				// ASCII-only on purpose: agy step types are ASCII enum names (SQL lower is Unicode).
				lower_eq = StringUtil::Lower(t.val.GetString()) == name.val.GetString() ? Tri::T : Tri::F;
			}
			Tri code_name = Tri::N;
			if (name.valid) {
				code_name =
				    (name.Eq("replace_file_content") == Tri::T || name.Eq("write_to_file") == Tri::T) ? Tri::T : Tri::F;
			}
			Tri b = TriOr(TriOr(generic, lower_eq), TriOr(TriAnd(t.Eq("LIST_DIRECTORY"), name.Eq("list_dir")),
			                                              TriAnd(t.Eq("CODE_ACTION"), code_name)));
			ok = TriAnd(ok, b);
			if (ok == Tri::T) {
				p.has_k = true;
				p.k = m;
				m++;
			} else if (ok == Tri::N) {
				m_null = true;
			}
			// res = t = 'GENERIC' OR (a candidate that took a call)
			p.res = TriOr(generic, p.has_k ? Tri::T : Tri::F);
		}

		// WriteList yields the same child writer once per slot: write the slots in order.
		idx_t j = 0;
		for (auto &child : writer.WriteList(n)) {
			auto &p = pairs[j++];
			if (!p.emit) {
				child.WriteNull();
				continue;
			}
			child.WriteValue([&](auto &res_w, auto &cid_w, auto &tool_w) {
				if (p.res == Tri::N) {
					res_w.WriteNull();
				} else {
					res_w.WriteValue(p.res == Tri::T);
				}
				// cid = <step_index of the block's planner step>.<k>; tool = nm[k]
				auto si = rd.GetStr(p.block_sidx, 2);
				if (p.cand && p.has_k && si.valid) {
					cid_w.WriteValue(string_t(si.val.GetString() + "." + std::to_string(p.k)));
				} else {
					cid_w.WriteNull();
				}
				auto tool = p.cand && p.has_k && p.block_has_nm ? rd.GetName(p.block_nm, p.k) : Str();
				if (tool.valid) {
					tool_w.WriteValue(tool.val);
				} else {
					tool_w.WriteNull();
				}
			});
		}
	}
}

} // namespace

void RegisterAgyPair(ExtensionLoader &loader) {
	auto nm = LogicalType::LIST(LogicalType::VARCHAR);
	child_list_t<LogicalType> step = {{"t", LogicalType::VARCHAR},
	                                  {"s", LogicalType::VARCHAR},
	                                  {"si", LogicalType::VARCHAR},
	                                  {"nc", LogicalType::BIGINT},
	                                  {"nm", nm}};
	child_list_t<LogicalType> pair = {
	    {"res", LogicalType::BOOLEAN}, {"cid", LogicalType::VARCHAR}, {"tool", LogicalType::VARCHAR}};
	ScalarFunction fun("quackie_stack_agy_pair_steps", {LogicalType::LIST(LogicalType::STRUCT(step))},
	                   LogicalType::LIST(LogicalType::STRUCT(pair)), AgyPairStepsFunction);
	loader.RegisterFunction(fun);
}

} // namespace duckdb
