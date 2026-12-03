"""Reviewed campus references with offline retrieval."""

from __future__ import annotations

import argparse
import re
import unicodedata
from datetime import date
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .config import get_settings
from .evidence import campus_supported, data_evidence
from .schemas import DataEvidence

SCHOOL = "杭州电子科技大学"
CAMPUS = "下沙校区"
MAX_QUERY = 200
MAX_HITS = 3
MAX_SOURCES = 100
OFFICIAL_HOSTS = {
    "tsg.hdu.edu.cn", "nicin.hdu.edu.cn", "xxgk.hdu.edu.cn", "jwc.hdu.edu.cn",
    "computer.hdu.edu.cn",
}


class KnowledgeHit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    source_id: str = Field(pattern=r"^hdu-[a-z0-9-]{1,80}$")
    title: str = Field(min_length=1, max_length=80)
    section: str = Field(min_length=1, max_length=100)
    url: str | None = Field(min_length=1, max_length=400)
    document_name: str | None = Field(
        default=None,
        max_length=120,
        pattern=r"^[^<>:\"/\\|?*\r\n]+\.(pdf|docx)$",
    )
    excerpt: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=300)
    reviewed_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    school: str
    campus: str

    @field_validator("url")
    @classmethod
    def official_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if (
            re.search(r"[\s\\?#@]", value)
            or not value.startswith("https://")
            or parsed.netloc.lower() not in OFFICIAL_HOSTS
        ):
            raise ValueError("expected a reviewed university page")
        return value

    @field_validator("reviewed_at")
    @classmethod
    def valid_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def supported_scope(self) -> KnowledgeHit:
        if self.school != SCHOOL or self.campus != CAMPUS:
            raise ValueError("unreviewed corpus scope")
        if self.url is None and self.document_name is None:
            raise ValueError("expected an official URL or the name of a reviewed attachment")
        return self


class KnowledgeSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    query: str = Field(max_length=MAX_QUERY)
    status: Literal["found", "missing", "unsupported"]
    message: str = Field(min_length=1, max_length=300)
    hits: list[KnowledgeHit] = Field(max_length=MAX_HITS)
    evidence: list[DataEvidence] = Field(max_length=MAX_HITS)

    @model_validator(mode="after")
    def consistent_status(self) -> KnowledgeSearchResponse:
        if (self.status == "found") != bool(self.hits):
            raise ValueError("status and hits disagree")
        if len({hit.source_id for hit in self.hits}) != len(self.hits):
            raise ValueError("duplicate source")
        return self


class _Category(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    category_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")
    title: str = Field(min_length=1, max_length=40)

    @field_validator("title")
    @classmethod
    def visible_title(cls, title: str) -> str:
        if not title.strip() or title != title.strip():
            raise ValueError("expected a nonempty category title without surrounding spaces")
        return title


class KnowledgeCatalogGroup(_Category):
    sources: list[KnowledgeHit]


class KnowledgeCatalogResponse(BaseModel):
    status: Literal["available", "unsupported"]
    groups: list[KnowledgeCatalogGroup]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    hit: KnowledgeHit
    cohort: int | None = Field(default=None, ge=2000, le=2099)
    # A group matches only when every phrase occurs; single broad words are not enough.
    match_groups: list[list[str]] = Field(min_length=1)

    @field_validator("match_groups")
    @classmethod
    def usable_groups(cls, groups: list[list[str]]) -> list[list[str]]:
        if any(not group or any(not term.strip() for term in group) for group in groups):
            raise ValueError("empty retrieval phrase")
        return groups


class _CorpusGroup(_Category):
    sources: list[_Entry] = Field(min_length=1, max_length=MAX_SOURCES)


class _Corpus(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    groups: list[_CorpusGroup] = Field(max_length=MAX_SOURCES)

    @model_validator(mode="after")
    def unique_ids(self) -> _Corpus:
        category_ids = [group.category_id for group in self.groups]
        source_ids = [entry.hit.source_id for group in self.groups for entry in group.sources]
        if len(set(category_ids)) != len(category_ids):
            raise ValueError("duplicate category ID")
        if len(set(source_ids)) != len(source_ids):
            raise ValueError("duplicate source ID")
        if len(source_ids) > MAX_SOURCES:
            raise ValueError(f"at most {MAX_SOURCES} sources are supported")
        return self


@lru_cache(maxsize=1)
def _corpus(local_catalog: str | None = None) -> _Corpus:
    bundled = files(__package__).joinpath("knowledge_sources.json")
    corpus = _Corpus.model_validate_json(bundled.read_bytes())
    if not local_catalog:
        return corpus
    supplement = _Corpus.model_validate_json(Path(local_catalog).read_bytes())
    return _Corpus(groups=[*corpus.groups, *supplement.groups])


def reference_evidence(hit: KnowledgeHit) -> DataEvidence:
    source = "核对的官方静态页面"
    if hit.document_name:
        extension = hit.document_name.rsplit(".", 1)[-1].upper()
        source = f"核对的本地 {extension} 附件：{hit.document_name}"
    return data_evidence(
        f"knowledge:{hit.source_id}",
        hit.title,
        "reference",
        "unverified",
        url=hit.url,
        note=(
            f"{hit.reviewed_at} {source}；原文分节：{hit.section}。"
            "核对日期不是规则生效时间；不代表实时状态或持续有效，以原文最新说明为准。"
        ),
    )


def coverage_evidence() -> DataEvidence:
    return data_evidence(
        "knowledge:coverage",
        "本地官方参考资料范围",
        "reference",
        "unverified",
        note="收录经核对的杭电下沙校区校方参考资料，部分原文需在校内查看。未命中时请查阅学校官网。",
    )


def _normalized(value: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value).casefold())


# These subjects require data or processes outside the reference catalogue.
_UNCOVERED = (
    "实时",
    "今天开",
    "明天开",
    "现在开",
    "当前开放",
    "开放时间",
    "座位",
    "余位",
    "余额",
    "考试安排",
    "考试时间",
    "续借",
    "借阅期限",
    "借书期限",
    "密码",
    "账号激活",
    "激活账号",
    "故障",
    "报修",
    "停机",
    "闭馆",
    "营业时间",
)


def _uncovered(query: str) -> bool:
    policy_terms = ("排序", "排名", "同分", "怎么算", "怎么排", "计算", "按什么", "绩点", "原专业")
    asks_grade_policy = "转专业" in query and any(term in query for term in policy_terms)
    award_topics = ("奖学金", "三好", "优干", "优秀学生干部", "综测", "综合素质测评")
    award_criteria = (
        "条件", "要求", "规则", "怎么算", "如何计算", "公式", "排名", "比例",
        "及格", "良好", "多少分", "权重", "占比",
    )
    asks_award_policy = (
        any(topic in query for topic in award_topics)
        and any(term in query for term in award_criteria)
    )
    personal_terms = ("我的", "本人", "个人", "查成绩", "查询成绩")
    asks_private_grade = any(term in query for term in personal_terms)
    if "成绩" in query and (not (asks_grade_policy or asks_award_policy) or asks_private_grade):
        return True
    if "几点" in query and not ("转专业" in query and ("报名" in query or "截止" in query)):
        return True
    asks_current = any(term in query for term in ("现在", "目前", "当前", "今天", "明天", "今晚"))
    asks_availability = any(
        term in query for term in ("能用", "可用", "可以用", "开放", "开门", "关门", "受理", "接收")
    )
    return any(term in query for term in _UNCOVERED) or asks_current and asks_availability


class KnowledgeService:
    def __init__(self) -> None:
        self._groups = _corpus(get_settings().knowledge_local_catalog).groups
        self._entries = tuple(entry for group in self._groups for entry in group.sources)

    def catalog(self, school: str, campus: str) -> KnowledgeCatalogResponse:
        if not campus_supported(school, campus):
            return KnowledgeCatalogResponse(status="unsupported", groups=[])
        return KnowledgeCatalogResponse(
            status="available",
            groups=[
                KnowledgeCatalogGroup(
                    category_id=group.category_id,
                    title=group.title,
                    sources=[entry.hit for entry in group.sources],
                )
                for group in self._groups
            ],
        )

    def search(self, query: str, school: str, campus: str) -> KnowledgeSearchResponse:
        if not isinstance(query, str) or len(query) > MAX_QUERY:
            raise ValueError("query must contain at most 200 characters")
        query = query.strip()
        if not campus_supported(school, campus):
            return KnowledgeSearchResponse(
                query=query,
                status="unsupported",
                hits=[],
                evidence=[coverage_evidence()],
                message="当前学校或校区尚无已核对的资料，不据其他校区信息作答。",
            )
        normalized = _normalized(query)
        cohorts = {
            int(year) if len(year) == 4 else 2000 + int(year)
            for year in re.findall(r"(?<!\d)(20\d{2}|\d{2})级", normalized)
        }
        ranked: list[tuple[int, str, KnowledgeHit]] = []
        if normalized and not _uncovered(normalized):
            for entry in self._entries:
                if entry.cohort is not None and cohorts and entry.cohort not in cohorts:
                    continue
                score = sum(
                    sum(len(term) for term in group)
                    for group in entry.match_groups
                    if all(_normalized(term) in normalized for term in group)
                )
                if _normalized(entry.hit.title) == normalized:
                    score += len(normalized)
                if score:
                    ranked.append((-score, entry.hit.source_id, entry.hit))
        hits = [hit for _, _, hit in sorted(ranked)[:MAX_HITS]]
        return KnowledgeSearchResponse(
            query=query,
            status="found" if hits else "missing",
            hits=hits,
            message=(
                "找到静态官方参考资料，请查看原文及核对日期；不代表实时状态。"
                if hits
                else "已核对资料中未找到依据；请查看学校官方渠道，不据此推断没有相关规定。"
            ),
            evidence=[reference_evidence(hit) for hit in hits] if hits else [coverage_evidence()],
        )

    def source(self, source_id: str, school: str, campus: str) -> KnowledgeHit | None:
        if not campus_supported(school, campus):
            return None
        return next(
            (entry.hit for entry in self._entries if entry.hit.source_id == source_id), None
        )


def _main() -> int:
    parser = argparse.ArgumentParser(description="Validate the campus reference catalogue.")
    parser.add_argument("catalog", nargs="?", type=Path, help="Optional candidate JSON file")
    args = parser.parse_args()
    try:
        if args.catalog is None:
            corpus = _corpus(get_settings().knowledge_local_catalog)
        else:
            corpus = _Corpus.model_validate_json(args.catalog.read_bytes())
    except OSError as error:
        parser.exit(1, f"Cannot read the catalogue: {error.strerror}\n")
    except ValidationError as error:
        for issue in error.errors(include_input=False, include_context=False, include_url=False):
            field = ".".join(map(str, issue["loc"])) or "catalog"
            print(f"{field}: {issue['msg']}")
        return 1
    source_count = sum(len(group.sources) for group in corpus.groups)
    print(f"Valid: {len(corpus.groups)} categories, {source_count} sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
