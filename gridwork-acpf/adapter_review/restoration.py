"""Reference-conditioned restoration of reported AC fields using unchanged source constraints."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from itertools import combinations
import math
import sys


@dataclass(frozen=True)
class Edit:
    key: str
    index: int
    component: int | None
    location: str
    quantity: str
    unit: str
    candidate: float
    reference: float
    normalized_difference: float

    def set_value(self, state, value):
        if self.component is None:
            state[self.key][self.index] = value
        else:
            state[self.key][self.index][self.component] = value

    def evidence(self):
        return {"location": self.location, "quantity": self.quantity, "unit": self.unit,
                "candidate": self.candidate, "reference": self.reference,
                "normalized_difference": self.normalized_difference}


def differences(row, tolerance):
    """Yield independent scalar channels after source-ID alignment."""
    case, candidate, reference = row["case"], row["solution"], row["reference"]
    base = float(case["baseMVA"])
    ci = {n:i for i,n in enumerate(candidate["bus_ids"])}
    ri = {n:i for i,n in enumerate(reference["bus_ids"])}

    def compare(key, i, j, component, location, quantity, unit, scale):
        a, b = candidate[key][i], reference[key][j]
        if component is not None:
            a, b = a[component], b[component]
        delta = math.remainder(a - b, 360.0) if key == "va_deg" else a - b
        normalized = abs(delta) / scale
        floor = 64 * sys.float_info.epsilon * max(1.0, abs(a)/scale, abs(b)/scale)
        if normalized > max(tolerance*0.001, floor):
            yield Edit(key, i, component, location, quantity, unit, a, b, normalized)

    for bus in case["bus"]:
        n = int(bus[0])
        i, j, location = ci[n], ri[n], f"bus:{n}"
        if bus[1] != 4:
            yield from compare("vm_pu",i,j,None,location,"vm_pu","pu",1.0)
            yield from compare("va_deg",i,j,None,location,"va_deg","deg",180/math.pi)
        for component, (quantity,unit) in enumerate((("p_mw","MW"),("q_mvar","MVAr"))):
            yield from compare("generation_by_bus_mva",i,j,component,location,quantity,unit,base)
    for i in range(len(case["branch"])):
        for end in ("from","to"):
            for component, (quantity,unit) in enumerate((("p_mw","MW"),("q_mvar","MVAr"))):
                yield from compare("branch_"+end+"_mva",i,i,component,
                                   f"branch:{i+1}:{end}",quantity,unit,base)


def explain(row, tolerance, limit, assess, case_digest, candidate_verdict=None):
    """Search for minimum-cardinality restorations, never altering the original decision."""
    if isinstance(limit,bool) or not isinstance(limit,int) or not 1 <= limit <= 24:
        raise ValueError("max-fields must be an integer from 1 through 24")
    original = candidate_verdict if candidate_verdict is not None else assess(row)
    out = {"schema":"adapter-explanation/v1","decision":original["decision"],
           "primary_witness":original.get("witness"), "original_reason":original.get("reason"),
           "reference_decision":None, "case_sha256":case_digest, "profile":row.get("profile"),
           "tolerance":tolerance, "maximum_fields":limit, "eligible_fields":None,
           "families":{}, "restoration_evaluations":0, "minimum_cardinality":None,
           "repair_sets":[], "implementation_cause":"unestablished"}
    def finish(status, reason):
        out.update(status=status, reason=reason)
        return out

    if out["decision"] == "accepted":
        return finish("already_accepted","The original state satisfies the checks; no restoration is indicated")
    if out["decision"] != "inconsistent":
        return finish("candidate_indeterminate","The source checker cannot grade the original state")
    if not isinstance(row.get("reference"),dict):
        return finish("reference_unavailable",row.get("reference_error") or "A supplied reference state is required")
    if row.get("reference_case_sha256") != case_digest:
        return finish("reference_unavailable","The supplied reference lacks a matching source-case digest")
    if row.get("reference_profile",row.get("profile")) != row.get("profile"):
        return finish("reference_unavailable","The reference declares a different control profile")
    ref = assess({**row,"solution":row["reference"]})
    out["reference_decision"] = ref["decision"]
    if ref["decision"] != "accepted":
        return finish("reference_unavailable","The reference does not pass the same source and profile checks")

    edits = list(differences(row,tolerance))
    counts = Counter(e.key for e in edits)
    out.update(eligible_fields=len(edits), families=dict(sorted(counts.items())))
    if len(edits) > limit:
        return finish("search_budget","Too many differing scalar fields for the bounded complete search")
    work_state = deepcopy(row["solution"])
    work = {**row, "solution":work_state}
    for size in (1,2):
        for trial in combinations(edits,size):
            for e in trial:
                e.set_value(work_state,e.reference)
            try:
                admitted = assess(work)["decision"] == "accepted"
                out["restoration_evaluations"] += 1
                if admitted:
                    out["repair_sets"].append({"fields":[e.evidence() for e in trial]})
            finally:
                for e in trial:
                    e.set_value(work_state,e.candidate)
        if out["repair_sets"]:
            out["minimum_cardinality"] = size
            if len(out["repair_sets"]) > 1:
                return finish("ambiguous_restorations","Multiple equally small reference substitutions restore admission")
            return finish("single_restoration" if size==1 else "joint_restoration",
                          "One minimum field set restored admission within the tested reference-based search")
    return finish("no_restoration","No one- or two-field reference substitution restored admission")
