"""Reads one JSON line {contractYaml, username, password} on stdin, runs `datacontract test` on server "ds",
writes one JSON line {"type":"result","data":{passed, checks:[{name,result,reason}]}} or {"type":"error",...}.
pgvector columns (vector(N), halfvec(N)) lose their type keys first: datacontract-cli does not know them."""
import json
import os
import re
import sys

import yaml

VECTOR = re.compile(r"^(vector|halfvec)\s*\(\s*\d+\s*\)$", re.I)


def without_vector_types(text):
    doc = yaml.safe_load(text)
    for table in (doc or {}).get("schema") or []:
        for prop in table.get("properties") or []:
            if isinstance(prop.get("physicalType"), str) and VECTOR.match(prop["physicalType"].strip()):
                for key in ("physicalType", "logicalType", "logicalTypeOptions"):
                    prop.pop(key, None)
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)


def emit(obj):
    print(json.dumps(obj), flush=True)


def main():
    msg = json.loads(sys.stdin.readline())
    os.environ["DATACONTRACT_POSTGRES_USERNAME"] = msg["username"]
    os.environ["DATACONTRACT_POSTGRES_PASSWORD"] = msg["password"]
    try:
        from datacontract.data_contract import DataContract
        run = DataContract(data_contract_str=without_vector_types(msg["contractYaml"]), server="ds").test()
    except Exception as e:  # reported, never raised: the caller reads the line
        emit({"type": "error", "code": "CONTRACT_INVALID", "message": str(e).replace(msg["password"], "***")})
        return
    value = lambda x: str(getattr(x, "value", x)).lower()
    checks = [{"name": c.name, "result": value(c.result), "reason": getattr(c, "reason", None)} for c in (run.checks or [])]
    passed = value(run.result) == "passed" and not any(c["result"] in ("failed", "error") for c in checks)
    emit({"type": "result", "data": {"passed": passed, "checks": checks}})


if __name__ == "__main__":
    main()
