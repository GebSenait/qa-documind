from pydantic import BaseModel


class RequirementCreateRequest(BaseModel):
    title: str
    description: str


class RequirementCreateResponse(BaseModel):
    requirement_id: str


class RequirementReadResponse(BaseModel):
    requirement_id: str
    content: str


class RequirementHistoryEntry(BaseModel):
    commit_hash: str
    commit_message: str
    committed_at: str
    content: str
    diff_summary: str


class RequirementHistoryResponse(BaseModel):
    requirement_id: str
    versions: list[RequirementHistoryEntry]
