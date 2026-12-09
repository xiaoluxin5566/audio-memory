from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix='/api/daily-insights')


class TranscriptUpload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    date: date
    content: str = Field(min_length=1, max_length=5_000_000)


@router.put('/transcripts/{source_id}', status_code=202)
async def upload_transcript(source_id: UUID, payload: TranscriptUpload, request: Request):
    daily = request.app.state.daily_insights
    daily.register(f'transcript:{source_id}', {payload.date.isoformat(): payload.content})
    daily.start()
    return {'date': payload.date, 'accepted': True}


@router.get('')
async def feed(request: Request):
    daily = request.app.state.daily_insights
    daily.start()
    return daily.feed()


@router.get('/profile')
async def profiles(request: Request):
    daily = request.app.state.daily_insights
    daily.start()
    return daily.profiles()


@router.post('/retry')
async def retry(request: Request):
    daily = request.app.state.daily_insights
    if not daily.data['inputs']:
        raise HTTPException(404, '没有待处理的逐字稿')
    daily.error = None
    daily.start()
    return daily.feed()
