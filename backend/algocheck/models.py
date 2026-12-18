from typing import Literal
from pydantic import BaseModel, Field, model_validator, field_validator

RelationTemplate = Literal["off", "pairs", "subarray", "unique", "segments"]


class Example(BaseModel):
    input: str = Field(max_length=10000)
    output: str = Field(max_length=10000)
    explanation: str = Field(default="", max_length=2000)

    @field_validator("output")
    @classmethod
    def integer_output(cls, value):
        import re
        if not re.fullmatch(r"[+-]?[0-9]+", value.strip()):
            raise ValueError("第一版样例输出必须为单个整数")
        return value


class Problem(BaseModel):
    supported: bool = True
    title: str = Field(min_length=1, max_length=150)
    statement: str = Field(min_length=10, max_length=18000)
    input_kind: Literal["array_k", "array", "string"] = "array_k"
    min_n: int = Field(default=1, ge=0, le=20)
    max_n: int = Field(default=100, ge=1, le=10000)
    min_value: int = Field(default=-10, ge=-1000000, le=1000000)
    max_value: int = Field(default=20, ge=-1000000, le=1000000)
    k_min: int = Field(default=-10, ge=-2000000, le=2000000)
    k_max: int = Field(default=40, ge=-2000000, le=2000000)
    alphabet: str = Field(default="abc", min_length=1, max_length=40)
    examples: list[Example] = Field(min_length=1, max_length=5)
    target_complexity: str = Field(default="O(n log n)", max_length=100)
    review_notes: list[str] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def ordered(self):
        if self.min_n > self.max_n or self.min_value > self.max_value or self.k_min > self.k_max:
            raise ValueError("约束上下界必须有序")
        if self.input_kind != "string" and self.min_n == 0:
            raise ValueError("数组题第一版要求 n >= 1")
        if any(ord(ch) < 32 or ch.isspace() for ch in self.alphabet):
            raise ValueError("字符集不能包含空白或控制字符")
        return self


class DraftRequest(BaseModel):
    model_profile: Literal["school","ecnu_max","hybrid","qwen","deepseek","qd","dq"] = "school"
    mode: Literal["generate", "diagnose"] = "generate"
    provider: Literal["demo", "live"] = "demo"
    preset: Literal["pairs", "subarray", "unique"] = "pairs"
    topic: str = Field(default="双指针与计数", max_length=500)
    difficulty: Literal["入门", "中等", "进阶"] = "中等"
    scale: int = Field(default=100, ge=10, le=10000)
    statement: str = Field(default="", max_length=18000)


class RunRequest(BaseModel):
    draft_id: str
    problem: Problem
    candidate: str = Field(default="", max_length=40000)
    inject_fault: bool = False
    shared_fault: bool = False
    relation_profile: Literal["auto"] | RelationTemplate = "auto"
    performance: bool = False
    auto_repair: bool = True
    seed: int = Field(default=42, ge=0, le=2147483647)
    test_count: int = Field(default=60, ge=10, le=200)
    strategy: Literal["single", "dual", "shrink"] = "shrink"


class CodeArtifact(BaseModel):
    code: str = Field(min_length=1, max_length=40000)
    explanation: str = Field(default="", max_length=4000)
    complexity: str = Field(default="", max_length=200)


class Diagnosis(BaseModel):
    target: Literal["candidate", "reference", "spec", "uncertain"]
    summary: str = Field(max_length=4000)
    evidence: str = Field(max_length=4000)


class TestPlan(BaseModel):
    categories: list[str] = Field(min_length=1, max_length=12)
    rationale: str = Field(max_length=3000)
    targeted_inputs: list[str] = Field(default_factory=list, max_length=6)
    relation_template: RelationTemplate = "off"
    relation_reason: str = Field(default="", max_length=400)
