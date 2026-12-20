"""duet_work: 작업 폴더 도우미와 간이 JSON Schema 검사"""
import json

import pytest

import duet_work as dw


def test_new_folder_write_task_and_read(site):
    folder = dw.new_folder("job", "k1")
    dw.write_task(folder, {"a": 1}, "지시문", {"type": "object"}, source="본문")
    assert folder == site / ".duet_work" / "job" / "k1"
    assert dw.read_task(folder) == {"a": 1}
    prompt = (folder / "prompt.md").read_text(encoding="utf-8")
    assert prompt.startswith("지시문\n") and "result.json" in prompt and "skip.txt" in prompt
    assert json.loads((folder / "schema.json").read_text(encoding="utf-8")) == {"type": "object"}
    assert (folder / "source.txt").read_text(encoding="utf-8") == "본문"
    assert dw.folders("job") == [folder] and dw.jobs() == ["job"]


def test_write_task_without_source(site):
    folder = dw.new_folder("job", "k")
    dw.write_task(folder, {}, "p", {})
    assert not (folder / "source.txt").exists()


def test_folders_and_jobs_empty(site):
    assert dw.folders("none") == [] and dw.jobs() == []


def test_clear_removes_only_that_job(site):
    a, b = dw.new_folder("a", "1"), dw.new_folder("b", "1")
    dw.clear("a")
    dw.clear("missing")
    assert not a.exists() and b.exists()


def test_read_result_variants(site):
    folder = dw.new_folder("job", "k")
    with pytest.raises(RuntimeError, match="없음"):
        dw.read_result(folder)
    (folder / "result.json").write_text("{깨짐", encoding="utf-8")
    with pytest.raises(RuntimeError, match="JSON이 아님"):
        dw.read_result(folder)
    (folder / "result.json").write_text('[1, 2]', encoding="utf-8")
    assert dw.read_result(folder) == [1, 2]
    (folder / "skip.txt").write_text("  원문 없음 \n", encoding="utf-8")
    assert dw.read_result(folder) == dw.Skipped("원문 없음")
    (folder / "skip.txt").write_text("", encoding="utf-8")
    assert dw.read_result(folder) == dw.Skipped("이유 없음")


def test_to_json_schema_lowercases_nested_types():
    g = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"x": {"type": "STRING", "enum": ["a"]}},
                                     "required": ["x"]}}
    assert dw.to_json_schema(g) == {"type": "array", "items": {"type": "object", "properties": {
        "x": {"type": "string", "enum": ["a"]}}, "required": ["x"]}}


SCHEMA = {
    "type": "object",
    "required": ["title", "tags", "n"],
    "properties": {
        "title": {"type": "string", "maxLength": 5},
        "tags": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "string", "enum": ["a", "b"]}},
        "n": {"type": "integer"},
        "ok": {"type": "boolean"},
        "score": {"type": "number"},
    },
}


def test_validate_ok():
    assert dw.validate({"title": "hi", "tags": ["a"], "n": 3, "ok": True, "score": 1.5}, SCHEMA) == []


@pytest.mark.parametrize("data, needle", [
    ([], "$: object"),
    ({"tags": ["a"], "n": 1}, "$.title: 없음"),
    ({"title": "toolong", "tags": ["a"], "n": 1}, "5자 이하"),
    ({"title": "t", "tags": [], "n": 1}, "1개 이상"),
    ({"title": "t", "tags": ["a", "b", "a"], "n": 1}, "2개 이하"),
    ({"title": "t", "tags": ["z"], "n": 1}, "$.tags[0]: ['a', 'b'] 중 하나"),
    ({"title": "t", "tags": ["a"], "n": True}, "$.n: integer"),
    ({"title": "t", "tags": ["a"], "n": 1.5}, "$.n: integer"),
    ({"title": "t", "tags": ["a"], "n": 1, "score": "x"}, "$.score: number"),
])
def test_validate_errors(data, needle):
    assert any(needle in e for e in dw.validate(data, SCHEMA)), dw.validate(data, SCHEMA)


def test_validate_schema_without_type():
    assert dw.validate("x", {}) == []


def test_check_folder(site):
    folder = dw.new_folder("job", "k")
    dw.write_task(folder, {}, "p", {"type": "array"})
    assert dw.check_folder(folder) == ["result.json이 없음"]
    (folder / "result.json").write_text('{"a": 1}', encoding="utf-8")
    assert dw.check_folder(folder) == ["$: array이어야 함"]
    (folder / "result.json").write_text('[]', encoding="utf-8")
    assert dw.check_folder(folder) == []
    (folder / "skip.txt").write_text("x", encoding="utf-8")
    (folder / "result.json").write_text('{"a": 1}', encoding="utf-8")
    assert dw.check_folder(folder) == []
