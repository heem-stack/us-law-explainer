from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import CodeNodeLinkOut
from app.services.topic_directory import GROUPS, NOTES, TOPICS, laws_on, slug

router = APIRouter(tags=["topics"])


class TopicOut(BaseModel):
    slug: str
    title: str


class TopicGroupOut(BaseModel):
    title: str
    topics: list[TopicOut]


class PlaceLawsOut(BaseModel):
    place: str
    laws: list[CodeNodeLinkOut]


class TopicDetailOut(TopicOut):
    group: str
    note: str | None
    places: list[PlaceLawsOut]


@router.get("/topics", response_model=list[TopicGroupOut])
def topics() -> list[TopicGroupOut]:
    """Every topic with a page of its own, in groups."""
    return [
        TopicGroupOut(title=group, topics=[TopicOut(slug=slug(title), title=title) for title, _ in listed])
        for group, listed in GROUPS.items()
    ]


@router.get("/topics/{topic}", response_model=TopicDetailOut)
def topic(topic: str, db: Session = Depends(get_db)) -> TopicDetailOut:
    """The main law on one topic in each place we hold one for."""
    if topic not in TOPICS:
        raise HTTPException(status_code=404, detail="Unknown topic")
    group, title, _ = TOPICS[topic]
    return TopicDetailOut(slug=topic, title=title, group=group, note=NOTES.get(title), places=laws_on(db, topic))
